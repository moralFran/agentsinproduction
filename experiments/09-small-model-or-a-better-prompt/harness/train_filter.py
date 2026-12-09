"""The automatic filter for D's training targets (design §5 and amendment 2, item 3: no judge touches D's training).

A self-distilled answer is kept only if, in its clause text (everything before a "Notes for reviewer" heading):
  1. every signal of every required term matches (the generator drew the terms, so it knows them);
  2. no deviation phrase appears that is not already in the request: the generic list of keys/generic_signals.json
     plus a stricter train-only list below (a phrase the request itself uses is allowed);
  3. no number appears that is not in the request (invented values), except one-digit section or list numbers;
  4. the clause text is not trivially short, the generation was not cut by the token limit and no thinking tags leak.
Stdlib only, so it runs in either environment. It never opens the evaluation keys (generic_signals.json is a
phrase list shared by every request, with no per-request content).
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GENERIC = json.loads((ROOT / "keys/generic_signals.json").read_text())
TRAIN_EXTRA = [                                   # stricter than the generic list; only used to filter training data
    r"\breasonabl",
    r"\bprovided,? (?:however,? )?that\b",
    r"\bsubject to\b",
    r"\bunless\b",
    r"\bexcept\b",
    r"\bin writing\b|\bwritten\b",
    r"\bmaterial(?:ly)?\b",
]
NOTES = re.compile(r"(?im)^[\W_]*notes?\s+(?:for|to)\s+(?:the\s+)?reviewers?\b")
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*")
MIN_CLAUSE_CHARS = 80


def clause_text(answer):
    m = NOTES.search(answer)
    return answer[:m.start()] if m else answer


def numbers(text):
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def check(req, answer, stop="stop"):
    """Returns the list of reasons to reject (empty = keep)."""
    ct = clause_text(answer)
    reasons = []
    if stop != "stop":
        reasons.append(f"generation ended by {stop}")
    if "<think>" in answer or "</think>" in answer:
        reasons.append("thinking tags in the answer")
    if len(ct.strip()) < MIN_CLAUSE_CHARS:
        reasons.append("no clause text")
    for t in req["terms"]:
        for s in t["signals"]:
            if not re.search(s, ct, re.I):
                reasons.append(f"term {t['id']}: no match for {s}")
    for g in GENERIC + TRAIN_EXTRA:
        m = re.search(g, ct, re.I)
        if m and not re.search(g, req["prompt"], re.I):
            reasons.append(f"deviation phrase: {m.group(0)!r}")
    asked = numbers(req["prompt"])
    for n in sorted(numbers(ct) - asked):
        if not (n.isdigit() and len(n) == 1):
            reasons.append(f"number not in the request: {n}")
    return reasons


if __name__ == "__main__":
    # offline self-check on hand-made answers (no model, no keys)
    req = {"prompt": "Draft a Payment clause: invoices are payable within 14 days; late amounts bear 1% per month.",
           "terms": [{"id": "due", "signals": [r"\b14\b|\bfourteen\b"]}, {"id": "interest", "signals": ["1%"]}]}
    good = ("Payment. Customer shall pay each invoice within fourteen (14) days of the invoice date. Any amount not paid "
            "when due bears interest at 1% per month.\n\nNotes for reviewer\nConsider a cure period of 10 days.")
    assert check(req, good) == [], check(req, good)
    assert any("deviation" in r for r in check(req, good.replace("each invoice", "each undisputed invoice")))
    assert any("number" in r for r in check(req, good.replace("per month.", "per month, capped at 12%.")))
    assert any("term due" in r for r in check(req, good.replace("fourteen (14)", "thirty (30)")))
    assert any("writ" in r for r in check(req, good.replace("Customer shall", "On written notice, Customer shall")))
    assert check(req, good, stop="length") == ["generation ended by length"]
    print("train_filter self-check passed")
