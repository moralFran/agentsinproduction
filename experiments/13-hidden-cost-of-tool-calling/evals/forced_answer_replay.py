#!/usr/bin/env python3
"""The forced answer of the library loop with the tool list kept or dropped, on the same history.
  ../.venv/bin/python -I forced_answer_replay.py MODEL
Every held-out question goes through the library loop once, up to its step limit, without the forced answer.
Where the loop used every step, the final call is then made twice from that same history: first with the tool
list (while the runner still holds the loop's prompt, as it would in a real run), then without it. Both final
calls use temperature 0 and the same seed, so the tool list is the only difference between them.
One row per question goes to heldout-forced-replay.jsonl (HELDOUT_REPLAY_RESULTS for another file); finished
questions are skipped on a rerun, which stops when the file's rows were made with other settings or another
question file. REPLAY_STEPS (default 8) and REPLAY_QUESTIONS (default all) are for a quick trial.
REPLAY_THINK (default false) is the thinking level of every call; low is what make agent-lib uses.
Passes use the held-out eval's rule: the expected span in the answer, the source file's path in a tool result,
no refusal.
Answers are stored whole with their SHA-256, and each final call with the reason it ended (done_reason).
The history of every question that reached the limit is saved next to the rows (FILE.histories.jsonl: library
text, local only), and the row keeps that history's SHA-256. The order check reads it and makes no loop call;
it uses a history only when the question's finished row reached the limit and was made from that history:
  ../.venv/bin/python -I forced_answer_replay.py MODEL order
For each saved history both final calls are made in both orders. Before every final call a warm-up request
puts the runner's cache where the loop left it (the prompt of the loop's last call), so the two calls start
from the same cache whichever comes first. It must run with the settings of the run that made the histories
(REPLAY_THINK, REPLAY_STEPS and the loop's variables): with others it stops before any call, and rows made
with other settings do not count as done. Each order starts on a newly loaded model: the llama.cpp runner
keeps earlier prompts (up to 8 GiB) and restores one that matches, so a prompt it has seen before is not read
again. The order check therefore unloads the model and holds ollama.lock exclusive. Before each unload it
looks at docker ps and stops when an agent container is running or Docker does not answer. Rows go to FILE.order.jsonl.
Both runners are read: llama.cpp's timing lines, or the MLX runner's last cache line with the read time Ollama reports.
A final call is measured only when the log holds one chat request since the call began and one prompt, of the size
that the reply reports; anything else is an error, not a row.
An answer counts as complete when it has text and the model ended it itself (done_reason stop). One that was cut at
the output limit never passes, whatever it contains.
Every row has api_calls: for each model call of the loop, whether the API's reply had a reasoning field, its length
(not its text), tool calls and the reason it ended, taken before the loop drops the reasoning.
REPLAY_MIN_CUTS (default 0): go on past REPLAY_QUESTIONS until that many questions made a third model call, up to
twice REPLAY_QUESTIONS.
The whole history of every question is saved too (FILE.traces.jsonl, local only), for a third mode:
  ../.venv/bin/python -I forced_answer_replay.py MODEL cut
It takes the first REPLAY_CUT (default 10) questions that made a third model call, cuts their history where a loop
with a step limit of 2 would have stopped, and makes both final calls, the list kept first, after a warm-up. Rows go
to FILE.cut.jsonl. For the first REPLAY_CONTROL (default 2) of them it also makes the order check of that cut
history (FILE.cut.order.jsonl). It ends with exit code 3 when there are fewer such questions than REPLAY_CUT.
The files hold library text and reasoning: they are readable by their owner only.
The last line printed is the number of chat requests made, for the script that checks Ollama's log."""
import atexit, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

os.umask(0o077)
HERE = Path(__file__).resolve().parent
MODEL, MODE = sys.argv[1], sys.argv[2:]
sys.path.insert(0, str(HERE))
import evallock  # noqa: E402
evallock.hold(exclusive=MODE in (["order"], ["cut"]))  # these unload the model
import eval_heldout as held  # noqa: E402  questions, the refusal pattern and the library's loop
from replay_summary import CUT_STEPS, cut_history, eligible, history_key, history_sha, sha  # noqa: E402
from history_replay import runner_lines  # noqa: E402
agent = held.agent

RESULTS = HERE / os.environ.get("HELDOUT_REPLAY_RESULTS", "heldout-forced-replay.jsonl")
HISTORIES, ORDER = RESULTS.with_suffix(".histories.jsonl"), RESULTS.with_suffix(".order.jsonl")
TRACES, CUT = RESULTS.with_suffix(".traces.jsonl"), RESULTS.with_suffix(".cut.jsonl")
CUTS, CONTROLS = int(os.environ.get("REPLAY_CUT", "10")), int(os.environ.get("REPLAY_CONTROL", "2"))
STEPS = int(os.environ.get("REPLAY_STEPS", "8"))
ONLY = int(os.environ.get("REPLAY_QUESTIONS", "0"))
THINK = os.environ.get("REPLAY_THINK", "false")
THINK = False if THINK == "false" else THINK
LOG = Path.home() / ".ollama/logs/server.log"
ASK = "Answer now from what you found. Do not call tools."  # the loop's own forced-answer message


API_CALLS = []  # one entry per chat reply since the list was last emptied
REQUESTS = [0]  # chat requests sent, answered or not
atexit.register(lambda: print("chat requests", REQUESTS[0], flush=True))
_post = agent._post


def noted_post(path, body, *more):
    """The loop's own request function; notes what the reply had before the loop drops the reasoning."""
    REQUESTS[0] += path == "/api/chat"
    r = _post(path, body, *more)
    if path == "/api/chat":
        msg = r["message"]
        API_CALLS.append({"thinking_present": "thinking" in msg, "thinking_chars": len(msg.get("thinking") or ""), "tool_calls": len(msg.get("tool_calls") or []),
                          "content_chars": len(msg.get("content") or ""), "prompt_tokens": r.get("prompt_eval_count"), "out_tokens": r.get("eval_count"),
                          "done_reason": r.get("done_reason")})
    return r


agent._post = noted_post


CHAT_LINE = re.compile(r'POST +"/api/chat"')


def last_read(pos, reply):
    """Of the one chat request Ollama logged after byte pos: the whole prompt in tokens, the tokens read, the
    seconds, and whether llama.cpp restored an earlier prompt from its cache for it. Raises when the log holds
    another request too, or when its prompt is not the size that the reply reports."""
    for _ in range(20):  # the request's own line is the last one written
        with open(LOG, errors="replace") as f:
            f.seek(pos)
            text = f.read()
        if CHAT_LINE.search(text):
            break
        time.sleep(0.25)
    seen, size = runner_lines(text), reply.get("prompt_eval_count")
    large = [(task, int(n)) for task, ctx, n in re.findall(r"task (\d+) \| new prompt, n_ctx_slot = (\d+), n_keep = \d+, task\.n_tokens = (\d+)", text) if int(ctx) >= 32768]
    chats, sizes = len(CHAT_LINE.findall(text)), [c["total"] for c in seen["cache"]] + [n for _, n in large]
    if chats != 1 or len(large) > 1 or (large and seen["cache"]) or set(sizes) != {size}:
        raise RuntimeError(f"the call cannot be matched to Ollama's log: {chats} chat requests, prompts of {sizes} tokens, the reply says {size}")
    if seen["cache"]:  # MLX: it logs no read time, Ollama's reply has it
        last = seen["cache"][-1]
        return {"prompt_tokens": last["total"], "read_tokens": last["left"], "read_s": round(reply["prompt_eval_duration"] / 1e9, 1),
                "restored": False, "cache_lines": len(seen["cache"])}
    if len(re.findall(rf"task {large[0][0]} \| prompt eval time =", text)) != 1 or len(re.findall("prompt eval time =", text)) != 1:
        raise RuntimeError("the call has no read time of its own in Ollama's log")
    return seen["llamacpp"]


def score(item, text, tool_text, done_reason):
    row = {"answer_ok": item["a"].lower() in text.lower(), "source_ok": item["path"] in tool_text,
           "refusal": bool(held.REFUSAL.search(text)), "no_answer": not text.strip(),
           "done_reason": done_reason, "complete": bool(text.strip()) and done_reason == "stop", "answer": text, "answer_sha256": sha(text)}
    row["pass"] = row["answer_ok"] and row["source_ok"] and not row["refusal"] and row["complete"]
    return row


def final(history, keep_tools):
    body = {"model": MODEL, "messages": history + [{"role": "user", "content": ASK}], "stream": False, "think": THINK,
            "options": {"num_ctx": agent.NUM_CTX, "num_predict": 4096, "temperature": 0, "seed": 1}}
    if keep_tools:
        body["tools"] = agent.TOOLS
    time.sleep(0.5)  # the lines of the call before this one are written by then
    pos, start = LOG.stat().st_size, time.time()
    r = agent._post("/api/chat", body)
    msg = r["message"]
    asked = [c["function"]["name"] for c in msg.get("tool_calls") or []]  # the loop would drop these calls unseen
    return msg.get("content") or "", {**last_read(pos, r), "secs": round(time.time() - start, 1), "out_tokens": r.get("eval_count"),
                                      "done_reason": r.get("done_reason"),
                                      "tool_calls_returned": len(asked), "tools_asked": asked}


def warm(history):
    """Send the loop's last request again, for one token: the runner's cache then holds that prompt."""
    cut = max(i for i, m in enumerate(history) if m["role"] == "assistant")
    body = {"model": MODEL, "messages": history[:cut], "tools": agent.TOOLS, "stream": False, "think": THINK,
            "options": {"num_ctx": agent.NUM_CTX, "num_predict": 1, "temperature": 0, "seed": 1}}
    time.sleep(0.5)
    pos = LOG.stat().st_size
    r = agent._post("/api/chat", body)
    seen = last_read(pos, r)
    return {"warm_prompt": seen["prompt_tokens"], "warm_read": seen["read_tokens"], "warm_s": seen["read_s"], "warm_restored": seen["restored"]}


def alone():
    """Stop when an agent container is running, or when Docker cannot say: the model could be the agent's."""
    try:
        names = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=30, check=True).stdout.split()
    except (OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"docker ps failed ({type(exc).__name__}): cannot tell whether an agent is running, so the model is not unloaded")
    agents = [n for n in names if "agent" in n and n not in ("llm-agent-proxy-1", "llm-agent-recorder-1")]
    if agents:
        sys.exit(f"an agent container is running ({' '.join(agents)}): the order check does not unload the model under it")


def fresh():
    """Unload the model and wait until it is gone: the next request loads a runner with an empty prompt cache."""
    if os.environ.get("OLLAMA_EXCLUSIVE") != "yes":
        sys.exit("this mode unloads the model from Ollama: set OLLAMA_EXCLUSIVE=yes when nothing else is using it")
    alone()
    url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    agent._post("/api/generate", {"model": MODEL, "keep_alive": 0})
    for _ in range(120):
        with urllib.request.urlopen(url + "/api/ps", timeout=10) as resp:
            if not any(m["name"] in (MODEL, MODEL + ":latest") for m in json.load(resp)["models"]):
                return
        time.sleep(1)
    sys.exit(f"{MODEL} is still loaded two minutes after it was told to unload")


def both_orders(item, history, row, out, done):
    """The two final calls with each policy first, on a newly loaded model each time; finished rows are skipped."""
    tool_text = "\n".join(m["content"] for m in history if m["role"] == "tool")
    for first in ("kept", "dropped"):
        made = {**row, "first": first, "history_sha256": history_sha(history)}
        if order_key(made) in done:
            continue
        fresh()
        for name in (first, "dropped" if first == "kept" else "kept"):
            warmed = warm(history)
            answer, cost = final(history, name == "kept")
            made[name] = {**score(item, answer, tool_text, cost["done_reason"]), **cost, **warmed}
        with open(out, "a") as f:
            f.write(json.dumps(made) + "\n")
        print(item["chunk"], "first", first, *(f"{n} read {made[n]['read_tokens']} of {made[n]['prompt_tokens']} in {made[n]['read_s']} s" for n in ("kept", "dropped")), flush=True)


def order_key(r):
    return (r["chunk"], r["first"], r.get("history_sha256"), json.dumps(r.get("settings"), sort_keys=True))


def cut_check(items):
    """Both final calls from histories cut at CUT_STEPS steps, and the order check of the first few."""
    made = {r["chunk"]: r for r in held.rows(RESULTS) if r["model"] == MODEL and r["pass_kept"] is not None}
    if any(r.get("settings") != cfg for r in made.values()):
        sys.exit("the finished rows were made with other settings: run the cut with the run's REPLAY_THINK, REPLAY_STEPS and loop variables")
    traces = {t["chunk"]: t["history"] for t in held.rows(TRACES)
              if t["model"] == MODEL and t["chunk"] in made and history_sha(t["history"]) == made[t["chunk"]].get("trace_sha256")}
    use = [(item, cut_history(traces[item["chunk"]])) for item in items if item["chunk"] in traces]
    use = [(item, history) for item, history in use if history][:CUTS]
    done = {history_key(r) for r in held.rows(CUT)}
    checked = {order_key(r) for r in held.rows(CUT.with_suffix(".order.jsonl")) if r["model"] == MODEL}
    for n, (item, history) in enumerate(use):
        row = {"model": MODEL, "chunk": item["chunk"], "steps": CUT_STEPS, "settings": {**cfg, "steps": CUT_STEPS}}
        if history_key({**row, "history_sha256": history_sha(history)}) not in done:
            start, tool_text = time.time(), "\n".join(m["content"] for m in history if m["role"] == "tool")
            pair = {**row, "history_sha256": history_sha(history), "reached_limit": True, "loop_secs": 0, **warm(history)}
            for name in ("kept", "dropped"):  # kept first, as in the main run
                answer, cost = final(history, name == "kept")
                pair[name] = {**score(item, answer, tool_text, cost["done_reason"]), **cost}
            pair.update(pass_kept=pair["kept"]["pass"], pass_dropped=pair["dropped"]["pass"], secs=round(time.time() - start))
            with open(CUT, "a") as f:
                f.write(json.dumps(pair) + "\n")
            print(item["chunk"], "cut", pair["pass_kept"], pair["pass_dropped"], pair["secs"], flush=True)
        if n < CONTROLS:
            both_orders(item, history, row, CUT.with_suffix(".order.jsonl"), checked)
    if len(use) < CUTS:
        print(f"only {len(use)} of the {CUTS} histories wanted: too few finished questions made a third model call", flush=True)
        sys.exit(3)


def order_check(items):
    """Both final calls in both orders for every saved history, each after the same warm-up."""
    by_chunk = {item["chunk"]: item for item in items}
    done = {order_key(r) for r in held.rows(ORDER) if r["model"] == MODEL}
    use, left_out = eligible(held.rows(RESULTS), held.rows(HISTORIES), MODEL)
    for chunk, why in left_out.items():
        print(chunk, "left out:", why, flush=True)
    made = {r["chunk"]: r for r in held.rows(RESULTS) if r["model"] == MODEL and r["pass_kept"] is not None}
    other = [h["chunk"] for h in use if made[h["chunk"]].get("settings") != cfg]
    if other:  # the two final calls of a pair must be the run's own calls, made again
        sys.exit(f"{len(other)} histories were made with other settings ({made[other[0]].get('settings') or 'none recorded'}; now {cfg}): "
                 "run the order check with the run's REPLAY_THINK, REPLAY_STEPS and loop variables")
    for saved in use:
        if saved["chunk"] not in by_chunk:
            continue
        both_orders(by_chunk[saved["chunk"]], saved["history"], {"model": MODEL, "chunk": saved["chunk"], "steps": saved["steps"], "settings": cfg}, ORDER, done)


everything = held.load_questions()
items = everything[: ONLY or None]
MIN_CUTS = int(os.environ.get("REPLAY_MIN_CUTS", "0"))
agent.FORCE = False  # the loop stops at its step limit; the forced answer is made here, twice
# steps and the question file too: a resume with others must stop, also when every question looks finished
cfg = {**agent.settings(MODEL), "think": THINK, "steps": STEPS, "questions_sha256": sha(held.QUESTIONS.read_text())}
if MODE == ["order"]:
    order_check(items)
    sys.exit()
if MODE == ["cut"]:
    cut_check(items)
    sys.exit()
kept = [r for r in held.rows(RESULTS) if r["model"] == MODEL and r["pass_dropped"] is not None]
done = {r["chunk"] for r in kept}
held.same_settings(kept, cfg, MODEL, RESULTS, "HELDOUT_REPLAY_RESULTS")
errors, deep = 0, 0  # deep: finished questions with a third model call
turns = {r["chunk"]: r["turns"] for r in kept if "turns" in r}
for n, item in enumerate(everything):
    if n >= len(items) and (deep >= MIN_CUTS or n >= 2 * len(items)):  # a pilot stays a pilot
        break
    if item["chunk"] in done:
        deep += turns.get(item["chunk"], 0) > CUT_STEPS
        continue
    row, start, trace = {"model": MODEL, "chunk": item["chunk"], "kind": item["kind"], "steps": STEPS, "settings": cfg}, time.time(), []
    API_CALLS.clear()
    try:
        text, used = agent.run(MODEL, item["q"], think=THINK, steps=STEPS, trace=trace)
        tool_text = "\n".join(m["content"] for m in trace if m["role"] == "tool")
        row.update(calls=len(used), turns=sum(m["role"] == "assistant" for m in trace), loop_secs=round(time.time() - start),
                   reached_limit=text.startswith("(no answer"), api_calls=list(API_CALLS), trace_sha256=history_sha(trace))
        with open(TRACES, "a") as f:
            f.write(json.dumps({"model": MODEL, "chunk": item["chunk"], "steps": STEPS, "history": trace}) + "\n")
        if row["reached_limit"]:
            row["history_sha256"] = history_sha(trace)  # ties the row to the history it was made from
            with open(HISTORIES, "a") as f:  # saved before the final calls: the order check starts from here
                f.write(json.dumps({"model": MODEL, "chunk": item["chunk"], "steps": STEPS, "history": trace}) + "\n")
            for name, keep in (("kept", True), ("dropped", False)):  # kept first: see the module text
                answer, cost = final(trace, keep)
                row[name] = {**score(item, answer, tool_text, cost["done_reason"]), **cost}
            row.update(pass_kept=row["kept"]["pass"], pass_dropped=row["dropped"]["pass"])
        else:  # the loop answered by itself: both settings give this answer
            row["own"] = score(item, text, tool_text, API_CALLS[-1]["done_reason"])
            row.update(pass_kept=row["own"]["pass"], pass_dropped=row["own"]["pass"])
    except Exception as exc:  # an infrastructure error is not a wrong answer
        row.update(pass_kept=None, pass_dropped=None, error=f"{type(exc).__name__}: {exc}"[:200])
        errors += 1
    deep += row["pass_kept"] is not None and row["turns"] > CUT_STEPS
    row["secs"] = round(time.time() - start)
    with open(RESULTS, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(item["chunk"], "limit" if row.get("reached_limit") else "own", row["pass_kept"], row["pass_dropped"], row["secs"], flush=True)
if errors:
    sys.exit(f"{errors} questions hit an infrastructure error: run the same command again")
