#!/usr/bin/env python3
"""Proofs 2-4 through the hidden validation: for each task, the untouched base must fail (2), the reference solution
must pass every layer (3), and each of the 5 mutants must fail at least one layer (4). Results: work/proofs34.json."""
import json, pathlib, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import solutions, validate                                         # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
W = ROOT / "work"
MASS = str(W / "hidden")
DAYS = "20270129,20270130,20270131,20270201,20270202".split(",")


def one(job):
    task, kind, name = job
    tag = f"{task}-{kind}-{name}"
    if kind == "base":
        ws = solutions.materialize([], W / f"ws-{tag}")
    elif kind == "solution":
        ws = solutions.materialize(solutions.SOLUTIONS[task], W / f"ws-{tag}")
    else:
        ws = solutions.materialize_mutant(task, name, W / f"ws-{tag}")
    try:
        r = validate.validate(ws, task, MASS, DAYS, W / f"val-{tag}")
    except Exception as e:                                         # a crash of the harness is not a result
        return tag, {"error": repr(e)}
    layers = {k: v.get("pass") for k, v in r["layers"].items()}
    return tag, {"solved": r["solved"], "layers": layers, "classification": r.get("classification", {}).get("counts")}


jobs = []
for t in solutions.SOLUTIONS:
    jobs.append((t, "base", "-"))
    jobs.append((t, "solution", "-"))
    jobs += [(t, "mutant", n) for n, _ in solutions.MUTANTS[t]]
out = {}
with ThreadPoolExecutor(max_workers=3) as ex:
    for tag, res in ex.map(one, jobs):
        out[tag] = res
        print(tag, json.dumps(res), flush=True)
        (W / "proofs34.json").write_text(json.dumps(out, indent=1))
bad = [t for t, r in out.items() if "error" in r or (("-solution-" in t) != r.get("solved"))]
print("PROOFS 2-4:", "PASS" if not bad else f"FAIL {bad}")
