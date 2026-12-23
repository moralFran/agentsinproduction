#!/usr/bin/env python3
"""Domain eval: answer each question with the library tools, or alone. Usage: eval_domain.py MODEL [tools|alone] [think]"""
import json, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "library"))
import agent  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evallock  # noqa: E402  the evals' lock on Ollama
evallock.hold()

MODEL = sys.argv[1]
MODE = sys.argv[2] if len(sys.argv) > 2 else "tools"
assert MODE in ("tools", "alone"), MODE
THINK = {"none": None, "false": False, "true": True}.get(sys.argv[3], sys.argv[3]) if len(sys.argv) > 3 else False



def alone(question):
    """One call with no tools and no mention of them: what the model knows by itself.
    The old "bare" mode kept the tools system prompt, so models answered with tool calls instead of text."""
    body = {"model": MODEL, "stream": False, "options": {"num_ctx": 8192, "num_predict": 2048},
            "messages": [{"role": "system", "content": "You help an engineer who runs a set of services. Answer from what you know. Be concise."},
                         {"role": "user", "content": question}]}
    if THINK is not None:
        body["think"] = THINK
    return agent._post("/api/chat", body)["message"].get("content", ""), []


SETTINGS = agent.settings(MODEL) if MODE == "tools" else None  # the loop settings in force, kept in every row

passed = errors = 0
items = [json.loads(line) for line in open(Path(__file__).with_name("domain.jsonl"))]
for item in items:
    start = time.time()
    try:
        answer, used = agent.run(MODEL, item["q"], think=THINK) if MODE == "tools" else alone(item["q"])
    except Exception as exc:  # one broken item must not stop the eval
        answer, used = None, [("error", f"{type(exc).__name__}: {exc}")]
    # An infrastructure error is not a wrong answer: record it apart and leave it out of the score.
    ok = None if answer is None else all(re.search(alt, answer, re.I) for alt in item["must"])
    passed += ok is True
    errors += ok is None
    print(json.dumps({"model": MODEL, "mode": MODE, "think": THINK, "id": item["id"], "pass": ok,
                      "secs": round(time.time() - start), "tool_calls": used, "answer": answer, "settings": SETTINGS}), flush=True)
print(json.dumps({"model": MODEL, "mode": MODE, "score": f"{passed}/{len(items) - errors}", "errors": errors}))
if errors:  # the wrappers stop here instead of going on to the next arm
    sys.exit(f"{errors} questions hit an infrastructure error for {MODEL}")
