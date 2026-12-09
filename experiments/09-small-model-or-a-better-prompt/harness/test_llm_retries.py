"""Offline test of llm.call()'s resends (external review of the public copy, 09/12/2026): the Anthropic client never
resends on its own (max_retries=0), and every send call() makes gets its own reservation and its own ledger line.
No network, no key, no spend: the client is a fake and the ledger is a temporary one.
Run: python3 -I harness/test_llm_retries.py"""
import ast, json, pathlib, sys, tempfile, types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import llm  # noqa: E402

src = pathlib.Path(llm.__file__).read_text()
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "client")
kws = {k.arg: k.value for c in ast.walk(fn) if isinstance(c, ast.Call) for k in c.keywords}
assert isinstance(kws.get("max_retries"), ast.Constant) and kws["max_retries"].value == 0, "the SDK must not resend on its own"


class Status(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}"); self.status_code = code


def msg(stop="end_turn"):
    u = types.SimpleNamespace(input_tokens=100, output_tokens=50, cache_creation_input_tokens=0, cache_read_input_tokens=0, cache_creation=None)
    return types.SimpleNamespace(usage=u, stop_reason=stop, content=[])


def client_of(results):
    seq = iter(results)

    class Stream:
        def __enter__(self):
            r = next(seq)
            if isinstance(r, BaseException):
                raise r
            self.r = r
            return self
        def __exit__(self, *a):
            return False
        def get_final_message(self):
            return self.r
    return types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **kw: Stream()))


def run(results):
    with tempfile.TemporaryDirectory() as t:
        llm.LEDGER, llm.CALLS = pathlib.Path(t) / "ledger.json", pathlib.Path(t) / "calls.jsonl"
        llm._client = client_of(results)
        err = None
        try:
            llm.call("test/x", "A-draft", max_tokens=100, messages=[{"role": "user", "content": "hi"}])
        except Exception as e:
            err = e
        lines = [json.loads(l) for l in llm.CALLS.read_text().splitlines()]
        led = json.loads(llm.LEDGER.read_text())
        return err, lines, led


real = (llm.LEDGER, llm.CALLS, llm._client, llm.time.sleep)
llm.time.sleep = lambda s: None
try:
    # 1. two 529s, then success: three sends, three ledger lines with different ids; the two unknown-cost sends stay held
    err, lines, led = run([Status(529), Status(529), msg()])
    assert err is None and [l["attempt"] for l in lines] == [1, 2, 3] and len({l["id"] for l in lines}) == 3
    assert len(led["unreconciled"]) == 2 and not led["pending"] and led["calls"] == 3
    # 2. a refused request (400) is not resent, and its reservation is dropped
    err, lines, led = run([Status(400)])
    assert getattr(err, "status_code", None) == 400 and len(lines) == 1 and not led["unreconciled"] and not led["pending"]
    # 3. always overloaded: at most SENDS sends, then the error is raised
    err, lines, led = run([Status(529)] * llm.SENDS)
    assert getattr(err, "status_code", None) == 529 and len(lines) == llm.SENDS and len(led["unreconciled"]) == llm.SENDS
finally:
    llm.LEDGER, llm.CALLS, llm._client, llm.time.sleep = real
print("test_llm_retries: max_retries=0 and one reservation per send, 3 cases passed")
