"""Gate P4 (design §8): the V10 spend guard uses its own ledger and a US$25 Claude cap, and its rules hold.

No network and no model call: the client is replaced by a fake. Run: .venv/bin/python -m pytest -q harness/test_budget.py
(or plain python: it runs the checks itself).
"""
import json
import pathlib
import sys
import tempfile
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import llm  # noqa: E402

V10 = pathlib.Path(__file__).resolve().parent.parent


class FakeStatus(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}"); self.status_code = code


def fake_client(result):
    class Stream:
        def __enter__(self):
            if isinstance(result, BaseException):
                raise result
            return self
        def __exit__(self, *a):
            return False
        def get_final_message(self):
            return result
    return types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **kw: Stream()))


def message(inp, out):
    u = types.SimpleNamespace(input_tokens=inp, output_tokens=out, cache_creation_input_tokens=0,
                              cache_read_input_tokens=0, cache_creation=None)
    return types.SimpleNamespace(usage=u, stop_reason="end_turn", content=[])


def with_tmp_ledger(fn):
    def run():
        real = (llm.LEDGER, llm.CALLS, llm._client)
        with tempfile.TemporaryDirectory() as t:
            llm.LEDGER = pathlib.Path(t) / "ledger.json"; llm.CALLS = pathlib.Path(t) / "calls.jsonl"
            try:
                fn()
            finally:
                llm.LEDGER, llm.CALLS, llm._client = real
    run.__name__ = fn.__name__
    return run


def test_config_is_v10():
    assert llm.LEDGER == V10 / "ledger.json"
    assert llm.CALLS == V10 / "ledger-calls.jsonl"
    assert V10.name == "v10-specialist"
    assert llm.CAPS == {"claude": 25.0, "judge": 6.0}
    assert llm.MODEL == "claude-opus-5-5"


def test_real_ledger_caps_match_if_present():
    if llm.LEDGER.exists():
        assert json.loads(llm.LEDGER.read_text())["caps"] == llm.CAPS


KW = {"max_tokens": 8000, "messages": [{"role": "user", "content": "x" * 400}]}


@with_tmp_ledger
def test_success_books_real_cost():
    llm._client = fake_client(message(400, 2500))
    llm.call("t", "draft", **KW)
    s = llm.status()
    assert abs(s["spent"]["claude"] - (400 * 4 + 2500 * 20) / 1e6) < 1e-4
    assert s["held"]["claude"] == 0 and s["pending"] == 0


@with_tmp_ledger
def test_refuses_past_cap():
    llm._client = fake_client(message(400, 2500))
    with llm._Ledger() as d:
        d["spent"]["claude"] = 25.0 - llm.worst_case(KW) / 2
    try:
        llm.call("t", "draft", **KW)
        raise AssertionError("call past the cap was not refused")
    except llm.BudgetExceeded:
        pass
    assert llm.status()["pending"] == 0


@with_tmp_ledger
def test_unknown_failure_stays_held():
    llm._client = fake_client(TimeoutError("cut"))
    try:
        llm.call("t", "draft", **KW)
    except TimeoutError:
        pass
    s = llm.status()
    assert s["unreconciled"] == 1 and abs(s["held"]["claude"] - llm.worst_case(KW)) < 1e-4  # status() rounds to 4 places


@with_tmp_ledger
def test_not_billed_is_released():
    llm._client = fake_client(FakeStatus(400))
    try:
        llm.call("t", "draft", **KW)
    except FakeStatus:
        pass
    s = llm.status()
    assert s["unreconciled"] == 0 and s["held"]["claude"] == 0 and s["spent"]["claude"] == 0


@with_tmp_ledger
def test_ledger_with_other_caps_blocks_everything():
    llm.LEDGER.write_text(json.dumps({"caps": {"claude": 60.0, "judge": 6.0}, "spent": {"claude": 0, "judge": 0},
                                      "calls": 0, "pending": {}, "unreconciled": {}, "reconciled": []}))
    try:
        llm.status()
        raise AssertionError("a ledger with other caps was accepted")
    except llm.LedgerMismatch:
        pass


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t(); print("ok", t.__name__)
    print(f"{len(tests)} checks passed")
