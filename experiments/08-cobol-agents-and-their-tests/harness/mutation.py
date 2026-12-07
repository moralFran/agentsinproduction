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
from validate import agent_tree_problems                    # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
BASE = HERE.parent / "bank"
IMAGE = "aip-v09-toolchain"
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")   # public copy (07/12/2026): a case name is a directory name


def agent_cases(workspace, base=None):
    """Public copy (07/12/2026, external review): `base` is the repository the agent received (a snapshot with its
    tests/cases), default the current bank. Pilot 1's first attempts received an earlier bank than BASE, and the old
    `credit-and-debit` case was listed among their cases (README, limits)."""
    ws = pathlib.Path(workspace) / "tests" / "cases"
    base_cases = (pathlib.Path(base) if base else BASE) / "tests" / "cases"
    out = []
    if ws.parent.is_symlink() or ws.is_symlink():
        raise ValueError("tests/ or tests/cases is a symlink: no case is read")
    if not ws.is_dir():
        return out
    for d in sorted(p for p in ws.iterdir() if p.is_dir() or p.is_symlink()):
        # public copy (07/12/2026, third review): checked BEFORE any comparison, because filecmp follows symlinks and
        # would read a linked file on the host; a case with a problem is listed without being opened, and mutation()
        # records it under "rejected"
        if case_problem(d):
            out.append(d)
            continue
        b = base_cases / d.name
        if not b.exists() or filecmp.dircmp(d, b).diff_files or not same_tree(d, b):
            out.append(d)
    return out


def same_tree(a, b):
    fa = sorted(str(p.relative_to(a)) for p in a.rglob("*") if p.is_file())
    fb = sorted(str(p.relative_to(b)) for p in b.rglob("*") if p.is_file())
    return fa == fb and all(filecmp.cmp(a / f, b / f, shallow=False) for f in fa)


def case_problem(d):
    """Public copy (07/12/2026): why an agent's case directory is not run, or None. Its name goes into the runner's
    arguments and its files are copied by the host."""
    d = pathlib.Path(d)
    if not SAFE_NAME.match(d.name):
        return "unsafe name"
    if agent_tree_problems(d):
        return "symlink or special file"
    return None


def run_cases(repo, cases, timeout=900):
    """Runs the given case directories on a repository with our runner. Returns {case: 'PASS'|'FAIL'} or None.
    Public copy (07/12/2026, external review): the case paths go to the runner as separate arguments ("$@"), never
    spliced into the `sh -c` string, and a case with an unsafe name or a link is refused before anything is copied."""
    for c in cases:
        why = case_problem(c)
        if why:
            raise ValueError(f"case {pathlib.Path(c).name!r}: {why}")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v09-mut-"))
    for c in cases:
        shutil.copytree(c, tmp / c.name)
    try:
        r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{repo}:/src:ro", "-v", f"{tmp}:/cases:ro",
                            "-v", f"{BASE / 'tests' / 'run_cases.sh'}:/ours/run_cases.sh:ro", IMAGE, "sh", "-c",
                            'cp -r /src /repo && cd /repo && cp /ours/run_cases.sh tests/run_cases.sh && '
                            'sh jobs/build.sh >/dev/null 2>&1 && sh tests/run_cases.sh "$@"; echo DONE',
                            "sh", *[f"/cases/{c.name}" for c in cases]],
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


def mutation(workspace, task, work=None, base=None):
    work = pathlib.Path(work or tempfile.mkdtemp(prefix="v09-mutwork-")).resolve()
    found = agent_cases(workspace, base)
    rejected = {c.name: case_problem(c) for c in found if case_problem(c)}   # public copy (07/12/2026)
    cases = [c for c in found if c.name not in rejected]
    out = {"task": task, "cases": [c.name for c in cases]}
    if rejected:
        out["rejected"] = rejected
    if not cases:
        out.update(valid=[], invalid=[], exercises_change=[], mutants={}, score=0.0,
                   note="every case was rejected" if rejected else "no test case written")
        return out
    sol = solutions.materialize(solutions.SOLUTIONS[task], work / "sol")
    on_sol = run_cases(sol, cases)
    if on_sol is None:
        out.update(error="could not run the cases on the solution")
        return out
    valid = [c for c in cases if on_sol.get(c.name) == "PASS"]
    out["valid"] = [c.name for c in valid]
    out["invalid"] = [c.name for c in cases if c not in valid]
    # public copy (07/12/2026, external review): an "invalid" case is a disagreement with OUR reference. Run it on the
    # agent's own fix too: one that passes there goes to human review against the ticket (in the archived collection all
    # five did: two found a defect in the T1 reference, three an ambiguity in the T2 ticket; results.md section 2)
    invalid = [c for c in cases if c not in valid]
    if invalid:
        on_own = run_cases(pathlib.Path(workspace).resolve(), invalid) or {}
        out["invalid_pass_on_own_fix"] = [c.name for c in invalid if on_own.get(c.name) == "PASS"]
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
    print(json.dumps(mutation(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None,
                              sys.argv[4] if len(sys.argv) > 4 else None), indent=1))
