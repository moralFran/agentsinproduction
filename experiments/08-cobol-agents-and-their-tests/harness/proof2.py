#!/usr/bin/env python3
"""Proof 2 (and the traceability part of proof 6): on a mass, compare the reference outputs of the base with those of
each task. For every task:
  - every planted tag of that task must change at least one output record (the base "fails" on its planted cases);
  - every differing transaction is listed with the reason it may differ: planted for this task, or covered by the
    ticket's general rule (listed per task below), or a downstream effect on the same account (balances after it).
Usage: proof2.py <mass dir> <days>
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run_batch                                              # noqa: E402

RULES = {  # differences the ticket's general rule explains, beyond the planted records
    "T1": "reversals of earlier-day originals are accepted",
    "T2": "a later record with an ID already seen today is rejected with 07",
    "T3": "every debit from the 11th of the month on in a checking account gets a fee",
    "T4": "every conversion into an EUR account is rounded half-even",
    "T5": "every record with a channel: STMT 60-61, code 10 for invalid values, channel lines in REPORT",
    "T6": "every STMT line: the balance gets a sign and the date moves",
}


# what each planted tag must do between the base and the task: change, stay (a trap: same result as the base), or
# some (depends on the record: e.g. a midpoint with an even 2nd decimal rounds the same way as truncation)
EXPECT = {"T1:prev-ok": "change", "T1:prev-double": "change", "T1:prev-amount": "stay", "T1:prev-double-2": "stay",
          "T1:prev-of-reversal": "stay", "T2:resend-far": "change", "T3:fits-only-without-fee": "change",
          "T3:near-10": "some", "T4:mid-eur-even": "stay", "T4:mid-eur-odd": "change", "T4:mid-other-even": "stay",
          "T4:mid-other-odd": "stay", "T5:invalid": "change", "T1:prev-other-rate": "change",
          "T1:same-id-debit": "stay", "T1:same-id-other-account": "change",
          "T5:valid": "change", "T5:blank": "stay", "T6:negative": "some"}


def by_id(lines, width=None):
    out = {}
    for l in lines:
        out.setdefault(l[:22] if width == 70 else l[:12], []).append(l)
    return out


def main():
    mass, days = sys.argv[1], sys.argv[2].split(",")
    plants = json.load(open(pathlib.Path(mass) / "plants.json"))["plants"]
    base = run_batch.reference_days(mass, days)
    report = {}
    for task in RULES:
        exp = run_batch.reference_days(mass, days, task)
        changed_ids, changed_files = set(), {}
        for d in days:
            b, t = base[d], exp[d]
            for name, bl, tl in (("REJECTS", b.rejects, t.rejects), ("STMT", b.stmt, t.stmt),
                                 ("VALIDTXN", b.validtxn, t.validtxn), ("REPORT", b.report, t.report),
                                 ("HISTORY", b.history, t.history)):
                if bl != tl:
                    changed_files.setdefault(name, 0)
                    sb, st = set(bl), set(tl)
                    diff = (sb - st) | (st - sb)
                    changed_files[name] += len(diff)
                    for l in diff:
                        if name == "STMT":
                            changed_ids.add(l[10:22])
                        elif name != "REPORT":
                            changed_ids.add(l[:12])
            if b.accounts != t.accounts:
                changed_files["ACCOUNTS"] = changed_files.get("ACCOUNTS", 0) + 1
        own = {tag: ids for tag, ids in plants.items() if tag.startswith(task + ":")}
        missing = {tag: [i for i in ids if i not in changed_ids] for tag, ids in own.items()}
        missing = {k: v for k, v in missing.items() if v}
        planted_ids = {i for ids in own.values() for i in ids}
        report[task] = {"rule": RULES[task], "changed_files": changed_files,
                        "changed_transactions": len(changed_ids),
                        "planted_changed": len(planted_ids & changed_ids), "planted_total": len(planted_ids),
                        "planted_not_changed": missing}
        verdicts = {}
        posted_changed = set()        # T4: did the posted amount of the transaction itself change?
        for d in days:
            pb = {h[:12]: h[80:92] for h in base[d].history if h[92:100] == d}
            pt = {h[:12]: h[80:92] for h in exp[d].history if h[92:100] == d}
            posted_changed |= {i for i in pb if i in pt and pb[i] != pt[i]}
        for tag, ids in own.items():
            ch = sum(1 for i in ids if i in (posted_changed if tag.startswith("T4:") else changed_ids))
            want = EXPECT.get(tag, "change")
            ok = (ch == len(ids)) if want == "change" else (ch == 0) if want == "stay" else (ch > 0)
            verdicts[tag] = f"{want}: {ch}/{len(ids)} changed -> {'ok' if ok else 'FAIL'}"
        report[task]["plants"] = verdicts
        print(task, json.dumps(report[task]))
    (pathlib.Path(mass) / "proof2.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
