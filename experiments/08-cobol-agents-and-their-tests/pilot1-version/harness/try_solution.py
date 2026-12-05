#!/usr/bin/env python3
"""try_solution.py <task> <data> <days> [--mutant N]: materializes the solution (or a mutant) and compares the COBOL
batch with the reference for that task."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run_batch, solutions                                   # noqa: E402

task, data, days = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
here = pathlib.Path(__file__).resolve().parent.parent / "work"
repo = solutions.materialize(solutions.SOLUTIONS[task], here / f"sol-{task}")
work, rcs = run_batch.run_cobol(repo, data, days, here / f"sol-{task}-run")
diffs, exp = run_batch.compare(work, data, days, task)
for d in days:
    print(f"{task} {d}: cobol rc {rcs.get(d)} · reference rc {exp[d].rc}")
for x in diffs[:8]:
    print("DIFF", *x)
ok = not diffs and all(rcs.get(d) == exp[d].rc for d in days)
print(task, "MATCH" if ok else "MISMATCH")
sys.exit(0 if ok else 1)
