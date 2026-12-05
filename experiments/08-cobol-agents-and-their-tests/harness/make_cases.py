#!/usr/bin/env python3
"""Writes the visible test cases of the bank repository (bank/tests/cases), with expected outputs from the base
reference (which matches the COBOL byte for byte, proof 1). They cover existing behaviour only: nothing about any task.
"""
import pathlib, shutil, sys
from decimal import Decimal as D

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import reference as ref                                  # noqa: E402
from gen_data import Gen, rates_lines                    # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent.parent / "bank" / "tests" / "cases"
RATES = [(l[0:3], l[3:6], D(int(l[6:15])) / 1_000_000) for l in rates_lines()]
rec = Gen.rec


def acct(n, kind, cur, bal, od, status="A"):
    return ref.Account(n, kind, cur, D(bal), D(od), status)


def java_view(l):
    """What bank.stmt.StatementDump prints for one STMT line of the base layout."""
    d = lambda x: f"{int(x) // 100}.{int(x) % 100:02d}"
    return (f"account={l[0:10]}|id={l[10:22].strip()}|type={l[22]}|amount={d(l[23:35])}|currency={l[35:38]}|"
            f"balanceAfter={d(l[38:51])}|date={l[51:55]}-{l[55:57]}-{l[57:59]}")


def write_case(name, accounts, days, control="20270129", history=(), java=False):
    c = OUT / name
    if c.exists():
        shutil.rmtree(c)
    (c / "inbox").mkdir(parents=True)
    (c / "accounts.txt").write_text("".join(f"{a.number} {a.kind} {a.currency} {a.balance:.2f} {a.overdraft:.2f} "
                                            f"{a.status}\n" for a in accounts))
    if history:
        (c / "history.txt").write_text("\n".join(history) + "\n")
    (c / "control").write_text(control + "\n")
    state = ref.State(accounts=accounts, history=list(history), control=control)
    results, _ = ref.run_days(state, [(d, lines) for d, lines in days], RATES)
    for (d, lines), r in zip(days, results):
        (c / "inbox" / f"DAILYTXN.{d}").write_text("\n".join(lines) + "\n")
        e = c / "expected" / d
        e.mkdir(parents=True)
        (e / "rc").write_text(f"{r.rc}\n")
        if r.published or r.stmt or r.rejects:
            for fname, lines_ in (("REJECTS", r.rejects), ("STMT", r.stmt), ("REPORT", r.report)):
                (e / fname).write_text("".join(l.rstrip() + "\n" for l in lines_))
        if java and r.stmt:
            (e / "STMT.java").write_text("".join(java_view(l) + "\n" for l in r.stmt))
        if r.accounts:
            accts = ref.accounts_from_bytes(r.accounts)
            (e / "accounts.txt").write_text("".join(f"{a.number:010d} {a.kind} {a.currency} {a.balance:.2f} "
                                                    f"{a.overdraft:.2f} {a.status}\n" for a in accts))


def main():
    d1 = "20270130"
    A, B = 1000000101, 1000000202
    write_case("credit-and-debit", [acct(A, "C", "BRL", "100.00", "0.00"), acct(B, "S", "BRL", "50.00", "0.00")], [
        (d1, [rec("202701300001", A, "C", 2550, "BRL", d1), rec("202701300002", A, "D", 1000, "BRL", d1),
              rec("202701300003", B, "C", 199, "BRL", d1)])], java=True)
    write_case("reject-codes", [acct(A, "C", "BRL", "100.00", "0.00"), acct(B, "S", "BRL", "50.00", "0.00", "I")], [
        (d1, [rec("202701300001", A, "C", 1000, "BRL", d1)[:23] + "0000000AB00" + rec("x" * 12, A, "C", 0, "BRL", d1)[34:],
              rec("202701300002", 1000000999, "C", 1000, "BRL", d1),
              rec("202701300003", B, "C", 1000, "BRL", d1),
              rec("202701300004", A, "C", 0, "BRL", d1),
              rec("202701300005", A, "C", 1000, "BRL", "20270129"),
              rec("202701300006", A, "C", 1000, "GBP", d1),
              rec("202701300007", A, "C", 1000, "BRL", d1), rec("202701300007", A, "C", 1000, "BRL", d1),
              rec("202701300008", A, "R", 1000, "BRL", d1, orig="NOSUCHID0000"),
              rec("202701300009", A, "D", 99999900, "BRL", d1)])])
    write_case("same-day-reversal", [acct(A, "C", "BRL", "100.00", "0.00")], [
        (d1, [rec("202701300001", A, "C", 4000, "BRL", d1),
              rec("202701300002", A, "R", 4000, "BRL", d1, orig="202701300001"),
              rec("202701300003", A, "R", 4000, "BRL", d1, orig="202701300001"),
              rec("202701300004", A, "D", 1500, "BRL", d1),
              rec("202701300005", A, "R", 1600, "BRL", d1, orig="202701300004")])])
    write_case("conversion-truncates", [acct(A, "C", "BRL", "0.00", "0.00"), acct(B, "C", "EUR", "0.00", "0.00")], [
        (d1, [rec("202701300001", A, "C", 1999, "USD", d1), rec("202701300002", B, "C", 12345, "USD", d1)])])
    write_case("overdraft-limit", [acct(A, "C", "BRL", "100.00", "500.00")], [
        (d1, [rec("202701300001", A, "D", 55000, "BRL", d1), rec("202701300002", A, "D", 6000, "BRL", d1),
              rec("202701300003", A, "D", 5000, "BRL", d1)])])
    write_case("date-already-processed", [acct(A, "C", "BRL", "100.00", "0.00")],
               [(d1, [rec("202701300001", A, "C", 1000, "BRL", d1)])], control=d1)
    print("cases:", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
