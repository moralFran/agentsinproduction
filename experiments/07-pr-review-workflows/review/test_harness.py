"""Offline tests of the six problems found by the external review of 29/11 (no API call, temporary ledger)."""
import json, pathlib, sys, tempfile, types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import anthropic, httpx2 as httpx                                 # noqa: E402
import agent, conditions, llm                           # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp())
llm.LEDGER, llm.CALLS = tmp / "ledger.json", tmp / "calls.jsonl"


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
print("ALL OK")
