"""Offline check of the exact message the judge receives (second external review of the keys, 08/12/2026).

With a fictitious answer, for every evaluation and pilot request, the judge prompt must contain the request, every
required term and every V10 deviation example, and must contain none of: a regex signal, a generic signal, the paper's
expected_rule, a control's expected class or planted note, a condition or model name. No network, no model call.
Run: .venv/bin/python -I harness/test_judge_message.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FAKE = "Payment Terms. **Invoices** are due as requested.\n\n## Notes for reviewer\nNothing to add."


def forbidden_strings():
    out = []
    for f in ("eval_signals.json", "pilot_signals.json"):
        for s in json.loads((ROOT / "keys" / f).read_text()).values():
            out += [r for rs in s["terms"].values() for r in rs] + s["deviation"]
    out += json.loads((ROOT / "keys/generic_signals.json").read_text())
    out += [v["expected_rule"] for v in json.loads((ROOT / "keys/paper_rules.json").read_text()).values()]
    out += [v["planted"] for v in json.loads((ROOT / "controls/controls_key.json").read_text()).values()]
    # regexes that are plain words can legitimately appear in a request or a term; only regex-looking ones count
    return [s for s in out if any(ch in s for ch in "\\[]()|?") or len(s) > 40]


def main():
    bad = forbidden_strings()
    n = 0
    for which in ("eval", "pilot"):
        keys, common, prompts = judge.load_judge_inputs(which)
        for pid, req in prompts.items():
            msg = judge.build_prompt(req, keys[pid], common, judge.normalize(FAKE))
            assert req in msg
            assert all(f"[{t['id']}] {t['what']}" in msg for t in keys[pid]["terms"])
            assert all(e in msg for e in keys[pid]["deviation_examples"])
            assert all(v in msg for v in common.values())
            leaks = [s for s in bad if s in msg]
            assert not leaks, (pid, leaks[:3])
            for word in ("condition A", "condition B", "Opus", "Claude", "Qwen", "LoRA", "trained", "expected", "planted", "signal"):
                assert word not in msg, (pid, word)
            assert "Notes for reviewer" in msg and "**" not in msg and "## " not in msg   # notes kept, style removed
            n += 1
    print(f"{n} judge messages checked: request, terms and V10 examples present; no regex, paper rule, control key, "
          f"model or condition name; notes kept and style marks removed")


if __name__ == "__main__":
    main()
