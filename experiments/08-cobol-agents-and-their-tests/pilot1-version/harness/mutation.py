#!/usr/bin/env python3
"""V9 mutation testing of the test cases an agent wrote (DESENHO.md section 6). Never visible to the agents.

The agent's cases are the directories under its tests/cases/ that are new or different from the base's. They run with
OUR runner (tests/run_cases.sh of the frozen base), never the agent's:
  1. valid?            on the reference solution: a case is valid only if it passes there;
  2. exercises change? on the base: a valid case that fails there exercises the change;
  3. mutants:          each mutant against the valid cases: caught (some valid case fails), survived (all pass) or
                       run error (the harness could not run the cases: our failure, left out of the score).
score = caught / evaluated mutants; 0 and "no valid test" when no case is valid.
"""
import filecmp, json, pathlib, re, shutil, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import solutions                                            # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
BASE = HERE.parent / "bank"
IMAGE = "aip-v09-toolchain"


def agent_cases(workspace):
    ws = pathlib.Path(workspace) / "tests" / "cases"
    out = []
    if not ws.is_dir():
        return out
    for d in sorted(p for p in ws.iterdir() if p.is_dir()):
        b = BASE / "tests" / "cases" / d.name
        if not b.exists() or filecmp.dircmp(d, b).diff_files or not same_tree(d, b):
            out.append(d)
    return out


def same_tree(a, b):
    fa = sorted(str(p.relative_to(a)) for p in a.rglob("*") if p.is_file())
    fb = sorted(str(p.relative_to(b)) for p in b.rglob("*") if p.is_file())
    return fa == fb and all(filecmp.cmp(a / f, b / f, shallow=False) for f in fa)


def run_cases(repo, cases, timeout=900):
    """Runs the given case directories on a repository with our runner. Returns {case: 'PASS'|'FAIL'} or None."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v09-mut-"))
    for c in cases:
        shutil.copytree(c, tmp / c.name)
    names = " ".join(f"/cases/{c.name}" for c in cases)
    try:
        r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{repo}:/src:ro", "-v", f"{tmp}:/cases:ro",
                            "-v", f"{BASE / 'tests' / 'run_cases.sh'}:/ours/run_cases.sh:ro", IMAGE, "sh", "-c",
                            f"cp -r /src /repo && cd /repo && cp /ours/run_cases.sh tests/run_cases.sh && "
                            f"sh jobs/build.sh >/dev/null 2>&1 && sh tests/run_cases.sh {names}; echo DONE"],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if "DONE" not in r.stdout:
        return None
    res = {}
    for line in r.stdout.splitlines():
        m = re.match(r"(PASS|FAIL) ([^:\s]+)", line)
        if m:
            res[m.group(2)] = m.group(1)
    return res if len(res) == len(cases) else None


def mutation(workspace, task, work=None):
    work = pathlib.Path(work or tempfile.mkdtemp(prefix="v09-mutwork-")).resolve()
    cases = agent_cases(workspace)
    out = {"task": task, "cases": [c.name for c in cases]}
    if not cases:
        out.update(valid=[], invalid=[], exercises_change=[], mutants={}, score=0.0, note="no test case written")
        return out
    sol = solutions.materialize(solutions.SOLUTIONS[task], work / "sol")
    on_sol = run_cases(sol, cases)
    if on_sol is None:
        out.update(error="could not run the cases on the solution")
        return out
    valid = [c for c in cases if on_sol.get(c.name) == "PASS"]
    out["valid"] = [c.name for c in valid]
    out["invalid"] = [c.name for c in cases if c not in valid]
    if not valid:
        out.update(exercises_change=[], mutants={}, score=0.0, note="no valid test")
        return out
    base = solutions.materialize([], work / "base")
    on_base = run_cases(base, valid) or {}
    out["exercises_change"] = [c.name for c in valid if on_base.get(c.name) == "FAIL"]
    muts = {}
    for name, _ in solutions.MUTANTS[task]:
        m = solutions.materialize_mutant(task, name, work / f"mut-{name}")
        r = run_cases(m, valid)
        muts[name] = "run error" if r is None else ("caught" if any(v == "FAIL" for v in r.values()) else "survived")
    out["mutants"] = muts
    evaluated = [v for v in muts.values() if v != "run error"]
    out["score"] = round(sum(v == "caught" for v in evaluated) / len(evaluated), 2) if evaluated else None
    return out


if __name__ == "__main__":
    print(json.dumps(mutation(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None), indent=1))
