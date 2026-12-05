"""Offline tests of the six problems found by the external review of 29/11 (no API call, temporary ledger)."""
import json, pathlib, sys, tempfile, types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import anthropic, httpx2 as httpx                                 # noqa: E402
import agent, conditions, llm                           # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp())
llm.LEDGER, llm.CALLS = tmp / "ledger.json", tmp / "calls.jsonl"
llm.init_ledger(60.0, 0.0)      # public copy (05/12): a ledger is only created explicitly now


class Blk:
    def __init__(self, **d): self.d = d; self.__dict__.update(d)
    def model_dump(self, exclude_none=True): return dict(self.d)


def msg(blocks, stop, out=100):
    u = types.SimpleNamespace(input_tokens=1000, output_tokens=out, cache_creation_input_tokens=0, cache_read_input_tokens=0, cache_creation=None)
    return types.SimpleNamespace(content=[Blk(**b) for b in blocks], stop_reason=stop, usage=u)


class FakeStream:
    def __init__(self, behave): self.behave = behave
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def get_final_message(self): return self.behave()


def fake_client(behave):
    return types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **kw: FakeStream(behave)))


def ledger():
    return json.load(open(llm.LEDGER))


# 1 · a cut stream keeps its worst case held as unreconciled; a refused (400) request is released
req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
for i in range(3):
    llm._client = fake_client(lambda: (_ for _ in ()).throw(anthropic.APIConnectionError(request=req)))
    try:
        llm.call("t/1", 10, "x", max_tokens=1000, messages=[{"role": "user", "content": "hi"}])
    except anthropic.APIConnectionError:
        pass
d = ledger()
assert len(d["unreconciled"]) == 3 and d["spent"] == 0 and not d["pending"], d
assert llm.held("t/1") > 0.05
llm._client = fake_client(lambda: (_ for _ in ()).throw(anthropic.BadRequestError("bad", response=httpx.Response(400, request=req), body=None)))
try:
    llm.call("t/2", 10, "x", max_tokens=1000, messages=[{"role": "user", "content": "hi"}])
except anthropic.BadRequestError:
    pass
assert llm.held("t/2") == 0
print("1 ok: cut streams held as unreconciled", round(llm.held("t/1"), 4), "| a refused request released")

# 6 + 5 · the tool limit is checked before each call; the log keeps full tool results
calls = []
class T:
    def run(self, name, args): calls.append(name); return "X" * 50, False
seq = iter([msg([{"type": "tool_use", "id": f"u{i}", "name": "list_dir", "input": {}} for i in range(3)], "tool_use"),
            msg([{"type": "text", "text": "final"}], "end_turn")])
llm._client = fake_client(lambda: next(seq))
log = []
r = agent.run_agent("t/3", 10, "a", "sys", "user", T(), {"max_tokens": 100, "max_turns": 10, "max_tool_calls": 1}, log)
assert len(calls) == 1 and r["skipped_tool_calls"] == 2 and r["limited"] and r["complete"], r
tr = [x for x in log if "tool_results" in x][0]["tool_results"]
assert tr[0]["content"] == "X" * 50 and tr[1]["content"].startswith("not run"), tr
print("6 ok: 1 of 3 tool calls run at limit 1 | 5 ok: full tool results in the log")

# 2 · specialists: budget stop, cut JSON and a stopped verifier make the review INCOMPLETE, never "No findings"
def base(**k):
    d = {"text": "", "stop": "end_turn", "complete": True, "turns": 1, "tool_calls": 1, "skipped_tool_calls": 0, "limited": False, "error": None}
    d.update(k); return d
ctx = {"rid": "t/4", "cap": 10, "material": "m", "tools": None, "limits": {"max_tokens": 10}, "vlimits": {}, "log": [], "extra": {},
       "snap": pathlib.Path("/nonexistent")}
for label, spec_res, ver_res in [
        ("budget", base(stop="budget", complete=False), None),
        ("cut json", base(stop="max_tokens", complete=False, text="```json\n[{\"title\": \"a"), None),
        ("verifier stopped", base(text='```json\n[{"title": "t"}]\n```'), base(stop="budget", complete=False))]:
    def fake(rid, cap, role, system, user, tools, limits, log, s=spec_res, v=ver_res):
        return dict(v) if role.startswith("verifier") else dict(s)
    conditions.run_agent = fake
    ctx["extra"] = {}
    out = conditions.specialists(ctx)
    assert out["stop"] == "incomplete" and not out["complete"] and not out["text"].startswith("No findings"), (label, out)
    print(f"2 ok ({label}): stop={out['stop']} | {out['text'][:70]}")

# 3 · prove.py: an interrupted state (exit 137, 1 of 20 runs) is not proven
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "proof"))
import importlib.util
spec = importlib.util.spec_from_file_location("prove", pathlib.Path(__file__).resolve().parent.parent / "proof" / "prove.py")
prove = importlib.util.module_from_spec(spec); spec.loader.exec_module(prove)
S = {"base": {"verdict": "pass", "runs": 1, "container_exit": 137}, "pr": {"verdict": "fail-expected", "runs": 20, "container_exit": 0},
     "fix": {"verdict": "pass", "runs": 1, "container_exit": 137}}
assert prove.proven(S, 20) is False
S2 = {k: dict(v, runs=20, container_exit=0) for k, v in S.items()}
S2["pr"]["failures"] = 20                  # public copy (05/12): proven() also requires every PR repetition to fail
assert prove.proven(S2, 20) is True
print("3 ok: interrupted states are not proven; complete ones are")

# --- second review (29/11) ------------------------------------------------------------------------------------
import subprocess, shutil
# 2b · reconcile: no --usd, or a valid id followed by an unknown one, changes NOTHING
before = open(llm.LEDGER).read()
env = {**__import__("os").environ}
def rec(*args):
    code = f"import sys,pathlib;sys.path.insert(0,'.');import llm;llm.LEDGER=pathlib.Path('{llm.LEDGER}');llm.CALLS=pathlib.Path('{llm.CALLS}');sys.argv=['llm.py',*{list(args)!r}];llm.main()"
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=pathlib.Path(__file__).resolve().parent)
uid = next(iter(json.load(open(llm.LEDGER))["unreconciled"]))
r1 = rec("--reconcile", "all"); r2 = rec("--reconcile", uid, "nope", "--usd", "0.5"); r3 = rec("--reconcile", uid, "--usd", "nan")
assert "needs --usd" in r1.stderr and "nothing changed" in r2.stderr and "needs --usd" in r3.stderr, (r1.stderr[-200:], r2.stderr[-200:], r3.stderr[-200:])
assert open(llm.LEDGER).read() == before
r4 = rec("--reconcile", uid, "--usd", "0.1")                       # and a valid one does settle
assert r4.returncode == 0 and uid not in json.load(open(llm.LEDGER))["unreconciled"], r4.stderr[-300:]
print("2b ok: no --usd, an unknown id or --usd nan change nothing (expected errors checked); a valid reconcile settles")

# 4b · a json list of strings or numbers, or a finding missing fields, is incomplete (never 'No findings')
for bad in ['```json\n["a", 3]\n```', '```json\n[{"title": "t"}]\n```']:
    conditions.run_agent = lambda rid, cap, role, system, user, tools, limits, log, b=bad: base(text=b)
    out = conditions.specialists(dict(ctx, extra={}))
    assert out["stop"] == "incomplete" and not out["text"].startswith("No findings"), out
print("4b ok: malformed findings lists make B incomplete")

# 5b · B's metrics add up every stage (specialists, verifiers, synthesis)
good = '```json\n[{"title":"t","location":"a.py:1","type":"bug","trigger":"x","consequence":"y","evidence":"z"}]\n```'
def fake(rid, cap, role, system, user, tools, limits, log):
    if role.startswith("verifier"):
        return base(text='```json\n{"verdict": "refuted", "reason": "r"}\n```', turns=3, tool_calls=7, limited=True)
    return base(text=good, turns=2, tool_calls=1)
conditions.run_agent = fake
out = conditions.specialists(dict(ctx, extra={}))
assert out["tool_calls"] == 4 * 1 + 4 * 7 and out["turns"] == 4 * 2 + 4 * 3 and out["limited"] is True, out
print(f"5b ok: B counts {out['tool_calls']} tool calls and {out['turns']} turns over all stages, limited={out['limited']}")

# 6b · the judging reserve holds on every non-judge call; judge calls may use it
d = json.load(open(llm.LEDGER)); d.update(spent=56.5, total_cap=60.0, judge_reserve=3.0, unreconciled={}, pending={})
json.dump(d, open(llm.LEDGER, "w"))
llm._client = fake_client(lambda: msg([{"type": "text", "text": "ok"}], "end_turn"))
try:
    llm.call("t/6", 10, "plain", max_tokens=30000, messages=[{"role": "user", "content": "hi"}]); raise AssertionError("not refused")
except llm.BudgetExceeded:
    pass
llm.call("t/6", 10, "judge:1", max_tokens=30000, messages=[{"role": "user", "content": "hi"}])
print("6b ok: a review call into the judging reserve is refused; a judge call is allowed")

# 3b · two attempts of the same review get separate ids, folders and costs
import run as runmod
work = pathlib.Path(tempfile.mkdtemp()); (work / "runs").mkdir()
runmod.HERE, runmod.WORK = work, work
import paths                                                     # public copy (05/12): outputs go to the run's directory
paths.OUT, paths.RUNS, paths.LEDGER = work, work / "runs", llm.LEDGER
d = json.load(open(llm.LEDGER)); d.update(spent=0.0); json.dump(d, open(llm.LEDGER, "w"))
costs = iter([0.75, 0.20])
def cond_fake(c):
    u = next(costs)
    with llm._Ledger() as L:
        L["reviews"].setdefault(c["rid"], {"spent": 0.0, "calls": 0})["spent"] += u; L["spent"] += u
    return {"text": "r", "stop": "end_turn", "complete": True, "limited": False, "turns": 1, "tool_calls": 0, "skipped_tool_calls": 0, "error": None}
runmod.CONDITIONS["P"] = cond_fake
for _ in range(2):
    sys.argv = ["run.py", "smoke-celery-9604", "P", "1"]; runmod.main()
a1, a2 = (json.load(open(work / "runs" / f"smoke-celery-9604__P__r1__a{i}.json")) for i in (1, 2))
assert a1["review"] != a2["review"] and a1["log"] != a2["log"] and (a1["usd"], a2["usd"]) == (0.75, 0.2), (a1["usd"], a2["usd"])
print("3b ok: attempts a1/a2 have their own id, folder and cost (0.75 and 0.20)")
# 3c · an attempt interrupted BEFORE its summary keeps its number: the next run is a new attempt
(work / "runs" / "smoke-celery-9604__P__r1__a3.started").write_text("interrupted")
costs = iter([0.20])
sys.argv = ["run.py", "smoke-celery-9604", "P", "1"]; runmod.main()
assert (work / "runs" / "smoke-celery-9604__P__r1__a4.json").exists() and not (work / "runs" / "smoke-celery-9604__P__r1__a3.json").exists()
print("3c ok: an interrupted attempt (a3, no summary) is not reused; the next run is a4")
# 7 · judge_call (external review of 01/12): every send is accounted on its own; finish must be STOP
import io, socket, urllib.error, urllib.request                                  # noqa: E402
d = json.load(open(llm.LEDGER)); d.update(spent=0.0, total_cap=60.0, unreconciled={}, pending={}); json.dump(d, open(llm.LEDGER, "w"))
llm._gcloud_token = lambda: "tok"
llm.time.sleep = lambda s: None


class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


def ok(finish="STOP", text='{"claims": []}'):
    return Resp(json.dumps({"candidates": [{"finishReason": finish, "content": {"parts": [{"text": text}]}}],
                            "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100, "thoughtsTokenCount": 0}}).encode())


def http(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


def script(*steps):
    it = iter(steps)
    def fake(req, timeout=None):
        x = next(it)
        if isinstance(x, BaseException):
            raise x
        return x
    llm_urlopen = urllib.request.urlopen
    urllib.request.urlopen = fake
    return llm_urlopen


def held():
    L = ledger(); return len(L["unreconciled"]), round(sum(x["worst"] for x in L["unreconciled"].values()), 6), len(L["pending"])

# 7a · 401 -> fresh token -> timeout: the timed-out send stays held (was: released as "401, not billed")
orig = script(http(401), socket.timeout("read"))
try:
    llm.judge_call("t/7a", "judge:test", "p" * 100, max_out=1000); raise SystemExit("7a: should raise")
except socket.timeout:
    pass
assert held()[0] == 1 and held()[2] == 0, held()
print("7a ok: 401 -> retry -> timeout keeps the timed-out send held, the 401 send released")
# 7b · 500 -> success: the 500 send stays held, the success is charged
before_spent = ledger()["spent"]
script(http(500), ok())
assert llm.judge_call("t/7b", "judge:test", "p" * 100, max_out=1000) == {"claims": []}
assert held()[0] == 2 and ledger()["spent"] > before_spent, (held(), ledger()["spent"])
print("7b ok: 500 -> success keeps the 500 send held and charges the success")
# 7c · MAX_TOKENS with valid JSON is not accepted
script(ok(finish="MAX_TOKENS"))
try:
    llm.judge_call("t/7c", "judge:test", "p" * 100, max_out=1000); raise SystemExit("7c: should raise")
except llm.JudgeOutputError as e:
    assert e.finish == "MAX_TOKENS"
print("7c ok: finishReason MAX_TOKENS with valid JSON raises JudgeOutputError")
# 7d · 429 twice then success: both 429 sends released, nothing held, one success charged
n0 = held()[0]
script(http(429), http(429), ok())
assert llm.judge_call("t/7d", "judge:test", "p" * 100, max_out=1000) == {"claims": []} and held()[0] == n0 and held()[2] == 0
print("7d ok: 429, 429, success -> nothing new held, no pending left")
urllib.request.urlopen = orig

# --- external review of the public copy (05/12) -----------------------------------------------------------------
import os                                                                          # noqa: E402
REVIEW = pathlib.Path(__file__).resolve().parent
# 8a · no ledger, no call: a missing ledger is an error, never a default without the judging reserve
real = llm.LEDGER
llm.LEDGER = tmp / "missing" / "ledger.json"
llm._client = fake_client(lambda: msg([{"type": "text", "text": "ok"}], "end_turn"))
try:
    llm.call("t/8a", 10, "x", max_tokens=10, messages=[{"role": "user", "content": "hi"}]); raise SystemExit("8a: should raise")
except RuntimeError as e:
    assert "--init" in str(e) and not llm.LEDGER.exists()
llm.LEDGER = real
print("8a ok: a missing ledger refuses the call and creates nothing")
# 8b · a new collection needs a clean directory and an explicit cap and reserve; review/ itself is the archived run
def py(args, run_dir=None):
    env = {k: v for k, v in os.environ.items() if k != "V08_RUN_DIR"}
    if run_dir:
        env["V08_RUN_DIR"] = str(run_dir)
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=REVIEW, env=env)
r = py(["collect.py"])
assert r.returncode != 0 and "archived run" in r.stderr and "COLLECTION DONE" not in r.stdout, (r.stdout[-200:], r.stderr[-200:])
new = pathlib.Path(tempfile.mkdtemp()) / "run1"
r = py(["collect.py"], new)
assert r.returncode != 0 and "no ledger" in r.stderr and "COLLECTION DONE" not in r.stdout, r.stderr[-200:]
assert py(["llm.py", "--init", "--cap", "60"], new).returncode != 0 and not (new / "ledger.json").exists()
r = py(["llm.py", "--init", "--cap", "60", "--judge-reserve", "6"], new)
L = json.load(open(new / "ledger.json"))
assert r.returncode == 0 and (L["total_cap"], L["judge_reserve"], L["spent"]) == (60.0, 6.0, 0.0), (r.stderr[-200:], L)
assert py(["llm.py", "--init", "--cap", "60", "--judge-reserve", "6"], new).returncode != 0          # never twice
assert py(["llm.py", "--init", "--cap", "60", "--judge-reserve", "6"]).returncode != 0                # never in review/
for script in (["judge.py", "--stage", "blind"], ["audit_inconclusive.py"], ["codex_review.py", "--sample"]):
    r = py(script)
    assert r.returncode != 0 and "archived run" in r.stderr, (script, r.stderr[-200:])
print("8b ok: collect/judge/audit/codex refuse the archived run; --init needs both values, a clean directory, once")
# 8c · the SDK never retries inside one reservation: a 500 is one send and stays held; a 401 is one send, released
sends = []
def handler(req):
    sends.append(req.url.path)
    code = 500 if len(sends) == 1 else 401
    return httpx.Response(code, json={"type": "error", "error": {"type": "api_error", "message": "test"}})
RealAnthropic, real_sub = anthropic.Anthropic, llm.subprocess
anthropic.Anthropic = lambda **kw: RealAnthropic(**kw, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
llm.subprocess = types.SimpleNamespace(run=lambda *a, **k: types.SimpleNamespace(stdout="test-key\n"))
llm._client = None
d = json.load(open(llm.LEDGER)); d.update(spent=0.0, total_cap=60.0, judge_reserve=0.0, unreconciled={}, pending={}); json.dump(d, open(llm.LEDGER, "w"))
for want in (anthropic.InternalServerError, anthropic.AuthenticationError):
    try:
        llm.call("t/8c", 10, "x", max_tokens=100, messages=[{"role": "user", "content": "hi"}]); raise SystemExit("8c: should raise")
    except want:
        pass
assert llm.client().max_retries == 0 and len(sends) == 2, (llm.client().max_retries, sends)
d = json.load(open(llm.LEDGER))
assert len(d["unreconciled"]) == 1 and not d["pending"] and d["reviews"]["t/8c"]["calls"] == 2, d
anthropic.Anthropic, llm.subprocess, llm._client = RealAnthropic, real_sub, None
print("8c ok: 500 then 401 -> two calls, two sends; the 500 stays held, the 401 is released")
# 8d · the judge and the audit only read files inside the PR's copy (symlinks resolved)
import judge, audit_inconclusive, tools                                            # noqa: E402
w = pathlib.Path(tempfile.mkdtemp())
tree = w / "snapshots" / "t-case" / "tree"; (tree / "pkg").mkdir(parents=True)
(tree / "pkg" / "a.py").write_text("x = 1\n")
(w / "outside.py").write_text("SECRET = 1\n")
(tree / "pkg" / "evil.py").symlink_to(w / "outside.py")
(tree.parent / "pr.diff").write_text("diff --git a/pkg/a.py b/pkg/a.py\ndiff --git a/pkg/evil.py b/pkg/evil.py\n")
judge.WORK = audit_inconclusive.WORK = w
assert tools.inside(tree, "pkg/a.py") and not any(tools.inside(tree, x) for x in ("pkg/evil.py", "../outside.py", str(w / "outside.py")))
assert "x = 1" in judge.excerpt("t-case", "pkg/a.py:1")
for loc in ("pkg/evil.py:1", "../outside.py:1", str(w / "outside.py") + ":1"):
    assert judge.excerpt("t-case", loc) == "(no readable file at the cited location)", loc
for loc in ("pkg/evil.py:1", "evil.py", "../outside.py", ""):
    diff, code, how, files = audit_inconclusive.context("t-case", loc)
    assert "SECRET" not in code and "pkg/evil.py" not in files, (loc, files)
print("8d ok: excerpt() and the audit's context() refuse '..', absolute paths and a symlink out of the copy")

# --- second external review of the public copy (05/12) ----------------------------------------------------------
# 8e · the blind key is frozen once judging started; an incomplete or empty set is never judged
r8 = pathlib.Path(tempfile.mkdtemp())
paths.RUNS, paths.CODEX_RUNS, judge.J = r8 / "runs", r8 / "codex-runs", r8 / "judge"
paths.RUNS.mkdir(); paths.CODEX_RUNS.mkdir()
try:
    judge.blind(); raise SystemExit("8e: an empty set should be refused")
except SystemExit as e:
    assert "missing" in str(e), e
cases8 = judge.S["bug_cases"] + judge.S["controls"]
for case in cases8:
    for cond in "PABC":
        (paths.RUNS / f"{case}__{cond}__r1__a1.json").write_text(json.dumps(
            {"attempt": 1, "complete": True, "stop": "end_turn", "report": f"review of {case} by {cond}"}))
try:
    judge.blind(); raise SystemExit("8e: a set without Codex should be refused")
except SystemExit as e:
    assert f"{len(cases8)} of {5 * len(cases8)} reviews missing" in str(e), e
for case in cases8:
    (paths.CODEX_RUNS / f"{case}.json").write_text(json.dumps({"exit": 0, "report": f"codex review of {case}"}))
judge.blind()
key0 = (judge.J / "key.json").read_text()
judge.blind()                                                   # same reviews: nothing changes
(judge.J / "claims.json").write_text(json.dumps({"R01": []}))   # judging started
c0 = cases8[0]
(paths.RUNS / f"{c0}__P__r1__a2.json").write_text(json.dumps(    # a later attempt changes one review's content
    {"attempt": 2, "complete": True, "stop": "end_turn", "report": "a different review"}))
try:
    judge.blind(); raise SystemExit("8e: a changed set after judging started should be refused")
except SystemExit as e:
    assert "changed after judging started" in str(e), e
assert (judge.J / "key.json").read_text() == key0
print(f"8e ok: blind refuses an empty or incomplete set; with votes cached, a changed review is refused and the key stays")
# 8f · a collection where every run fails is INCOMPLETE (exit 1), never COLLECTION DONE; the judge refuses it too
code = ("import runpy, subprocess, sys, types; "
        "subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=1, stdout='', stderr='boom'); "
        "sys.argv = ['collect.py']; runpy.run_path('collect.py', run_name='__main__')")
r = py(["-c", code], new)
assert r.returncode == 1 and "INCOMPLETE" in r.stdout and "COLLECTION DONE" not in r.stdout, (r.returncode, r.stdout[-300:], r.stderr[-300:])
r = py(["judge.py", "--stage", "blind"], new)
assert r.returncode != 0 and "missing" in r.stderr, r.stderr[-200:]
print("8f ok: every run failing -> INCOMPLETE, exit 1; blind refuses the empty set")
# 8g · the archived ledger is read-only: --reconcile refuses it, --status only reads (on a copy of review/)
arch = pathlib.Path(tempfile.mkdtemp())
for f in ("llm.py", "paths.py", "ledger.json"):
    shutil.copy(REVIEW / f, arch / f)
before = (arch / "ledger.json").read_bytes()
env = {k: v for k, v in os.environ.items() if k != "V08_RUN_DIR"}
r = subprocess.run([sys.executable, "llm.py", "--reconcile", "all", "--usd", "0"], cwd=arch, capture_output=True, text=True, env=env)
assert r.returncode != 0 and "read-only" in r.stderr and (arch / "ledger.json").read_bytes() == before, r.stderr[-200:]
r = subprocess.run([sys.executable, "llm.py", "--status"], cwd=arch, capture_output=True, text=True, env=env)
assert r.returncode == 0 and '"unreconciled": 8' in r.stdout and (arch / "ledger.json").read_bytes() == before, (r.stdout, r.stderr[-200:])
print("8g ok: --reconcile on the archived ledger is refused and changes nothing; --status reads it (8 held calls)")

# --- third external review of the public copy (05/12) -----------------------------------------------------------
# 8h · the collector and the judge use the same attempt rule: a first infrastructure failure and an account refusal
#      are pending for both; a second infrastructure failure is the result for both
r9 = pathlib.Path(tempfile.mkdtemp()) / "run"
assert py(["llm.py", "--init", "--cap", "60", "--judge-reserve", "6"], r9).returncode == 0
(r9 / "runs").mkdir(); (r9 / "codex-runs").mkdir()
def put(case, cond, n, stop, report="r"):
    (r9 / "runs" / f"{case}__{cond}__r1__a{n}.started").write_text("t")
    (r9 / "runs" / f"{case}__{cond}__r1__a{n}.json").write_text(json.dumps(
        {"review": f"{case}/{cond}/r1/a{n}", "attempt": n, "complete": stop == "end_turn", "stop": stop, "report": report}))
for case in cases8:
    for cond in "PABC":
        if (case, cond) not in (("grpc-go-9226", "C"), ("django-22039", "C")):
            put(case, cond, 1, "end_turn", f"review of {case} by {cond}")
    (r9 / "codex-runs" / f"{case}.json").write_text(json.dumps({"exit": 0, "report": f"codex review of {case}"}))
put("grpc-go-9226", "C", 1, "infra_error", "")
put("django-22039", "C", 1, "account_refused", "")
collect_failing = ("import runpy, subprocess, sys, types; "
                   "subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=1, stdout='', stderr='boom'); "
                   "sys.argv = ['collect.py']; runpy.run_path('collect.py', run_name='__main__')")
r = py(["-c", collect_failing], r9)
assert r.returncode == 1 and "INCOMPLETE: 2 of 72" in r.stdout, (r.returncode, r.stdout[-300:])
r = py(["judge.py", "--stage", "blind"], r9)
assert r.returncode != 0 and "2 of 90 reviews missing" in r.stderr and "grpc-go-9226/C" in r.stderr and "django-22039/C" in r.stderr, r.stderr[-300:]
put("grpc-go-9226", "C", 2, "infra_error", "")                    # second infrastructure failure: the result
put("django-22039", "C", 2, "end_turn", "review of django-22039 by C")
r = py(["-c", collect_failing], r9)
assert r.returncode == 4 and "1 of 72 reviews are two infrastructure failures" in r.stdout and "grpc-go-9226/C" in r.stdout, (r.returncode, r.stdout[-300:])
r = py(["judge.py", "--stage", "blind"], r9)
k9 = json.load(open(r9 / "judge" / "key.json"))
pick = {(v["case"], v["condition"]): v for v in k9.values()}
assert r.returncode == 0 and len(k9) == 90 and pick[("grpc-go-9226", "C")]["attempt"] == 2 \
    and pick[("django-22039", "C")]["attempt"] == 2 and pick[("django-22039", "C")]["stop"] == "end_turn", (r.stderr[-300:], len(k9))
print("8h ok: first infra failure and account refusal -> INCOMPLETE 2 of 72 and blind refuses both; "
      "after a 2nd failure and a real attempt -> collector exit 4, blind judges attempt 2 of each")

# --- review of the public copy and the video cut (05/12) ---------------------------------------------------------
# 9a · prove.py: fail-expected needs EVERY repetition to fail, each with the expected reason
rep_ = lambda body, code: f"{body}\n__V08_EXIT={code}\n"
R = "got: internal want: canceled"
assert "2>&1" in prove.test_cmd({"lang": "go", "test": "go test ./x"}, 3)
assert prove.pr_verdict(prove.repetitions(rep_(R, 1) * 3, "got: internal")) == "fail-expected"
assert prove.pr_verdict(prove.repetitions(rep_(R, 1) * 2 + rep_("ok", 0), "got: internal")) == "fail-intermittent"
assert prove.pr_verdict(prove.repetitions(rep_(R, 1) + rep_("panic: other", 1), "got: internal")) == "fail-other"
assert prove.pr_verdict(prove.repetitions(rep_("FAILED", 1) + "stderr: " + R, "got: internal")) == "fail-expected"   # legacy log
S3 = {"base": {"verdict": "pass", "runs": 20, "container_exit": 0}, "fix": {"verdict": "pass", "runs": 20, "container_exit": 0},
      "pr": {"verdict": "fail-expected", "runs": 20, "container_exit": 0, "failures": 19}}
assert prove.proven(S3, 20) is False and prove.proven(dict(S3, pr=dict(S3["pr"], failures=20)), 20) is True
print("9a ok: 3/3 with the reason -> fail-expected; 2/3 -> fail-intermittent (not proven); a failure without it -> "
      "fail-other; 19/20 failures never proven")
# 9b · judge.py: every stage's answer is checked; one retry; never an empty list or a verdict outside the enum
real_jc = judge.judge_call
def scripted(*answers):
    it, calls = iter(answers), []
    def jc(review_id, role, prompt, max_out=4096, cap=1.0):
        calls.append(max_out); a = next(it)
        if isinstance(a, Exception):
            raise a
        return a
    judge.judge_call = jc
    return calls
calls = scripted({"items": []}, {"claims": [{"claim": "x"}]})
assert judge.ask("t", "judge:norm", "p", 100, check=judge.check_norm) == {"claims": [{"claim": "x"}]} and len(calls) == 2
for bad in ({"items": []}, {"claims": "none"}, {"claims": [{"claim": "x"}, "y"]}):
    scripted(bad, bad)
    try:
        judge.ask("t", "judge:norm", "p", 100, check=judge.check_norm); raise SystemExit(f"9b: {bad} accepted")
    except llm.JudgeOutputError as e:
        assert e.finish == "SCHEMA"
for bad in ({"verdict": "yes", "claim_ids": ["1"]}, {"verdict": "yes", "claim_ids": []}, {"verdict": "yes", "claim_ids": [5]},
            {"verdict": "maybe", "claim_ids": []}, {"verdict": "partial", "claim_ids": [True]}):
    try:
        judge.check_detect(bad, 3); raise SystemExit(f"9b: {bad} accepted")
    except llm.JudgeOutputError:
        pass
assert judge.check_detect({"verdict": "no", "claim_ids": None}, 3) and judge.check_detect({"verdict": "yes", "claim_ids": [2]}, 3)
scripted({"verdict": "maybe"}, {"verdict": "possibly"})
try:
    judge.ask("t", "judge:noise", "p", 100, check=judge.check_noise); raise SystemExit("9b: verdict out of enum accepted")
except llm.JudgeOutputError as e:
    assert e.finish == "SCHEMA"
calls = scripted(llm.JudgeOutputError("t: output is not JSON", "STOP"), {"verdict": "refuted", "reason": "r"})
assert judge.ask("t", "judge:noise", "p", 100, check=judge.check_noise)["verdict"] == "refuted" and len(calls) == 2
calls = scripted(llm.JudgeOutputError("cut", "MAX_TOKENS"), {"claims": []})
assert judge.ask("t", "judge:norm", "p", 100, check=judge.check_norm) == {"claims": []} and calls == [100, 200]
judge.judge_call = real_jc
print("9b ok: missing/wrong 'claims', bad claim_ids and verdicts outside the enum are refused after one retry; "
      "a non-JSON answer and a cut answer get one retry")
# 9c · collect.py: on resume the next block's estimate uses the largest finished block, rebuilt from the ledger
r10 = pathlib.Path(tempfile.mkdtemp()) / "run"
assert py(["llm.py", "--init", "--cap", "60", "--judge-reserve", "6"], r10).returncode == 0
(r10 / "runs").mkdir()
first = json.load(open(REVIEW.parent / "cases" / "sample.json"))["order"][0]
L = json.load(open(r10 / "ledger.json"))
for cond in "PABC":
    (r10 / "runs" / f"{first}__{cond}__r1__a1.started").write_text("t")
    (r10 / "runs" / f"{first}__{cond}__r1__a1.json").write_text(json.dumps({"attempt": 1, "complete": True, "stop": "end_turn", "report": "r"}))
    L["reviews"][f"{first}/{cond}/r1/a1"] = {"spent": 7.5, "calls": 1, "cap": 6}
L["spent"] = 30.0
(r10 / "ledger.json").write_text(json.dumps(L))
r = py(["-c", collect_failing], r10)
assert r.returncode == 2 and "STOP before" in r.stdout and "est 37.50" in r.stdout, (r.returncode, r.stdout[-300:])
print("9c ok: after a restart, a finished block of US$ 30 sets the next estimate (37.50) and stops the collection under the cap")
print("ALL OK")
