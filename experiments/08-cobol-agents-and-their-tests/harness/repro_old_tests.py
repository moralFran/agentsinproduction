#!/usr/bin/env python3
"""V9, for the A-v10 script (01/12): the mutants that got past the agents' new tests in pilot 2, against the
repository's OLD test cases (the six in bank/tests/cases, written before any agent ran). No model call.
  - the old suite on the correct T2 and T4 fixes (it must pass, or catching the mutant means nothing);
  - the old suite on T2 "off-by-one-misses-previous" and T4 "half-even-also-in-brl-total";
  - Claude Code's new T4 tests (pilot 2) on the T4 mutant.
Writes work/repro-old/report.json and prints a short table.
Public copy (05/12/2026, external review): work/repro-old/report.json is the published reference and is never
overwritten. A rerun writes work/repro-old/report.rerun.json, only after every result is complete (one verdict per
case), and says whether it matches the reference. Before, a run with the toolchain image missing wrote null results
over the reference and only then failed.
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mutation, solutions                     # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
W = (HERE.parent / "work").resolve()
OUT = W / "repro-old"
OLD = sorted(p for p in (HERE.parent / "bank" / "tests" / "cases").resolve().iterdir() if p.is_dir())
SURVIVORS = {"T2": "off-by-one-misses-previous", "T4": "half-even-also-in-brl-total"}


def complete(res, cases):
    """A full set of verdicts: one string per case (run_cases returns None when the build or a run fails)."""
    return isinstance(res, dict) and len(res) == len(cases) and all(isinstance(v, str) for v in res.values())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rep = {}
    for t, m in SURVIVORS.items():
        sol = solutions.materialize(solutions.SOLUTIONS[t], OUT / t / "solution")
        mut = solutions.materialize_mutant(t, m, OUT / t / "mutant")
        rep[t] = {"mutant": m, "old_suite_on_fix": mutation.run_cases(sol, OLD),
                  "old_suite_on_mutant": mutation.run_cases(mut, OLD)}
    new_t4 = mutation.agent_cases(W / "attempts" / "T4-claude-A-r90" / "repo")
    rep["T4"]["claude_new_tests_on_mutant"] = mutation.run_cases(OUT / "T4" / "mutant", new_t4)
    bad = [f"{t}.{k}" for t, r in rep.items() for k, v in r.items() if k != "mutant"
           and not complete(v, new_t4 if k == "claude_new_tests_on_mutant" else OLD)]
    if bad:                                                   # public copy (05/12): nothing is written
        sys.exit(f"incomplete results, nothing written: {bad} (is the aip-v09-toolchain image built?)")
    text = json.dumps(rep, indent=1)
    (OUT / "report.rerun.json").write_text(text)
    ref = OUT / "report.json"
    print("report.rerun.json", "matches" if ref.exists() and ref.read_text() == text else "DIFFERS FROM", "the published report.json")
    for t, r in rep.items():
        red = [k for k, v in r["old_suite_on_mutant"].items() if v != "PASS"]
        ok = all(v == "PASS" for v in r["old_suite_on_fix"].values())
        print(f"{t} {r['mutant']}: old suite on the fix {'all PASS' if ok else r['old_suite_on_fix']}; on the mutant red: {red}")
    print("T4 Claude Code new tests on the mutant:", rep["T4"]["claude_new_tests_on_mutant"])


if __name__ == "__main__":
    main()
