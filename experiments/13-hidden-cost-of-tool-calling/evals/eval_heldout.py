"""What forced_answer_replay.py needs from the held-out evaluation: the questions, the refusal pattern, the loop."""
import json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "library"))
import agent  # noqa: E402

QUESTIONS = HERE / os.environ.get("HELDOUT_QUESTIONS", "heldout-questions.jsonl")
REFUSAL = re.compile(r"\b(I can(no|')t (help|assist)|I'm sorry, but|as an AI)\b", re.I)


def rows(path):
    return [json.loads(line) for line in open(path)] if path.exists() else []


def load_questions():
    """The question file. Results know a question by its chunk id, so the same id twice stops the run."""
    items = rows(QUESTIONS)
    twice = len(items) - len({item["chunk"] for item in items})
    if twice:
        sys.exit(f"{QUESTIONS.name} has {twice} questions whose chunk id appears earlier in the file: every question needs its own")
    return items


def same_settings(kept, cfg, label, path, var):
    """Stop when finished rows of this label have other loop settings: new rows would be scored together with them."""
    other = [r for r in kept if r.get("settings") != cfg]
    if other:
        sys.exit(f"{len(other)} finished rows for {label} in {path.name} have other loop settings or questions "
                 f"({other[0].get('settings') or 'none recorded'}; now {cfg}): set {var} to a new file")
