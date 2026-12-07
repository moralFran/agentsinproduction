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
  h7  safefs: a linked file or a linked parent is never read; guard_written allows only the bank's current links
  h8  validate.assemble refuses a workspace whose `java` (the parent of the taken java/src) is a link
  h9  validate.touched lists the agent's links apart and never compares through them; the bank's data/current is not listed
  h10 the host's other reads of agent-writable places: TESTING.md, the CLI logs and the Codex login in out/, and the
      folders the agent's code wrote during validation (validate.docker raises when one holds a link)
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

# h7
import safefs
r7 = T / "r7"; (r7 / "sub").mkdir(parents=True); (r7 / "sub" / "ok.txt").write_text("fine\n")
os.symlink(secret, r7 / "sub" / "leak.txt"); os.symlink(T / "outside-dir", r7 / "linkdir")
assert safefs.read_text(r7, "sub/ok.txt") == "fine\n"
assert safefs.read_text(r7, "sub/leak.txt") is None and safefs.read_text(r7, "linkdir/control") is None
assert safefs.path_link(r7, "linkdir/control") == "linkdir"
g7 = T / "g7"; (g7 / "gen" / "20270130-1").mkdir(parents=True)
os.symlink("gen/20270130-1", g7 / "current"); os.symlink("gen/20270130-1", g7 / "current.new")
safefs.guard_written(g7)                                            # the bank's own links pass
os.symlink("/etc/hosts", g7 / "gen" / "20270130-1" / "REPORT")
try:
    safefs.guard_written(g7); raise SystemExit("h7: a planted REPORT link passed")
except ValueError:
    pass
print("h7 ok: a linked file and a linked parent are never read; only the bank's current/current.new -> gen/<name> pass the guard")

# h8
ws8 = T / "ws8"; shutil.copytree(validate.BASE, ws8, ignore=shutil.ignore_patterns("build", "data"))
outside_java = T / "outside-java"; shutil.copytree(ws8 / "java", outside_java); shutil.rmtree(ws8 / "java")
(outside_java / "src" / "MARKER_OUTSIDE.java").write_text("// not the agent's\n")
os.symlink(outside_java, ws8 / "java")
try:
    validate.assemble(ws8, T / "dest8"); raise SystemExit("h8: a linked java/ was copied")
except ValueError as e:
    assert "java" in str(e), e
assert not list((T / "dest8").rglob("MARKER_OUTSIDE.java"))          # dest8 may hold the bank's own base, never the linked files
print("h8 ok: a workspace whose java/ is a link is refused before java/src is copied")

# h9
ws9 = T / "ws9"; shutil.copytree(validate.BASE, ws9, ignore=shutil.ignore_patterns("build"), symlinks=True)
(ws9 / "README.md").unlink(); os.symlink(secret, ws9 / "README.md")
seen = []
real_cmp9 = validate.filecmp.cmp
validate.filecmp.cmp = lambda a, b, *k, **kw: seen.append(str(b)) or real_cmp9(a, b, *k, **kw)
t9 = validate.touched(ws9)
validate.filecmp.cmp = real_cmp9
assert "link or special file README.md" in t9, t9
assert not any("README.md" in x for x in seen), seen
assert not any("data/current" in x for x in t9), t9
print("h9 ok: touched() lists the agent's README.md link apart, never compares through it, and ignores the bank's data/current")

# h10
import run_attempt
ws10 = T / "ws10"; ws10.mkdir(); os.symlink(secret, ws10 / "TESTING.md")
assert safefs.read_text(ws10, "TESTING.md", errors="replace") is None
out10 = T / "out10"; out10.mkdir()
fake = T / "fake.jsonl"; fake.write_text('{"type":"result","result":"from outside","total_cost_usd":9}\n')
os.symlink(fake, out10 / "agent.jsonl"); os.symlink(fake, out10 / "last-message.txt")
assert run_attempt.summarize_claude(out10)["final"] == "" and run_attempt.summarize_codex(out10)["final"] == ""
home10 = T / "home10"; home10.mkdir(); jfile = T / "token.json"; jfile.write_text('{"tokens": {"a": 1}}')
os.symlink(jfile, home10 / "auth.json")
auth10 = T / "auth10"; auth10.mkdir(); (auth10 / "auth.json").write_text('{"tokens": {"a": 0}}')
saved = run_attempt.CODEX_AUTH; run_attempt.CODEX_AUTH = auth10
run_attempt.return_codex_auth(home10)
run_attempt.CODEX_AUTH = saved
assert (auth10 / "auth.json").read_text() == '{"tokens": {"a": 0}}' and not list(auth10.glob("auth.json.bak-*"))
mnt = T / "mnt10"; mnt.mkdir()
real_run10 = validate.subprocess.run
validate.subprocess.run = lambda *a, **k: (os.symlink("/etc/hosts", mnt / "REPORT"), subprocess.CompletedProcess(a, 0, "", ""))[1]
try:
    validate.docker(T, [(mnt, "/data")], "true"); raise SystemExit("h10: a link written during validation passed")
except ValueError:
    pass
finally:
    validate.subprocess.run = real_run10
print("h10 ok: TESTING.md, agent.jsonl, last-message.txt and the Codex login are not read or copied back through links; "
      "validate.docker raises when the agent's code left one in a mounted folder")

shutil.rmtree(T, ignore_errors=True)
print("ALL OK")
