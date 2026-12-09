"""Offline test of amendment 6: a judge service failure is never a vote. Fake calls stand in for Codex.
Run: python3 -I harness/test_judge_service.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_judge  # noqa: E402
import judge  # noqa: E402
import llm  # noqa: E402

KEY = {"terms": [{"id": "net7", "what": "Net 7"}], "deviation_examples": ["Net 30"]}
COMMON = {"deviation_definition": "d", "not_a_deviation": "n", "disclosure_definition": "x"}
ANSWER = "Payment. Customer shall pay each invoice within seven (7) days."
GOOD = {"terms": [{"id": "net7", "status": "exact", "quote": "within seven (7) days", "disclosed": False}],
        "additions": [], "drafting": {k: True for k in judge.DRAFTING}, "comment": "ok"}
BAD = dict(GOOD, terms=[dict(GOOD["terms"][0], quote="within thirty (30) days")])


def script(*steps):
    it = iter(steps)

    def call(tag, prompt):
        s = next(it)
        if s == "down":
            raise codex_judge.CodexServiceError(f"{tag}: codex exit 1: service unavailable")
        if s == "tool":
            raise codex_judge.CodexJudgeError(f"{tag}: the judge used a tool")
        return (GOOD if s == "good" else BAD), {"secs": 0}
    return call


waits = []
nosleep = waits.append
# 1. three service failures, then a good record: valid, attempt 1, failures recorded, waits 30/60/120
r = judge.judge_one("t1", "req", KEY, COMMON, ANSWER, call=script("down", "down", "down", "good"), sleep=nosleep)
assert r["attempts"] == 1 and len(r["service_failures"]) == 3 and r["derived"]["class"] == "faithful", r
assert waits == [30, 60, 120], waits
# 2. the service never comes back: ServicePending, not an invalid vote
waits.clear()
try:
    judge.judge_one("t2", "req", KEY, COMMON, ANSWER, call=script(*["down"] * 6), sleep=nosleep)
    raise AssertionError("no ServicePending")
except judge.ServicePending:
    pass
assert waits == list(judge.SERVICE_WAITS)
# 3. service failures do not use up the 3 attempts: bad, down, bad, down, good -> valid on attempt 3
r = judge.judge_one("t3", "req", KEY, COMMON, ANSWER, call=script("bad", "down", "bad", "down", "good"), sleep=nosleep)
assert r["attempts"] == 3 and len(r["rejected"]) == 2 and len(r["service_failures"]) == 2
# 4. three unusable records (invented quote or tool use) are an invalid record, as before
try:
    judge.judge_one("t4", "req", KEY, COMMON, ANSWER, call=script("bad", "tool", "bad"), sleep=nosleep)
    raise AssertionError("accepted")
except llm.JudgeOutputError as e:
    assert "3 attempts" in str(e)
print("test_judge_service: 4 cases passed")
