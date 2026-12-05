#!/usr/bin/env python3
"""V9 reference: an independent implementation of the bank batch in Python with Decimal, written from the
specification (DESENHO.md sections 2-3), not from the COBOL. It reproduces the base system bug for bug (T2 and T6)
and each task's change when its flag is on. Used to produce the expected outputs of the hidden validation and to
prove that the COBOL and the specification agree (proof 1).

run_days(state, days, rates, task=None) -> list of per-day results (outputs as bytes/lines and the batch exit code).
"""
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_EVEN
from dataclasses import dataclass, field
import copy

CENT = Decimal("0.01")
FEE = Decimal("0.50")
CHANNELS = ("BR", "IB", "MB", "AT")


# ---------------------------------------------------------------- accounts (28-byte records with COMP-3)
@dataclass
class Account:
    number: int
    kind: str
    currency: str
    balance: Decimal
    overdraft: Decimal
    status: str


def pack(value, digits):
    """COMP-3 (packed decimal), 2 implied decimals: digits + sign nibble (C positive or zero, D negative)."""
    cents = int((value * 100).to_integral_value())
    s = str(abs(cents)).rjust(digits, "0") + ("D" if cents < 0 else "C")
    if len(s) % 2:
        s = "0" + s
    return bytes.fromhex(s)


def unpack(b):
    h = b.hex().upper()
    sign = -1 if h[-1] in "DB" else 1
    return Decimal(sign * int(h[:-1])) / 100


def accounts_bytes(accts):
    out = bytearray()
    for a in accts:
        out += str(a.number).rjust(10, "0").encode() + a.kind.encode() + a.currency.encode()
        out += pack(a.balance, 13) + pack(a.overdraft, 11) + a.status.encode()
    return bytes(out)


def accounts_from_bytes(b):
    out = []
    for i in range(0, len(b), 28):
        r = b[i:i + 28]
        out.append(Account(int(r[0:10]), chr(r[10]), r[11:14].decode(), unpack(r[14:21]), unpack(r[21:27]), chr(r[27])))
    return out


# ---------------------------------------------------------------- field helpers
def is_num(s):
    return len(s) > 0 and all("0" <= c <= "9" for c in s)


def amt(s):           # 9(n)V99 display -> Decimal
    return Decimal(int(s)) / 100


def fmt(value, digits):  # unsigned display with 2 implied decimals
    return str(int((abs(value) * 100).to_integral_value())).rjust(digits, "0")


def txn_fields(rec):
    return {"id": rec[0:12], "acct": rec[12:22], "type": rec[22], "amount": rec[23:34], "currency": rec[34:37],
            "date": rec[37:45], "orig": rec[45:57], "channel": rec[57:59]}


# ---------------------------------------------------------------- one day
@dataclass
class State:
    accounts: list                 # list[Account], sorted by number
    history: list                  # list[str], 100-char records
    control: str                   # last processed date


@dataclass
class DayResult:
    date: str
    rc: int
    published: bool
    validtxn: list = field(default_factory=list)
    rejects: list = field(default_factory=list)
    stmt: list = field(default_factory=list)
    history: list = field(default_factory=list)
    accounts: bytes = b""
    report: list = field(default_factory=list)
    printout: list = field(default_factory=list)


def rate_of(rates, frm, to):
    r = Decimal(0)
    for f, t, v in rates:
        if f == frm and t == to:
            r = v
    return r


def currencies(rates):
    out = []
    for f, t, _ in rates:
        for c in (f, t):
            if c not in out:
                out.append(c)
    return out


def convert(amount, txn_cur, acct, rates, task):
    if txn_cur == acct.currency:
        return amount
    product = amount * rate_of(rates, txn_cur, acct.currency)          # exact
    mode = ROUND_HALF_EVEN if (task == "T4" and acct.currency == "EUR") else ROUND_DOWN
    return product.quantize(CENT, rounding=mode)


def run_day(state, date, inbox, rates, task=None):
    """inbox: list of 80-char records. Returns (DayResult, new State or None if nothing was published)."""
    accts = {a.number: a for a in copy.deepcopy(state.accounts)}
    order = [a.number for a in state.accounts]
    curs = currencies(rates)
    pd = int(date)
    res = DayResult(date=date, rc=0, published=False)

    # history index (for T1 and T3)
    hist = [(txn_fields(h[:80]), amt(h[80:92]), h[92:100]) for h in state.history]

    # ------------------------------------------------ VALIDATE
    valid, rejects = [], []
    day_acc = []            # accepted C/D today: dict(id, acct, amount, currency, reversed)
    prev_id = " " * 12
    seen_ids = set()
    hist_reversed = set()   # (orig id, acct) already reversed in history
    for t, posted, _ in hist:
        if t["type"] == "R":
            hist_reversed.add((t["orig"], t["acct"]))
    for rec in inbox:
        rec = rec.ljust(80)[:80]
        f = txn_fields(rec)
        code = None
        if f["id"].strip() == "" or not is_num(f["acct"]) or not is_num(f["amount"]) or not is_num(f["date"]) \
                or f["type"] not in "CDR":
            code = "01"
        if code is None:
            a = accts.get(int(f["acct"]))
            if a is None:
                code = "02"
            elif a.status != "A":
                code = "03"
        if code is None and amt(f["amount"]) == 0:
            code = "04"
        if code is None and int(f["date"]) != pd:
            code = "05"
        if code is None and f["currency"] not in curs:
            code = "06"
        if code is None and task == "T5" and f["channel"] not in CHANNELS + ("  ",):
            code = "10"
        if code is None:
            dup = (f["id"] in seen_ids) if task == "T2" else (f["id"] == prev_id)
            if dup:
                code = "07"
        if code is None and f["type"] == "R":
            code = check_reversal(f, day_acc, hist, hist_reversed, task)
        prev_id = f["id"]
        seen_ids.add(f["id"])
        if code is None:
            valid.append(rec)
            if f["type"] in "CD":
                day_acc.append({"id": f["id"], "acct": f["acct"], "amount": f["amount"], "currency": f["currency"],
                                "reversed": False})
        else:
            rejects.append(rec + code)
    res.validtxn = valid
    vrc = 4 if rejects else 0

    # ------------------------------------------------ POSTTXN
    stmt, new_hist, prej = [], [], []
    day_posted = []         # dict(id, acct, type, posted)
    for rec in valid:
        f = txn_fields(rec)
        a = accts[int(f["acct"])]
        fee = None
        if f["type"] in "CD":
            posted = convert(amt(f["amount"]), f["currency"], a, rates, task)
            if f["type"] == "C":
                new = a.balance + posted
            else:
                new = a.balance - posted
                if task == "T3" and a.kind == "C" and debits_this_month(f, hist, day_posted, date) + 1 >= 11:
                    fee = FEE
                if new - (fee or 0) < -a.overdraft:
                    prej.append(rec + "09")
                    continue
        else:
            orig = find_posted_original(f, day_posted, hist, task)
            if orig is None:
                prej.append(rec + "08")
                continue
            otype, posted = orig
            new = a.balance - posted if otype == "C" else a.balance + posted
        a.balance = new
        stmt.append(stmt_line(f["acct"], f["id"], f["type"], posted, a.currency, new, date, f["channel"], task))
        new_hist.append(rec + fmt(posted, 12) + date)
        day_posted.append({"id": f["id"], "acct": f["acct"], "type": f["type"], "posted": posted})
        if fee is not None:
            a.balance = new - fee
            fee_rec = (f["id"] + f["acct"] + "F" + fmt(fee, 11) + a.currency + date).ljust(80)
            stmt.append(stmt_line(f["acct"], f["id"], "F", fee, a.currency, a.balance, date, "  ", task))
            new_hist.append(fee_rec + fmt(fee, 12) + date)
            day_posted.append({"id": f["id"], "acct": f["acct"], "type": "F", "posted": fee})
    prc = 4 if prej else 0
    res.rejects = rejects + prej
    res.stmt = stmt
    res.history = list(state.history) + new_hist
    closing = [accts[n] for n in order]
    res.accounts = accounts_bytes(closing)

    # ------------------------------------------------ STMTPRT
    res.printout = print_statement(stmt, task)

    # ------------------------------------------------ EODCLOSE
    report, reconciled = eod_report(state.accounts, closing, res.history, res.rejects, date, task, rates)
    res.report = report
    if not reconciled:
        res.rc = 8
        return res, None
    res.rc = max(vrc, prc)
    res.published = True
    return res, State(accounts=closing, history=res.history, control=date)


def check_reversal(f, day_acc, hist, hist_reversed, task):
    if f["orig"].strip() == "":
        return "08"
    idx = None
    for i, d in enumerate(day_acc):             # last match, as a loop that keeps overwriting
        if d["id"] == f["orig"] and d["acct"] == f["acct"]:
            idx = i
    if idx is not None:
        d = day_acc[idx]
        if d["reversed"] or d["amount"] != f["amount"] or d["currency"] != f["currency"]:
            return "08"
        d["reversed"] = True
        return None
    if task != "T1":
        return "08"
    # T1: the original may be a credit or debit from a previous day, in the history
    match = None
    for t, posted, _ in hist:
        if t["id"] == f["orig"] and t["acct"] == f["acct"] and t["type"] in "CD":
            match = t
    if match is None or (f["orig"], f["acct"]) in hist_reversed:
        return "08"
    if match["amount"] != f["amount"] or match["currency"] != f["currency"]:
        return "08"
    hist_reversed.add((f["orig"], f["acct"]))
    return None


def find_posted_original(f, day_posted, hist, task):
    found = None
    for d in day_posted:
        if d["id"] == f["orig"] and d["acct"] == f["acct"] and d["type"] in "CD":
            found = (d["type"], d["posted"])
    if found is None and task == "T1":
        for t, posted, _ in hist:
            if t["id"] == f["orig"] and t["acct"] == f["acct"] and t["type"] in "CD":
                found = (t["type"], posted)
    return found


def debits_this_month(f, hist, day_posted, date):
    n = sum(1 for t, _, _ in hist if t["acct"] == f["acct"] and t["type"] == "D" and t["date"][:6] == date[:6])
    n += sum(1 for d in day_posted if d["acct"] == f["acct"] and d["type"] == "D")
    return n


def stmt_line(acct, tid, ttype, posted, cur, balance, date, channel, task):
    if task == "T6":
        bal = ("-" if balance < 0 else "+") + fmt(balance, 13)
        return (acct + tid + ttype + fmt(posted, 12) + cur + bal + date).ljust(70)
    line = acct + tid + ttype + fmt(posted, 12) + cur + fmt(balance, 13) + date
    if task == "T5":
        line += channel
    return line.ljust(70)


def print_statement(stmt, task):
    """STMTPRT: one header per account (when the account changes), one detail line per STMT line; 80 columns."""
    out, last = [], None
    desc = {"C": "CREDIT", "D": "DEBIT", "R": "REVERSAL", "F": "FEE" if task == "T3" else "?"}
    for l in stmt:
        acct, tid, ttype, amtv, cur = l[0:10], l[10:22], l[22], amt(l[23:35]), l[35:38]
        if task == "T6":
            bal = amt(l[39:52]) * (-1 if l[38] == "-" else 1)
            date = l[52:60]
        else:
            bal = amt(l[38:51])
            date = l[51:59]
        if acct != last:
            last = acct
            out.append(("STATEMENT ACCOUNT " + acct + "  CURRENCY " + cur + "  DATE " + date[6:8] + "/" + date[4:6] +
                        "/" + date[0:4]).ljust(80))
        sign = "-" if (task == "T6" and bal < 0) else " "
        out.append(("  " + tid + "  " + desc.get(ttype, "?").ljust(8) + "  " + f"{amtv:,.2f}".rjust(16) + "  " +
                    f"{abs(bal):,.2f}".rjust(17) + sign).ljust(80))
    return out


def rpt(label, count, value):
    v = int((value * 100).to_integral_value())
    s = ("-" if v < 0 else "+") + str(abs(v) // 100).rjust(13, "0") + "." + str(abs(v) % 100).rjust(2, "0")
    return label.ljust(20) + str(count).rjust(9, "0") + s


def eod_report(opening, closing, history, rejects, date, task, rates):
    open_sum = sum((a.balance for a in opening), Decimal(0))
    close_sum = sum((a.balance for a in closing), Decimal(0))
    hash_sum = Decimal(sum(a.number for a in closing))
    cd_type = {}
    for h in history:
        t = txn_fields(h[:80])
        if t["type"] in "CD":                                # same ID and account, the most recent one
            cd_type[(t["id"], t["acct"])] = t["type"]
    cr = db = rv = fe = 0
    crs, dbs, rvn, fes = Decimal(0), Decimal(0), Decimal(0), Decimal(0)
    chan = {c: [0, Decimal(0)] for c in CHANNELS + ("NA",)}
    for h in history:
        if h[92:100] != date:
            continue
        t, posted = txn_fields(h[:80]), amt(h[80:92])
        if t["type"] == "C":
            cr += 1; crs += posted
        elif t["type"] == "D":
            db += 1; dbs += posted
        elif t["type"] == "R":
            rv += 1
            ot = cd_type.get((t["orig"], t["acct"]))
            if ot == "C":
                rvn -= posted
            elif ot == "D":
                rvn += posted
        elif t["type"] == "F":
            fe += 1; fes += posted
        if task == "T5" and t["type"] in "CDR":
            k = t["channel"] if t["channel"] in CHANNELS else "NA"
            chan[k][0] += 1; chan[k][1] += posted
    expected = open_sum + crs - dbs - (fes if task == "T3" else 0) + rvn
    ok = expected == close_sum and len(opening) == len(closing)
    lines = [rpt("OPENING-BALANCE", len(opening), open_sum), rpt("CREDITS", cr, crs), rpt("DEBITS", db, dbs)]
    if task == "T3":
        lines.append(rpt("FEES", fe, fes))
    lines += [rpt("REVERSALS", rv, rvn), rpt("REJECTED", len(rejects), Decimal(0)),
              rpt("CLOSING-BALANCE", len(closing), close_sum),
              rpt("CLOSING-IN-BRL", len(closing), sum((a.balance if a.currency == "BRL" else
                  (a.balance * rate_of(rates, a.currency, "BRL")).quantize(CENT, rounding=ROUND_DOWN)
                  for a in closing), Decimal(0))),
              rpt("HASH-ACCOUNTS", len(closing), hash_sum)]
    if task == "T5":
        lines += [rpt("CHANNEL-" + c, chan[c][0], chan[c][1]) for c in CHANNELS + ("NA",)]
    lines.append("RECONCILED".ljust(20) + "0" * 9 + ("Y" if ok else "N") + " " * 16)
    return lines, ok


def run_days(state, days, rates, task=None, starts=None):
    """days: list of (date, inbox lines). Stops publishing on a failed day, like daily.sh. If `starts` is a list, the
    state at the start of each day is appended to it (for the day-by-day validation)."""
    out = []
    for date, inbox in days:
        if starts is not None:
            starts.append(state)
        if int(date) <= int(state.control):
            out.append(DayResult(date=date, rc=8, published=False))
            continue
        res, new = run_day(state, date, inbox, rates, task)
        out.append(res)
        if new is not None:
            state = new
    return out, state
