"""Design §9: the A/B runner never reads an answer key, and B's texts are exactly the appendix's.
Static check, no network. Run: .venv/bin/python -I harness/test_run_api_isolation.py"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / "harness/run_api.py").read_text()
code = re.sub(r'"""[\s\S]*?"""', "", src, count=1)            # the docstring may mention keys/
assert "keys" not in code and "judge" not in code and "signals" not in code and "controls" not in code, "runner touches keys"

design = (ROOT / "criteria.md").read_text()   # public copy: the design ran in Portuguese (DESENHO.md); criteria.md is its translation, with the appendix copied verbatim


def appendix(title):
    block = design.split(title, 1)[1].split("\n\n", 2)[1]
    return " ".join(line.lstrip("> ").strip() for line in block.splitlines())


assert run_api.RULE == appendix("**System prompt (B and CR):**"), "RULE differs from the appendix"
assert run_api.SELF_CHECK == appendix("**Self-check (B only, 2nd call, receives only the request and the draft):**"), "SELF_CHECK differs"
assert run_api.REVISION == appendix("**Revision (B only, 3rd call, only if the list is not empty):**"), "REVISION differs"
assert run_api.EFFORT == "medium" and run_api.MAX_TOKENS == 8000
print("runner isolated from keys; B's three texts identical to the design appendix; effort medium, max_tokens 8000")
