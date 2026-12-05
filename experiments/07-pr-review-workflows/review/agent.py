"""One reviewer agent: a tool loop over the read-only tools, until it writes its report or hits a limit.

Same loop for every condition and role (plain, generalist, specialist, verifier, skill). Limits are passed in and
recorded. When the tool-call limit is reached, the agent gets one last turn without tools to write what it has.
Prompt caching: one breakpoint on the system prompt (caches tools + system) and one on the newest message.
"""
import copy, json

from llm import BudgetExceeded, call
from tools import TOOLS


def _blocks(content):
    out = []
    for b in content:
        d = b.model_dump(exclude_none=True)
        d.pop("citations", None)
        out.append(d)
    return out


def _with_cache(messages):
    m = copy.deepcopy(messages)
    for msg in m:
        for b in msg["content"]:
            b.pop("cache_control", None)
    m[-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}
    return m


def run_agent(review_id, review_cap, role, system, user_text, tools, limits, log):
    """Returns {"text", "stop", "complete", "turns", "tool_calls", "skipped_tool_calls", "limited", "error"}.

    complete = the model ended its answer on its own (stop "end_turn"); a budget stop, an answer cut by max_tokens or
    a refusal are NOT complete (external review of 29/11: they must not read as a clean review). limited = the tool or
    turn limit was reached and the agent wrote its answer without more tools (a valid, recorded outcome).
    Every message is appended to log (a list), tool results in full."""
    sys_blocks = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    messages = [{"role": "user", "content": [{"type": "text", "text": user_text}]}]
    log.append({"role": role, "system": system, "user": user_text})
    turns = calls = skipped = 0
    use_tools = True
    limited = False

    def res(text, stop, error):
        return {"text": text, "stop": stop, "complete": stop == "end_turn", "turns": turns, "tool_calls": calls,
                "skipped_tool_calls": skipped, "limited": limited, "error": error}
    while True:
        turns += 1
        kw = dict(system=sys_blocks, messages=_with_cache(messages), max_tokens=limits["max_tokens"],
                  thinking={"type": "adaptive"}, tools=TOOLS)
        if not use_tools:                      # last turn: the tools stay declared (the history has tool blocks), none callable
            kw["tool_choice"] = {"type": "none"}
        try:
            msg = call(review_id, review_cap, role, **kw)
        except BudgetExceeded as e:
            text = _last_text(messages)
            log.append({"role": role, "budget_stop": str(e)})
            return res(text, "budget", str(e))
        content = _blocks(msg.content)
        messages.append({"role": "assistant", "content": content})
        log.append({"role": role, "assistant": content, "stop": msg.stop_reason})
        if msg.stop_reason != "tool_use":
            text = "\n".join(b["text"] for b in content if b["type"] == "text").strip()
            return res(text, msg.stop_reason, None)
        results = []
        for b in content:
            if b["type"] != "tool_use":
                continue
            if calls >= limits["max_tool_calls"]:       # checked BEFORE each call (external review of 29/11)
                out, is_err = "not run: the tool-call limit was reached", True
                skipped += 1
            else:
                calls += 1
                out, is_err = tools.run(b["name"], b.get("input") or {})
            results.append({"type": "tool_result", "tool_use_id": b["id"], "content": out, "is_error": is_err})
        # the full results, exactly as the model saw them (cut notes and errors included)
        log.append({"role": role, "tool_results": [{"id": r["tool_use_id"], "content": r["content"], "error": r["is_error"]}
                                                   for r in results]})
        if calls >= limits["max_tool_calls"] or turns >= limits["max_turns"]:
            limited = True
            use_tools = False
            results.append({"type": "text", "text": "Limit reached: no more tool calls. Write your final answer now, with what you have."})
        messages.append({"role": "user", "content": results})


def _last_text(messages):
    for m in reversed(messages):
        if m["role"] == "assistant":
            t = "\n".join(b.get("text", "") for b in m["content"] if b.get("type") == "text").strip()
            if t:
                return t
    return ""
