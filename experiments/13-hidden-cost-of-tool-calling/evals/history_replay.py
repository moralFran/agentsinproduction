#!/usr/bin/env python3
"""A fixed tool conversation, replayed with the model's reasoning kept in the history or left out.
  ../.venv/bin/python -I history_replay.py MODEL record FILE             make the conversations (run once)
  ../.venv/bin/python -I history_replay.py MODEL replay FILE keep|omit OUT
  ../.venv/bin/python -I history_replay.py MODEL loadcheck LOGSLICE SLOTS CONTEXT [LOADED]   exit 1 unless the load was as planned
record: HIST_CONVS made-up questions (default 4) go through a tool loop of up to 8 steps. The tools are scripted:
the n-th search of a conversation returns the n-th made-up block of records, whatever the query, so the text is
the same on every run and holds nothing from the library. Every message is saved with the reasoning the model
returned. A conversation without a turn that has both reasoning and a tool call stops the run: with nothing
to keep or leave out, the two replays would be the same.
replay: every model call of every saved conversation is sent again in order, with the saved messages before it
as the history. keep sends the saved reasoning back with each tool call, omit leaves it out; nothing else
differs. One row per call: what Ollama reports (prompt and answer tokens and seconds), what the runner logged
about its prompt cache for that call, the reply, and two separate checks. same_reply: the model gave the saved
reply again (text, reasoning, tool names and arguments; the ids of tool calls are random and are not compared).
reuse (MLX only): matched, cached and left from the runner's last cache line for the call, and previous_prompt, the
prompt tokens of the call before it (None at a conversation's first call). Only cached was reused; matched is what
the runner recognised, and it can be large while cached is 0.
loadcheck: reads a slice of Ollama's log and passes only when it holds exactly one MLX load with SLOTS
parallel requests and no model pushed out of memory for another, and when the context is CONTEXT. The log
gives a projected context only when Ollama chose the slot count itself; with a set slot count it gives none,
so LOADED is the window that `ollama ps` lists for the model. Every source that says must say CONTEXT, and a
load of which neither says is refused.
All calls use temperature 0 and seed 1. HIST_THINK (default false) is the thinking level asked for.
With no arguments it checks its own functions, without a model."""
import hashlib, json, os, random, re, sys, time
from pathlib import Path

EVALS = Path(__file__).resolve().parent
LOG = Path.home() / ".ollama/logs/server.log"
THINK = {"false": False}.get(os.environ.get("HIST_THINK", "false"), os.environ.get("HIST_THINK"))
CONVS = int(os.environ.get("HIST_CONVS", "4"))
STEPS, RECORDS, CHAIN = 8, 16, 5
SYSTEM = ("You answer questions about a set of service records. Use the search and read tools to find the records "
          "before you answer. Cite the record paths you used. Be concise.")
TOOLS = [
    {"type": "function", "function": {"name": "search", "description": "Search the service records.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "read", "description": "Read lines of a record path returned by search.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "start": {"type": "integer"}, "end": {"type": "integer"}},
            "required": ["path"]}}},
]
SERVICES = ["ledger", "billing", "catalog", "search-api", "notifier", "gateway", "scheduler", "exporter", "indexer", "resizer", "mailer", "auth-proxy"]
WORDS = ("retry budget timeout window queue worker batch shard replica quota backoff jitter probe drain cutover rollout canary "
         "checksum offset cursor lease snapshot compaction throttle fanout deadline heartbeat migration fallback").split()


def chain(conv):
    """The services a conversation's answer runs through, and the build that answers its question."""
    rng = random.Random(f"chain-{conv}")
    return rng.sample(SERVICES, CHAIN), f"{rng.randint(2, 6)}.{rng.randint(0, 20)}.{rng.randint(0, 9)}+build.{rng.randint(100, 999)}"


def question(conv):
    first = chain(conv)[0][0]
    return (f"In which build did the retry change for {first} first ship? The change was moved between services: "
            "follow the dependency records until you reach a release record, then cite it.")


def filler(rng, chars):
    out = ""
    while len(out) < chars:
        out += f"{rng.choice(WORDS)}_{rng.choice(WORDS)} = {rng.randint(1, 9000)}; the {rng.choice(WORDS)} {rng.choice(WORDS)} follows the {rng.choice(WORDS)}.\n"
    return out[:chars]


def block(conv, n):
    """What the n-th search of a conversation returns: 16 made-up records of about 700 characters, one of them the clue."""
    rng = random.Random(f"block-{conv}-{n}")
    names, build = chain(conv)
    clue = rng.randrange(RECORDS)
    out = []
    for i in range(RECORDS):
        start = rng.randint(1, 400)
        head = f"== records/{rng.choice(SERVICES)}-{rng.randint(10, 99)}.md:{start}-{start + 40}"
        text = filler(rng, 650)
        if i == clue and n < CHAIN - 1:
            text = f"Dependency record: the retry change for {names[n]} was moved into {names[n + 1]}. The build is in the release record of {names[n + 1]}.\n" + text[:520]
        if i == clue and n == CHAIN - 1:
            text = f"Release record of {names[n]}: the retry change first shipped in {build}.\n" + text[:560]
        out.append(f"{head}\n{text}")
    return "\n\n".join(out)


def tool_result(conv, name, searches):
    if name == "search":
        return block(conv, searches)
    return filler(random.Random(f"read-{conv}-{searches}"), 1500) if name == "read" else "unknown tool"


def history(messages, variant):
    """The saved messages as the loop would send them: omit leaves the reasoning out of assistant messages."""
    return [{k: v for k, v in m.items() if variant == "keep" or k != "thinking"} for m in messages]


def runner_lines(text):
    """What a runner logged about its prompt cache for one request: MLX's cache lines and failed restores,
    llama.cpp's prompt size, tokens read, seconds and whether it restored an earlier prompt."""
    cache = [dict(zip(("kind", "total", "matched", "cached", "left"), (kind, *map(int, rest))))
             for kind, *rest in re.findall(r'msg="cache (hit|miss)" total=(\d+) matched=(\d+) cached=(\d+) left=(\d+)', text)]
    whole = [int(n) for ctx, n in re.findall(r"new prompt, n_ctx_slot = (\d+), n_keep = \d+, task\.n_tokens = (\d+)", text) if int(ctx) >= 32768]
    read = re.findall(r"prompt eval time =\s*([\d.]+) ms /\s*(\d+) tokens", text)
    return {"cache": cache, "restore_failed_at": [int(n) for n in re.findall(r"failed to restore cache[^\n]*offset=(\d+)", text)],
            "llamacpp": {"prompt_tokens": whole[-1], "read_tokens": int(read[-1][1]), "read_s": round(float(read[-1][0]) / 1000, 1),
                         "restored": "prompt cache restore took" in text} if whole and read else None}


def reasoning_turns(messages):
    """Assistant messages that carry both reasoning and a tool call: the only place keep and omit differ."""
    return sum(1 for m in messages if m["role"] == "assistant" and m.get("thinking") and m.get("tool_calls"))


def load_seen(text):
    """The MLX loads in a slice of Ollama's log: how many, with which slot counts and projected contexts."""
    return {"loads": len(re.findall(r'msg="MLX request scheduler"', text)), "evictions": len(re.findall(r"exceed available memory, evicting", text)),
            "parallel": sorted({int(n) for n in re.findall(r'msg="MLX request scheduler" parallel=(\d+)', text)}),
            "projected_context": sorted({int(n) for n in re.findall(r"projected_context_length=(\d+)", text)})}


def planned_load(seen, slots, context):
    """One MLX load with those slots, nothing evicted, and that context in every source that gives one (at least one)."""
    said = set(seen["projected_context"]) | ({seen["loaded_context"]} if "loaded_context" in seen else set())
    return seen["loads"] == 1 and seen["evictions"] == 0 and seen["parallel"] == [slots] and said == {context}


def chat(model, messages):
    """One model call. Returns the reply message, Ollama's counters and the runner's log lines for it."""
    import agent  # lazy: the self-check needs neither the library nor a server
    body = {"model": model, "messages": messages, "stream": False, "tools": TOOLS, "think": THINK,
            "options": {"num_ctx": agent.NUM_CTX, "num_predict": 4096, "temperature": 0, "seed": 1}}
    pos, start = LOG.stat().st_size, time.time()
    r = agent._post("/api/chat", body)
    wall = round(time.time() - start, 1)
    time.sleep(0.5)  # let the runner's lines reach the log
    with open(LOG, errors="replace") as f:
        f.seek(pos)
        logged = runner_lines(f.read())
    secs = lambda key: round((r.get(key) or 0) / 1e9, 2)
    seen = {"prompt_tokens": r.get("prompt_eval_count"), "prompt_s": secs("prompt_eval_duration"), "out_tokens": r.get("eval_count"),
            "out_s": secs("eval_duration"), "load_s": secs("load_duration"), "first_token_s": round(secs("total_duration") - secs("eval_duration"), 2),
            "wall_s": wall, **logged}
    return r["message"], seen


def reply(msg):
    """The parts of a reply that go into the history."""
    out = {"role": "assistant", "content": msg.get("content") or ""}
    if msg.get("tool_calls"):
        out["tool_calls"] = msg["tool_calls"]
    if msg.get("thinking"):
        out["thinking"] = msg["thinking"]
    return out


def without_ids(msg):
    """A reply without the ids of its tool calls, which are random on every run."""
    return {**msg, "tool_calls": [c["function"] for c in msg["tool_calls"]]} if msg.get("tool_calls") else msg


def reuse(cache, before):
    """The runner's last cache line for a call next to the previous call's prompt size; None without a cache line."""
    return {**{k: cache[-1][k] for k in ("matched", "cached", "left")}, "previous_prompt": before} if cache else None


def record(model, path):
    assert not path.exists(), f"{path} exists: the conversations are made once, give a new file to make others"
    for conv in range(CONVS):
        msgs, searches = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question(conv)}], 0
        for step in range(STEPS):
            msg, seen = chat(model, msgs)
            msgs.append(reply(msg))
            calls = msg.get("tool_calls") or []
            print(json.dumps({"conv": conv, "step": step + 1, "tool_calls": len(calls), "thinking_chars": len(msg.get("thinking") or ""),
                              "prompt_tokens": seen["prompt_tokens"], "wall_s": seen["wall_s"]}), flush=True)
            if not calls:
                break
            for c in calls:
                name = c["function"]["name"]
                msgs.append({"role": "tool", "tool_name": name, "content": tool_result(conv, name, searches)})
                searches += name == "search"
        if not reasoning_turns(msgs):
            sys.exit(f"conversation {conv} has no turn with both reasoning and a tool call: keep and omit would be the same replay")
        with open(path, "a") as f:
            f.write(json.dumps({"model": model, "think": THINK, "conv": conv, "messages": msgs}) + "\n")


def replay(model, path, variant, out):
    assert variant in ("keep", "omit"), variant
    made_from = {"variant": variant, "conversations_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    rows = [json.loads(line) for line in open(out)] if out.exists() else []
    if any(r.get(key) != value for r in rows for key, value in made_from.items()):
        sys.exit(f"{out} has rows of another variant or of other conversations: give a new file")
    done = {(r["conv"], r["step"]): r["prompt_tokens"] for r in rows}
    for saved in map(json.loads, open(path)):
        assert saved["model"] == model and saved["think"] == THINK, "the conversations were made with another model or thinking level"
        msgs = saved["messages"]
        for step, at in enumerate((i for i, m in enumerate(msgs) if m["role"] == "assistant"), 1):
            if (saved["conv"], step) in done:
                continue
            msg, seen = chat(model, history(msgs[:at], variant))
            got = reply(msg)
            row = {"model": model, **made_from, "conv": saved["conv"], "step": step, "same_reply": without_ids(got) == without_ids(msgs[at]),
                   "saved_thinking_chars": len(msgs[at].get("thinking") or ""),
                   "reuse": reuse(seen["cache"], done.get((saved["conv"], step - 1))), "reply": got, **seen}
            done[(saved["conv"], step)] = seen["prompt_tokens"]
            with open(out, "a") as f:
                f.write(json.dumps(row) + "\n")
            last = seen["cache"][-1] if seen["cache"] else seen["llamacpp"]
            print(variant, saved["conv"], step, "same" if row["same_reply"] else "other", seen["prompt_tokens"], seen["prompt_s"], json.dumps(last), flush=True)


def selfcheck():
    assert block(0, 0) == block(0, 0) and block(0, 0) != block(0, 1) != block(1, 1), "blocks must be fixed per conversation and search"
    names, build = chain(0)
    assert f"for {names[0]} was moved into {names[1]}" in block(0, 0) and f"first shipped in {build}" in block(0, CHAIN - 1)
    assert "Dependency record" not in block(0, CHAIN) and "Release record" not in block(0, CHAIN), "no clue after the chain ends"
    assert 10000 < len(block(0, 0)) < 13000 and block(0, 0).count("== records/") == RECORDS, len(block(0, 0))
    assert names[0] in question(0) and tool_result(0, "search", 2) == block(0, 2) and len(tool_result(0, "read", 1)) == 1500

    msgs = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "", "tool_calls": [1], "thinking": "t"}, {"role": "tool", "content": "r"}]
    assert history(msgs, "keep") == msgs and "thinking" not in history(msgs, "omit")[1] and history(msgs, "omit")[1]["tool_calls"] == [1]
    assert reply({"content": None, "thinking": "", "tool_calls": []}) == {"role": "assistant", "content": ""}

    mlx = ('level=WARN msg="failed to restore cache, freeing all caches" offset=4356\n'
           'msg="cache miss" total=4954 matched=4361 cached=0 left=4954\nmsg="cache hit" total=4954 matched=4361 cached=4356 left=598\n')
    seen = runner_lines(mlx)
    assert seen["restore_failed_at"] == [4356] and seen["llamacpp"] is None and [c["kind"] for c in seen["cache"]] == ["miss", "hit"]
    assert seen["cache"][-1] == {"kind": "hit", "total": 4954, "matched": 4361, "cached": 4356, "left": 598}
    cpp = ("new prompt, n_ctx_slot = 2048, n_keep = 0, task.n_tokens = 12\nprompt cache restore took 33.28 ms\n"
           "new prompt, n_ctx_slot = 65536, n_keep = 4, task.n_tokens = 7307\nprompt eval time =      58.06 ms /     4 tokens\n")
    assert runner_lines(cpp)["llamacpp"] == {"prompt_tokens": 7307, "read_tokens": 4, "read_s": 0.1, "restored": True}
    assert runner_lines("")["llamacpp"] is None and runner_lines("")["cache"] == []

    said = lambda i, query: {"role": "assistant", "content": "", "tool_calls": [{"id": i, "function": {"name": "search", "arguments": {"query": query}}}]}
    assert without_ids(said("a", "x")) == without_ids(said("b", "x")) != without_ids(said("a", "y")), "only the id may differ"
    assert without_ids({"role": "assistant", "content": "a"}) != without_ids({"role": "assistant", "content": "b"})
    assert reuse(seen["cache"], 4300) == {"matched": 4361, "cached": 4356, "left": 598, "previous_prompt": 4300} and reuse([], 5) is None
    assert reuse(seen["cache"][:1], None) == {"matched": 4361, "cached": 0, "left": 4954, "previous_prompt": None}, "matched is not reused"

    assert reasoning_turns(msgs) == 1 and reasoning_turns(history(msgs, "omit")) == 0
    assert reasoning_turns([{"role": "assistant", "content": "a", "thinking": "t"}, {"role": "assistant", "content": "", "tool_calls": [1]}]) == 0
    planned = ('msg="MLX automatic parallelism" parallel=2 context_length=1048576 projected_context_length=65536 headroom=1\n'
               'msg="MLX request scheduler" parallel=2 drafting=shared-verification\n')
    assert load_seen(planned) == {"loads": 1, "evictions": 0, "parallel": [2], "projected_context": [65536]}
    other = planned.replace("parallel=2", "parallel=4").replace("=65536", "=16384")
    assert load_seen(other) == {"loads": 1, "evictions": 0, "parallel": [4], "projected_context": [16384]}
    assert load_seen(planned + other)["loads"] == 2 and load_seen("")["loads"] == 0
    as_planned = lambda text, loaded=None: planned_load({**load_seen(text), **({} if loaded is None else {"loaded_context": loaded})}, 2, 65536)
    assert as_planned(planned) and not as_planned(other) and not as_planned(planned + planned) and not as_planned("")
    assert not as_planned(planned + 'msg="llama-server model predicted to exceed available memory, evicting"\n'), "another model pushed one out"
    fixed = 'msg="MLX request scheduler" parallel=2 drafting=shared-verification attention=per-request\n'  # a set slot count: no context in the log
    assert not as_planned(fixed), "a load of which nothing gives the context is refused"
    assert as_planned(fixed, 65536) and not as_planned(fixed, 16384) and not as_planned(fixed.replace("=2", "=4"), 65536)
    assert as_planned(planned, 65536) and not as_planned(planned, 16384), "the log and ollama ps must agree"
    print("all checks passed")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        selfcheck()
        sys.exit()
    sys.path.insert(0, str(EVALS)); sys.path.insert(0, str(EVALS.parent / "library"))
    model, mode, path = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    if mode == "loadcheck":
        seen = load_seen(path.read_text(errors="replace"))
        if len(sys.argv) > 6 and sys.argv[6].isdigit():
            seen["loaded_context"] = int(sys.argv[6])
        print(json.dumps(seen))
        sys.exit(0 if planned_load(seen, int(sys.argv[4]), int(sys.argv[5])) else
                 f"the load is not the planned one: wanted one MLX load, no eviction, {sys.argv[4]} slots and a context of {sys.argv[5]}")
    import evallock
    evallock.hold()
    if mode == "record":
        record(model, path)
    else:
        replay(model, path, sys.argv[4], Path(sys.argv[5]))
