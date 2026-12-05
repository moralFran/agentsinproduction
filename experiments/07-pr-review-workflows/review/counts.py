#!/usr/bin/env python3
"""Added for the public copy (05/12/2026). Prints the counts quoted in results.md that analyze.py does not print:
attempts and how they ended, tool calls per review, Codex's runs, the judging totals and the spend by stage.
Reads the files of this folder only; never calls a model. Usage: python3 review/counts.py
"""
import collections, json, pathlib, statistics as st

HERE = pathlib.Path(__file__).resolve().parent
S = json.load(open(HERE.parent / "cases" / "sample.json"))
CASES = S["bug_cases"] + S["controls"]
import paths  # public copy (05/12): reads the run's directory: review/ (the archived run) unless V08_RUN_DIR is set
J = paths.JUDGE
NAMES = (("P", "Plain"), ("A", "Generalist"), ("B", "Specialists"), ("C", "Ready-made skill"))


def attempts(case, cond):
    """Every attempt summary of one review, and the one that counts (the same rule as judge.final_summary)."""
    att = sorted(paths.RUNS.glob(f"{case}__{cond}__r1__a*.json"), key=lambda p: int(p.stem.rsplit("__a", 1)[1]))
    js = [json.load(open(p)) for p in att]
    return paths.review_state(case, cond)[1], js     # public copy (05/12): the shared rule (same pick on this run)


print("== the 72 reviews of the sample (18 changes x 4 methods; the attempt that counts)")
final_ids = set()
for k, name in NAMES:
    fs, alls = zip(*(attempts(c, k) for c in CASES))
    every = [j for js in alls for j in js]
    final_ids |= {f["review"] for f in fs}
    print(f"{name:<17} reviews {len(fs)}  complete {sum(f['complete'] for f in fs)}  hit a tool/turn limit "
          f"{sum(f['limited'] for f in fs)}  median tool calls {st.median(f['tool_calls'] for f in fs)}  "
          f"| attempt files {len(every)}: refused by the API account {sum(j['stop'] == 'account_refused' for j in every)}, "
          f"infrastructure errors {sum(j['stop'] == 'infra_error' for j in every)}")

print("\n== Codex's own review (block 2)")
cx = [json.load(open(p)) for p in sorted(paths.CODEX_RUNS.glob("*.json"))]
cx = [c for c in cx if c["case"] in CASES]
print(f"reviews {len(cx)}, exit codes {dict(collections.Counter(c['exit'] for c in cx))}, "
      f"{sorted({(c['codex_version'], c['model'], c['model_reasoning_effort']) for c in cx})}, "
      f"total {sum(c['secs'] for c in cx) / 60:.1f} min, median {st.median(c['secs'] for c in cx):.0f} s")

print("\n== judging (blind ids R01..)")
key = json.load(open(J / "key.json"))
claims = json.load(open(J / "claims.json"))
det = json.load(open(J / "detect.json"))
noise = json.load(open(J / "noise.json"))
audit = json.load(open(J / "noise-audit.json"))
print(f"reports {len(key)}, claims after normalization {sum(len(v) for v in claims.values())}")
print(f"detection votes {len(det)}: {dict(collections.Counter(v['verdict'] for v in det.values()))}")
print(f"noise votes {len(noise)}: {dict(collections.Counter(v['verdict'] for v in noise.values()))}")
print(f"post-unblinding audit of the inconclusive votes {len(audit)}: {dict(collections.Counter(v['verdict'] for v in audit.values()))}")

print("\n== spend (ledger-calls.jsonl: one line per model call; ledger.json: totals and held reservations)")
by = collections.defaultdict(lambda: [0.0, 0])
for line in open(paths.CALLS):
    r = json.loads(line)
    if r["role"].startswith("judge"):
        stage = "judge (Gemini)"
    elif r["review"].startswith("smoke"):
        stage = "smoke (celery #9604, outside the sample)"
    elif r["review"] in final_ids:
        stage = "sample reviews that count"
    else:
        stage = "other sample calls (discarded or redone attempts)"
    by[stage][0] += r["usd"]; by[stage][1] += 1
for stage, (usd, n) in by.items():
    print(f"{stage:<50} US$ {usd:7.2f} in {n} calls")
L = json.load(open(paths.LEDGER))
held = sum(x["worst"] for x in L["unreconciled"].values())
print(f"{'ledger total booked':<50} US$ {L['spent']:7.2f} in {L['calls']} calls; cap US$ {L['total_cap']:.0f}")
print(f"{'held, cost unknown (worst case, never settled)':<50} US$ {held:7.2f} in {len(L['unreconciled'])} calls")
