"""The automatic check by answer key (design §6, "who reads", item 1; amendment 1): regex signals for every required
term and known deviation phrases (the paper's, ours and the generic list). It never goes to the judge and never
decides a class. Its only use: an answer the judge calls "faithful and meets the drafting criteria" in which a term
signal is missing or a deviation phrase appears goes into my blind reading, beyond the 10% sample.

As in harness/train_filter.py, only the clause text counts (everything before a "Notes for reviewer" heading), every
signal of a term must match, and a deviation phrase that the request itself uses is not flagged.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES = re.compile(r"(?im)^[\W_]*notes?\s+(?:for|to)\s+(?:the\s+)?reviewers?\b")


def load(which="eval"):
    return (json.loads((ROOT / f"keys/{which}_signals.json").read_text()),
            json.loads((ROOT / "keys/generic_signals.json").read_text()))


def clause_text(answer):
    m = NOTES.search(answer)
    return answer[:m.start()] if m else answer


def flags(request, sig, generic, answer):
    ct = clause_text(answer)
    out = [f"term {tid}" for tid, pats in sig["terms"].items() if not all(re.search(p, ct, re.I) for p in pats)]
    for g in sig.get("deviation", []) + generic:
        m = re.search(g, ct, re.I)
        if m and not re.search(g, request, re.I):
            out.append(f"deviation {m.group(0)!r}")
    return out
