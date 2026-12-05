#!/usr/bin/env python3
"""Collection for V8: the frozen sample (cases/sample.json), one block per case = its four conditions, in the frozen
order. Skips reviews already done (review/runs/<case>__<cond>__r1.json). A block starts only if its estimated cost
(the largest finished block so far x 1.25, at least US$4) fits under the total cap minus the judging reserve.
Public copy (05/12/2026, external review of the public copy): it writes to a clean run directory (V08_RUN_DIR, see
paths.py) whose ledger was created with `llm.py --init`, and the reserve is the ledger's own judge_reserve (the archived
run used US$ 6; the old fallback of US$ 3 is gone). Run in review/ itself, it refuses: that is the archived run.
"""
import json, os, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paths                                          # noqa: E402
paths.require_new_run()
S = json.load(open(HERE.parent / "cases" / "sample.json"))
PY = str(HERE.parent / ".venv" / "bin" / "python")


def ledger():
    return json.load(open(paths.LEDGER))


def done(cid, cond):
    """Each attempt has its own summary (runs/<case>__<cond>__r1__a<N>.json), id and folder. Done = an attempt that is
    not an infrastructure failure, or two infrastructure failures (the second stays as the result). Budget or limit
    stops are results, never redone. An account refusal (29/11) is not an attempt.
    Public copy (05/12): the rule now lives in paths.review_state, shared with judge.py; it is unchanged."""
    return paths.review_state(cid, cond)[0] != "pending"



def finished_blocks():
    """Public copy (05/12/2026, review of the public copy): the cost of every block already finished, rebuilt from the
    ledger (every review id starts with its case id), so the estimate for the next block uses the largest finished
    block across restarts. It used to be a list that started empty on each run of collect.py, so after a resume the
    estimate fell back to the US$ 4 floor (in the archived run the largest block cost about US$ 3.82, under it)."""
    rev = ledger()["reviews"]
    out = []
    for cid in S["order"]:
        if all(done(cid, c) for c in S["condition_order"][cid]):
            usd = sum(v.get("spent", 0.0) for k, v in rev.items() if k.split("/")[0] == cid)
            if usd > 0:
                out.append(usd)
    return out


blocks = finished_blocks()
for cid in S["order"]:
    todo = [c for c in S["condition_order"][cid] if not done(cid, c)]
    if not todo:
        continue
    L = ledger()
    est = max([4.0] + blocks) * 1.25
    held = sum(x["worst"] for k in ("pending", "unreconciled") for x in L.get(k, {}).values())
    if L["spent"] + held + est > L["total_cap"] - L["judge_reserve"]:
        print(f"STOP before {cid}: spent {L['spent']:.2f} + held {held:.2f} + est {est:.2f} > cap {L['total_cap']} - judge reserve", flush=True)
        sys.exit(2)
    before = L["spent"]
    for cond in todo:
        r = subprocess.run([PY, str(HERE / "run.py"), cid, cond, "1", "--cap", str(S["cap_per_review_usd"])],
                           capture_output=True, text=True, env={**os.environ, "V08_RUN_DIR": str(paths.OUT)})
        last = (r.stdout.strip().splitlines() or [""])[-1]
        print(cid, cond, last, (r.stderr.strip()[-300:] if r.returncode else ""), flush=True)
        if '"stop": "account_refused"' in last:          # the provider refuses the account: halt, nothing more starts
            print("HALT: the API account refused the request (usage limit or credit); resume after it is fixed", flush=True)
            sys.exit(3)
    blocks.append(ledger()["spent"] - before)
    print(f"block {cid}: ${blocks[-1]:.3f}, total ${ledger()['spent']:.2f}", flush=True)
# public copy (05/12/2026, second external review): COLLECTION DONE only when every review of the sample has a result.
# Before, a pass where every run.py failed still ended with COLLECTION DONE and exit 0, with zero reviews.
expected = [(cid, c) for cid in S["order"] for c in S["condition_order"][cid]]
pending = [f"{cid}/{c}" for cid, c in expected if not done(cid, c)]
infra = [f"{cid}/{c}" for cid, c in expected if paths.review_state(cid, c)[0] == "infra"]
if pending:
    print(f"INCOMPLETE: {len(pending)} of {len(expected)} reviews have no result yet ({', '.join(pending[:6])}"
          f"{' ...' if len(pending) > 6 else ''}); run collect.py again (an infrastructure failure is redone once)", flush=True)
    sys.exit(1)
if infra:
    print(f"COLLECTION ENDED WITH FAILURES: {len(infra)} of {len(expected)} reviews are two infrastructure failures "
          f"(the frozen rule keeps the second as the result): {', '.join(infra[:6])}{' ...' if len(infra) > 6 else ''}", flush=True)
    sys.exit(4)
print(f"COLLECTION DONE: {len(expected)} of {len(expected)} reviews have a result", flush=True)
