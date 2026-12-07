#!/usr/bin/env python3
"""Offline checks for the harness changes of 07/12/2026 (external review of the public copy). No Docker, no model call.

  h1  validate.assemble refuses a symlink or a FIFO in a tree the agent controlled, and copies nothing from it
  h2  mutation.case_problem / run_cases refuse an unsafe case name or a case with a link, before any copy or docker run
  h3  mutation.run_cases passes the case paths as separate arguments ("$@"), never inside the sh -c string
  h4  mutation.agent_cases attributes cases against the snapshot the agent received (base=), not only the current bank
  h5  on the archived attempts of pilot 2 (base = bank), agent_cases gives the recorded cases, and every recorded case
      name of the 30 attempts is a safe name: the changes do not alter what the collection measured
  h6  agent_cases never compares (filecmp follows links) a case with a symlink, nor a symlinked case directory: they
      are listed unread, and mutation() records them under "rejected" without running anything (third review, 07/12)
Usage: python3 harness/test_hardening.py
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mutation, validate                                   # noqa: E402

ROOT = HERE.parent
T = pathlib.Path(tempfile.mkdtemp(prefix="v09-hard-"))

# h1
ws = T / "ws1"
shutil.copytree(validate.BASE, ws, ignore=shutil.ignore_patterns("build", "data"))
secret = T / "outside-secret.txt"; secret.write_text("not for the agent\n")
os.symlink(secret, ws / "cobol" / "LEAK.cbl")
try:
    validate.assemble(ws, T / "dest1"); raise SystemExit("h1: a symlink in cobol/ was copied")
except ValueError as e:
    assert "LEAK.cbl" in str(e), e
assert not (T / "dest1" / "cobol" / "LEAK.cbl").exists()
(ws / "cobol" / "LEAK.cbl").unlink()
os.mkfifo(ws / "java" / "src" / "pipe")
try:
    validate.assemble(ws, T / "dest2"); raise SystemExit("h1: a FIFO in java/src was accepted")
except ValueError as e:
    assert "pipe" in str(e), e
(ws / "java" / "src" / "pipe").unlink()
validate.assemble(ws, T / "dest3")                         # a clean workspace still assembles
print("h1 ok: a symlink in cobol/ and a FIFO in java/src are refused before any copy; a clean tree assembles")

# h2
cases = T / "cases"; cases.mkdir()
bad_name = cases / "x; touch pwned"; bad_name.mkdir(); (bad_name / "control").write_text("20270129\n")
linked = cases / "linked"; linked.mkdir(); os.symlink(secret, linked / "accounts.txt")
good = cases / "good-case_1.v2"; good.mkdir(); (good / "control").write_text("20270129\n")
assert mutation.case_problem(bad_name) == "unsafe name"
assert mutation.case_problem(linked) == "symlink or special file"
assert mutation.case_problem(good) is None
calls = []
real_run = subprocess.run
subprocess.run = lambda *a, **k: calls.append(a) or subprocess.CompletedProcess(a, 0, "PASS good-case_1.v2\nDONE\n", "")
for c in (bad_name, linked):
    try:
        mutation.run_cases(T, [c]); raise SystemExit(f"h2: {c.name!r} was run")
    except ValueError:
        pass
assert not calls, "h2: docker was called for a refused case"
print("h2 ok: an unsafe name ('x; touch pwned') and a case with a symlink are refused before any copy or docker run")

# h3
res = mutation.run_cases(T, [good])
subprocess.run = real_run
argv = calls[-1][0]
script = argv[argv.index("-c") + 1]
assert '"$@"' in script and "/cases/" not in script, script
assert argv[-2:] == ["sh", "/cases/good-case_1.v2"], argv[-2:]
assert res == {"good-case_1.v2": "PASS"}, res
print('h3 ok: the case paths are separate arguments after the script ("$@"); the sh -c string holds no case name')

# h4
ws4 = T / "ws4"; shutil.copytree(validate.BASE, ws4, ignore=shutil.ignore_patterns("build", "data"))
snap = T / "received"; shutil.copytree(validate.BASE / "tests", snap / "tests")
changed = sorted(p.name for p in (snap / "tests" / "cases").iterdir() if p.is_dir())[0]
(snap / "tests" / "cases" / changed / "control").write_text("19990101\n")   # the snapshot differs from today's bank
assert [c.name for c in mutation.agent_cases(ws4)] == []
assert [c.name for c in mutation.agent_cases(ws4, snap)] == [changed]
print(f"h4 ok: with base= the snapshot, an old case that differs from it ({changed}) is listed; against the current bank it is not")

# h5
n_safe = 0
for d in sorted((ROOT / "work" / "attempts").iterdir()):
    rec = json.loads((d / "attempt.json").read_text())
    names = (rec.get("mutation") or {}).get("cases", [])
    assert all(mutation.SAFE_NAME.match(x) for x in names), (d.name, names)
    n_safe += len(names)
    if (d / "base").read_text().strip() == "bank" and (d / "repo").is_dir():
        got = [c.name for c in mutation.agent_cases(d / "repo")]
        assert got == names, (d.name, got, names)
        assert all(mutation.case_problem(d / "repo" / "tests" / "cases" / x) is None for x in names), d.name
print(f"h5 ok: all {n_safe} recorded case names are safe; pilot 2's rebuilt attempts give their recorded cases, none refused")
# h6
import filecmp
ws6 = T / "ws6"; shutil.copytree(validate.BASE, ws6, ignore=shutil.ignore_patterns("build", "data"))
outside = T / "outside-control"; outside.write_text("20270129\n")
old_case = sorted(p for p in (ws6 / "tests" / "cases").iterdir() if p.is_dir())[0]
(old_case / "control").unlink(); os.symlink(outside, old_case / "control")       # an existing case, one file now a link
outside_dir = T / "outside-dir"; shutil.copytree(old_case, outside_dir, symlinks=True)
os.symlink(outside_dir, ws6 / "tests" / "cases" / "linked-dir")                   # a whole case directory as a link
touched = []
real_dircmp, real_cmp = filecmp.dircmp, filecmp.cmp
def spy_dircmp(a, b, *k, **kw):
    touched.append(str(a)); return real_dircmp(a, b, *k, **kw)
def spy_cmp(a, b, *k, **kw):
    touched.append(str(a)); return real_cmp(a, b, *k, **kw)
mutation.filecmp.dircmp, mutation.filecmp.cmp = spy_dircmp, spy_cmp
got = [c.name for c in mutation.agent_cases(ws6)]
mutation.filecmp.dircmp, mutation.filecmp.cmp = real_dircmp, real_cmp
assert old_case.name in got and "linked-dir" in got, got
assert not any(old_case.name in x or "linked-dir" in x or "outside" in x for x in touched), touched
subprocess.run = lambda *a, **k: (_ for _ in ()).throw(SystemExit("h6: docker was called"))
res = mutation.mutation(ws6, "T2", T / "mut6")
subprocess.run = real_run
assert set(res.get("rejected", {})) == {old_case.name, "linked-dir"} and res["cases"] == [], res
print(f"h6 ok: a case with a linked file ({old_case.name}) and a linked case directory are listed without filecmp touching them, "
      "and mutation() rejects both without running anything")

shutil.rmtree(T, ignore_errors=True)
print("ALL OK")
