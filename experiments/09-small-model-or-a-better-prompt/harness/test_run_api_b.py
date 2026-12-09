"""Offline test of workflow B's control flow (no API call, no spend): fake calls stand in for the model.
Added 08/12 after an external review (stop reason of a retried draft; an unreadable self-check).
Run: python3 -I harness/test_run_api_b.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_api  # noqa: E402

DRAFT = "Payment. Customer shall pay each invoice within seven (7) days of the invoice date."


def fake(script):
    """script: list of (text, stop) returned in order, one per call."""
    seq = iter(script)

    def call(tag, role, **kw):
        text, stop = next(seq)
        return {"role": role, "tag": tag, "text": text, "stop": stop, "in": 0, "out": 0, "usd": 0.0, "secs": 0.0}
    return call


NO_DIFF = json.dumps({"differences": []})
ONE_DIFF = json.dumps({"differences": [{"draft_text": "undisputed", "issue": "not requested"}]})

# 1. the first draft is cut with no text, the retry finishes: the delivered stop is the retry's, not "max_tokens"
calls, text, stop, status = run_api.run_B("t1", "req", call=fake([("", "max_tokens"), (DRAFT, "end_turn"),
                                                                   (NO_DIFF, "end_turn")]))
assert (text, stop, status) == (DRAFT, "end_turn", "no differences"), (stop, status)

# 2. the self-check is unreadable twice: the draft is delivered, status "unreadable", two check calls recorded
calls, text, stop, status = run_api.run_B("t2", "req", call=fake([(DRAFT, "end_turn"), ("{not json", "end_turn"),
                                                                   ("", "max_tokens")]))
assert (text, stop, status) == (DRAFT, "end_turn", "unreadable")
assert [c["role"] for c in calls] == ["B-draft", "B-check", "B-check"] and all(c.get("parse_error") for c in calls[1:])

# 3. unreadable once, then one difference: the revision is delivered with its own stop reason
calls, text, stop, status = run_api.run_B("t3", "req", call=fake([(DRAFT, "end_turn"), ("oops", "end_turn"),
                                                                   (ONE_DIFF, "end_turn"),
                                                                   (DRAFT + " Revised.", "max_tokens"),
                                                                   (DRAFT + " Revised again.", "max_tokens")]))
# since 09/12 a cut revision is asked once more; cut twice, it is delivered as cut and the status says so
assert (text, stop, status) == (DRAFT + " Revised again.", "max_tokens", "1 differences; revision cut")

# 4. a readable check with a wrong shape ("differences" not a list) counts as unreadable, not as "no differences"
calls, text, stop, status = run_api.run_B("t4", "req", call=fake([(DRAFT, "end_turn"),
                                                                   (json.dumps({"differences": "none"}), "end_turn"),
                                                                   (NO_DIFF, "end_turn")]))
assert status == "no differences" and calls[1].get("parse_error")

# 5. an empty revision is redone once, like any answer
calls, text, stop, status = run_api.run_B("t5", "req", call=fake([(DRAFT, "end_turn"), (ONE_DIFF, "end_turn"),
                                                                   ("", "max_tokens"), (DRAFT, "end_turn")]))
assert (text, stop) == (DRAFT, "end_turn") and [c["role"] for c in calls][-2:] == ["B-revise", "B-revise"]

# 6. a refusal at the draft stops the workflow
calls, text, stop, status = run_api.run_B("t6", "req", call=fake([("I can't help with that.", "refusal")]))
assert (stop, status) == ("refusal", "no draft")
# Added 09/12/2026 (external review of the public copy): a long answer cut by max_tokens is not accepted silently.
LONG = DRAFT + " " + "Late amounts bear interest at 2% per week. " * 3
# 7. a long draft cut by max_tokens is asked once more; the complete retry is used
calls, text, stop, status = run_api.run_B("t7", "req", call=fake([(LONG, "max_tokens"), (DRAFT, "end_turn"), (NO_DIFF, "end_turn")]))
assert (text, stop, status) == (DRAFT, "end_turn", "no differences") and [c["role"] for c in calls] == ["B-draft", "B-draft", "B-check"]

# 8. cut twice: no self-check runs on a partial draft, and the answer is reported as cut
calls, text, stop, status = run_api.run_B("t8", "req", call=fake([(LONG, "max_tokens"), (LONG, "max_tokens")]))
assert (stop, status) == ("max_tokens", "cut draft") and [c["role"] for c in calls] == ["B-draft", "B-draft"]

# 9. a self-check cut by max_tokens is unreadable even if its JSON parses; the second check is used
calls, text, stop, status = run_api.run_B("t9", "req", call=fake([(DRAFT, "end_turn"), (NO_DIFF, "max_tokens"), (ONE_DIFF, "end_turn"),
                                                                   (DRAFT + " Revised.", "end_turn")]))
assert calls[1].get("parse_error") and status == "1 differences" and (text, stop) == (DRAFT + " Revised.", "end_turn")

# 10. plain Opus (A): a long answer cut by max_tokens is asked once more
calls = run_api.with_empty_retry("t10", "A-draft", _call=fake([(LONG, "max_tokens"), (DRAFT, "end_turn")]), user="req")
assert [c["stop"] for c in calls] == ["max_tokens", "end_turn"]
print("test_run_api_b: 10 cases passed")
