#!/usr/bin/env python3
"""V9, for the A-v10 script (01/12): the mutants that got past the agents' new tests in pilot 2, against the
repository's OLD test cases (the six in bank/tests/cases, written before any agent ran). No model call.
  - the old suite on the correct T2 and T4 fixes (it must pass, or catching the mutant means nothing);
  - the old suite on T2 "off-by-one-misses-previous" and T4 "half-even-also-in-brl-total";
  - Claude Code's new T4 tests (pilot 2) on the T4 mutant.
Writes work/repro-old/report.json and prints a short table.
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mutation, solutions                     # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
W = (HERE.parent / "work").resolve()
OUT = W / "repro-old"
OLD = sorted(p for p in (HERE.parent / "bank" / "tests" / "cases").resolve().iterdir() if p.is_dir())
SURVIVORS = {"T2": "off-by-one-misses-previous", "T4": "half-even-also-in-brl-total"}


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
    (OUT / "report.json").write_text(json.dumps(rep, indent=1))
    for t, r in rep.items():
        red = [k for k, v in r["old_suite_on_mutant"].items() if v != "PASS"]
        ok = all(v == "PASS" for v in r["old_suite_on_fix"].values())
        print(f"{t} {r['mutant']}: old suite on the fix {'all PASS' if ok else r['old_suite_on_fix']}; on the mutant red: {red}")
    print("T4 Claude Code new tests on the mutant:", rep["T4"]["claude_new_tests_on_mutant"])


if __name__ == "__main__":
    main()
