#!/usr/bin/env python3
"""Self-check of the per-model loop settings in library/agent.py. No model and no library search: Ollama is a stand-in."""
import os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "library"))
for name in ("LIB_KEEP_THINKING", "LIB_FORCE_KEEP_TOOLS"):
    os.environ.pop(name, None)
import agent  # noqa: E402

QWEN4, GLIMMER, HUIHUI = "huihui_ai/Qwen4-abliterated:35b-a3b-UD-Q5_K_M", "muse-glimmer-1.5", "huihui_ai/Qwen3.8-abliterated"
checks = 0


def check(what, got, want):
    global checks
    checks += 1
    assert got == want, f"{what}: got {got!r}, want {want!r}"


def loop(model):
    """One tool call with reasoning, then the forced answer. Returns (forced answer had the tool list, reasoning kept)."""
    bodies = []

    def post(path, body, timeout=0):
        bodies.append({**body, "messages": list(body["messages"])})
        if len(bodies) == 1:
            return {"message": {"content": "", "thinking": "look it up",
                                "tool_calls": [{"function": {"name": "search", "arguments": {"query": "x"}}}]}}
        return {"message": {"content": "done"}}

    agent._post, agent.search = post, lambda **args: "a result"
    text, used = agent.run(model, "question", think=False, steps=1)
    check(f"{model} answer", (text, len(used), len(bodies)), ("done", 1, 2))
    check(f"{model} first call has the tool list", "tools" in bodies[0], True)
    return "tools" in bodies[1], any("thinking" in m for m in bodies[1]["messages"])


# defaults: (tool list kept in the forced answer, reasoning kept)
for model, want in ((QWEN4, (True, False)), (GLIMMER, (False, True)), (HUIHUI, (True, False)), (HUIHUI + ":latest", (True, False))):
    check(f"{model} default", loop(model), want)
    cfg = agent.settings(model)
    check(f"{model} settings", (cfg["force_keep_tools"], cfg["keep_thinking"]), want)
check("settings keys", sorted(agent.settings(QWEN4)), ["force_answer", "force_keep_tools", "keep_thinking", "limit", "num_ctx"])
for model in ("another-model", "another-model:latest"):
    cfg = agent.settings(model)
    check(f"{model} settings", (cfg["force_keep_tools"], cfg["keep_thinking"]), (False, False))

# an explicit value wins for every model
for keep_tools, keep_thinking in ((False, False), (True, True), (False, True), (True, False)):
    agent.FORCE_KEEP_TOOLS, agent.KEEP_THINKING = keep_tools, keep_thinking
    for model in (QWEN4, GLIMMER, HUIHUI):
        check(f"{model} override {keep_tools} {keep_thinking}", loop(model), (keep_tools, keep_thinking))
agent.FORCE_KEEP_TOOLS = agent.KEEP_THINKING = None

# the environment variables: unset, 0, 1
check("unset", agent._flag("LIB_FORCE_KEEP_TOOLS"), None)
for value, want in (("1", True), ("0", False), ("", False)):
    os.environ["LIB_FORCE_KEEP_TOOLS"] = value
    check(f"LIB_FORCE_KEEP_TOOLS={value!r}", agent._flag("LIB_FORCE_KEEP_TOOLS"), want)
del os.environ["LIB_FORCE_KEEP_TOOLS"]

print(f"all {checks} checks passed")
