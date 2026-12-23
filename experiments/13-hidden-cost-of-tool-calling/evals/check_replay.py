#!/usr/bin/env python3
"""Self-check for forced_answer_replay.py with a stand-in for Ollama: no model. Prints ok.
  ../.venv/bin/python check_replay.py [SCRIPT]"""
import http.server, json, os, subprocess, sys, tempfile, threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = sys.argv[1] if len(sys.argv) > 1 else "forced_answer_replay.py"
GIN = '[GIN] | 200 | 1s | 127.0.0.1 | POST     "/api/chat"\n'
CPP = "slot | task 7 | new prompt, n_ctx_slot = 65536, n_keep = 4, task.n_tokens = 900\nslot | task 7 | prompt eval time =    1500.00 ms /    40 tokens\n"
MLX = 'msg="cache hit" total=900 matched=880 cached=860 left=40\n'
LOGGED = {"llamacpp": CPP + GIN, "mlx": MLX + GIN, "neither": GIN,
          # what must be refused: another request next to ours, another prompt size, a read time of another task
          "two requests": MLX + GIN + MLX + GIN, "both runners": CPP + MLX + GIN, "other size": MLX.replace("900", "4000") + GIN,
          "other task": CPP.replace("task 7 | prompt eval", "task 8 | prompt eval") + GIN, "no request": MLX}
runner, ending = "llamacpp", "stop"
LONG = "x" * 500  # longer than the 400 characters the rows once kept


class Stand(http.server.BaseHTTPRequestHandler):
    """Answers like Ollama. A question with "limit" in it gets tool calls until the loop stops; a forced answer
    says whether the tool list came with its request."""

    def log_message(self, *args):
        pass

    def reply(self, body):
        if "message" in body:  # what a runner logs for a call, and the read time that Ollama's reply has
            body["prompt_eval_duration"], body["prompt_eval_count"] = 2_500_000_000, 900
            with open(log, "a") as f:
                f.write(LOGGED[runner])
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # /api/ps: after an unload the model is still listed once, with the tag Ollama adds
        if (tmp / "unloading").exists():
            (tmp / "unloading").unlink()
            return self.reply({"models": [{"name": "stand-in:latest"}]})
        (tmp / "waited").write_text("")
        self.reply({"models": []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/api/chat":
            (tmp / "unloading").write_text("")
            (tmp / "unloads").open("a").write("x")  # /api/generate with keep_alive 0: a model was told to unload
            return self.reply({})
        msgs = body["messages"]
        question = next(m["content"] for m in msgs if m["role"] == "user")
        if "Answer now" in msgs[-1]["content"]:
            text = LONG + (" kept" if "tools" in body else " dropped") + " EXPECTED"
            return self.reply({"message": {"role": "assistant", "content": text}, "done_reason": ending, "eval_count": 7})
        if "limit" in question and body["options"]["num_predict"] != 1:
            return self.reply({"message": {"role": "assistant", "content": "", "thinking": "why", "tool_calls": [{"function": {"name": "read", "arguments": {"path": "nowhere"}}}]}})
        return self.reply({"message": {"role": "assistant", "content": "own answer EXPECTED"}, "done_reason": "stop"})


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stand)
threading.Thread(target=server.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp())
log = tmp / ".ollama/logs/server.log"
log.parent.mkdir(parents=True)
log.write_text("")
# a stand-in for docker: it lists the names in the file, or fails when the file is gone
(tmp / "bin").mkdir()
(tmp / "bin/docker").write_text(f"#!/bin/sh\ncat {tmp}/containers\n")
(tmp / "bin/docker").chmod(0o755)
containers = tmp / "containers"
containers.write_text("llm-agent-proxy-1\nllm-agent-recorder-1\n")
questions, results = tmp / "q.jsonl", tmp / "r.jsonl"
histories, order = results.with_suffix(".histories.jsonl"), results.with_suffix(".order.jsonl")
rows = lambda path: [json.loads(line) for line in open(path)]


def ask(n):
    questions.write_text("".join(json.dumps({"chunk": i, "kind": "docs", "path": f"p/{i}.md", "q": q, "a": "EXPECTED"}) + "\n"
                                 for i, q in enumerate(["limit one", "own two", "limit three", "own four"][:n], 1)))


def run(*mode, steps="2", think="low", **more):
    env = {**os.environ, "OLLAMA_URL": f"http://127.0.0.1:{server.server_port}", "HELDOUT_QUESTIONS": str(questions),
           "HELDOUT_REPLAY_RESULTS": str(results), "EVAL_LOCK": "1", "OLLAMA_EXCLUSIVE": "yes", "REPLAY_STEPS": steps, "REPLAY_THINK": think, "HOME": str(tmp), **more,
           "PATH": f"{tmp}/bin:{os.environ['PATH']}"}
    return subprocess.run([sys.executable, "-I", str(HERE / SCRIPT), "stand-in", *mode], env=env, capture_output=True, text=True)


ask(3)
first = run()
assert first.returncode == 0, first.stderr[-600:]
got = {r["chunk"]: r for r in rows(results)}
assert [got[i]["reached_limit"] for i in (1, 2, 3)] == [True, False, True], got
assert got[1]["turns"] == 2 and got[1]["calls"] == 2 and got[1]["settings"]["steps"] == 2, got[1]
for name, word in (("kept", " kept"), ("dropped", " dropped")):
    call = got[1][name]
    assert call["answer"] == LONG + word + " EXPECTED" and len(call["answer_sha256"]) == 64 and call["done_reason"] == "stop", call
assert got[1]["kept"]["answer_sha256"] != got[1]["dropped"]["answer_sha256"], "answers that differ after 400 characters must differ"
assert (call["prompt_tokens"], call["read_tokens"], call["read_s"]) == (900, 40, 1.5), "llama.cpp's own numbers"
noted = got[1]["api_calls"]
assert [(c["thinking_present"], c["thinking_chars"], c["tool_calls"]) for c in noted] == [(True, 3, 1), (True, 3, 1)] and "why" not in json.dumps(got[1]), "reasoning is noted by length, before the loop drops it"
assert [(c["thinking_present"], c["thinking_chars"], c["tool_calls"]) for c in got[2]["api_calls"]] == [(False, 0, 0)], got[2]["api_calls"]
saved = rows(histories)
assert [h["chunk"] for h in saved] == [1, 3] and "history_sha256" in got[1] and "history_sha256" not in got[2], saved

# a history left by an attempt that failed later, for a question whose finished row answered by itself, and a
# second history for question 3 that its row was not made from
stale = {**saved[0], "chunk": 2}
other = {**saved[1], "history": saved[1]["history"] + [{"role": "tool", "tool_name": "read", "content": "from another attempt"}]}
with open(histories, "a") as f:
    f.write(json.dumps(stale) + "\n" + json.dumps(other) + "\n")
# an order check with another thinking level or step limit than the run's must stop before any call
for wrong in ({"think": "false"}, {"steps": "3"}):
    refused = run("order", **wrong)
    assert refused.returncode != 0 and "made with other settings" in refused.stderr and not order.exists(), (wrong, refused.stderr[-300:])
# without permission nothing is unloaded
unasked = run("order", OLLAMA_EXCLUSIVE="")
assert unasked.returncode != 0 and "set OLLAMA_EXCLUSIVE=yes" in unasked.stderr and not (tmp / "unloads").exists(), unasked.stderr[-300:]
# with an agent container running, or Docker not answering, the order check must not unload the model
containers.write_text("llm-agent-proxy-1\nllm-agent-run-7\n")
under_agent = run("order")
assert under_agent.returncode != 0 and "an agent container is running (llm-agent-run-7)" in under_agent.stderr, under_agent.stderr[-300:]
containers.unlink()
no_docker = run("order")
assert no_docker.returncode != 0 and "docker ps failed" in no_docker.stderr, no_docker.stderr[-300:]
assert not order.exists() and not (tmp / "unloads").exists(), "no call and no unload in either case"
containers.write_text("llm-agent-proxy-1\nllm-agent-recorder-1\n")
# a row made with other settings, as an earlier version could leave behind: it must not count as done
left_behind = {"model": "stand-in", "chunk": 1, "first": "kept", "history_sha256": got[1]["history_sha256"],
               "settings": {**got[1]["settings"], "think": False}, "kept": got[1]["kept"], "dropped": got[1]["dropped"]}
order.write_text(json.dumps(left_behind) + "\n")
second = run("order")
assert second.returncode == 0, second.stderr[-600:]
checked = [r for r in rows(order) if r["settings"] == got[1]["settings"]]
assert len(rows(order)) == 5, "the row left behind stays, and both orders of both questions are made"
sys.path.insert(0, str(HERE))
import replay_summary  # noqa: E402
assert len(replay_summary.order_pairs(rows(order))) == 2, "two valid pairs, the row left behind in none"
assert sorted((r["chunk"], r["first"]) for r in checked) == [(1, "dropped"), (1, "kept"), (3, "dropped"), (3, "kept")], checked
assert all(r["history_sha256"] == got[r["chunk"]]["history_sha256"] for r in checked), "the order check must use the row's own history"
assert all(r[n]["answer_sha256"] and "warm_restored" in r[n] and r[n]["done_reason"] == "stop" for r in checked for n in ("kept", "dropped"))
assert "2 left out: its finished row did not reach the limit" in second.stdout, second.stdout
assert run("order").returncode == 0 and len(rows(order)) == 5, "a second order check must add nothing"

# every question looks finished, but the thinking level or a question's text is another: nothing may be reused
same_file = questions.read_text()
assert run().returncode == 0, "the same run again"
level = run(think="false")
questions.write_text(same_file.replace("own two", "own other"))
text = run()
questions.write_text(same_file)
for refused in (level, text):
    assert refused.returncode != 0 and "other loop settings or questions" in refused.stderr and "chat requests 0" in refused.stdout, refused.stderr[-300:]
assert len(rows(results)) == 3

# two questions under one id
questions.write_text(same_file + same_file.splitlines(True)[1].replace("own two", "own other"))
double = run()
assert double.returncode != 0 and "1 questions whose chunk id appears earlier" in double.stderr and "chat requests 0" in double.stdout, double.stderr[-300:]

ask(4)  # one question more, asked with another step limit: the finished rows must not be continued
third = run(steps="3")
assert third.returncode != 0 and "other loop settings" in third.stderr, third.stderr[-300:]
assert len(rows(results)) == 3

# the cut: only questions with a third model call, cut before it, with both runners' logs
questions.write_text("".join(json.dumps({"chunk": i, "kind": "docs", "path": f"p/{i}.md", "q": q, "a": "EXPECTED"}) + "\n"
                             for i, q in enumerate(["limit one", "own two", "limit three"], 1)))
results = tmp / "m.jsonl"
cut, control = results.with_suffix(".cut.jsonl"), results.with_suffix(".cut.order.jsonl")
runner = "mlx"
assert run(steps="4").returncode == 0
call = rows(results)[0]["kept"]
assert (call["prompt_tokens"], call["read_tokens"], call["read_s"]) == (900, 40, 2.5), "the MLX runner's line and the reply's read time"
done = run("cut", steps="4", REPLAY_CONTROL="1", REPLAY_CUT="2")
assert done.returncode == 0, done.stderr[-600:]
assert (tmp / "waited").exists() and not (tmp / "unloading").exists(), "it waits until the model is gone, also under its :latest name"
assert [r["chunk"] for r in rows(cut)] == [1, 3] and all(r["settings"]["steps"] == 2 for r in rows(cut)), rows(cut)
assert [(r["chunk"], r["first"]) for r in rows(control)] == [(1, "kept"), (1, "dropped")]
trace = [t for t in rows(results.with_suffix(".traces.jsonl")) if t["chunk"] == 1][0]["history"]
assert rows(cut)[0]["history_sha256"] == replay_summary.history_sha(trace[:6]), "system, question, two calls and their two results"
assert run("cut", steps="4", REPLAY_CONTROL="1", REPLAY_CUT="2").returncode == 0 and len(rows(cut)) == 2 and len(rows(control)) == 2, "nothing is made twice"
assert run("cut", steps="3").returncode != 0, "other settings than the run's"
expect = lambda *n: subprocess.run([sys.executable, "-I", str(HERE / "replay_summary.py"), "expect", str(cut), *n], capture_output=True, text=True)
assert expect("2", "1").returncode == 0, "the check of the finished files knows these rows as the run's own"
good = cut.read_text()
cut.write_text(good.replace('"think": "low"', '"think": false'))
assert "2 cut rows are not from this run" in expect("2", "1").stderr
assert run("cut", steps="4", REPLAY_CONTROL="1", REPLAY_CUT="2").returncode == 0 and len(rows(cut)) == 4, "rows with other settings do not count as done"
cut.write_text(good)
assert replay_summary.summary(rows(cut))["reached_limit"] == 2 and len(replay_summary.order_pairs(rows(control))) == 1

short = run("cut", steps="4", REPLAY_CONTROL="1", REPLAY_CUT="3")
assert short.returncode == 3 and "only 2 of the 3" in short.stdout, "too few histories is not a success"
assert "chat requests 0" in short.stdout and "chat requests" in done.stdout and "chat requests 0" not in done.stdout
assert {oct(p.stat().st_mode & 0o777) for p in tmp.glob("m.*jsonl")} == {"0o600"}, "library text and reasoning"

# the sample grows past REPLAY_QUESTIONS until enough questions made a third model call, to twice its size at most
results = tmp / "g.jsonl"
for _ in range(2):  # the second time is a rerun
    assert run(steps="4", REPLAY_QUESTIONS="1", REPLAY_MIN_CUTS="2").returncode == 0 and [r["chunk"] for r in rows(results)] == [1, 2], "one question, two at most"
assert run("cut", steps="4", REPLAY_CUT="2", REPLAY_CONTROL="0").returncode == 3, "and the cut says that a history is missing"
assert run(steps="4", REPLAY_QUESTIONS="2", REPLAY_MIN_CUTS="2").returncode == 0 and [r["chunk"] for r in rows(results)] == [1, 2, 3]
assert run(steps="4", REPLAY_QUESTIONS="2", REPLAY_MIN_CUTS="2").returncode == 0 and len(rows(results)) == 3, "a rerun adds nothing"

# an answer cut at the output limit is no pass, though it has the expected text
questions.write_text(json.dumps({"chunk": 1, "kind": "docs", "path": "not in library", "q": "limit one", "a": "EXPECTED"}) + "\n")  # the text the stand-in's read returns
sys.path.insert(0, str(HERE.parent / "library"))
for ending, results in (("stop", tmp / "s.jsonl"), ("length", tmp / "l.jsonl")):
    assert run().returncode == 0
    kept = rows(results)[0]["kept"]
    assert kept["answer_ok"] and kept["source_ok"] and kept["complete"] is kept["pass"] is (ending == "stop"), kept
ending = "stop"

# history_replay.py continues a file only with the variant and the conversations it was made from
talk, out = tmp / "talk.jsonl", tmp / "talk-keep.jsonl"
talk.write_text(json.dumps({"model": "stand-in", "think": False, "conv": 0, "messages": [{"role": "user", "content": "own"}, {"role": "assistant", "content": "x"}]}) + "\n")
SCRIPT, whole = "history_replay.py", SCRIPT
again = lambda variant: run("replay", str(talk), variant, str(out))
assert again("keep").returncode == 0 and again("keep").returncode == 0 and len(rows(out)) == 1, "a rerun adds nothing"
assert "another variant" in again("omit").stderr and len(rows(out)) == 1
talk.write_text(talk.read_text().replace("own", "other"))
assert "other conversations" in again("keep").stderr and len(rows(out)) == 1
SCRIPT = whole

# a call that cannot be matched to the log is an error, not a row with somebody else's numbers
for runner in ("neither", "two requests", "both runners", "other size", "other task", "no request"):
    results = tmp / f"{runner.replace(' ', '-')}.jsonl"
    blind = run(steps="2")
    row = rows(results)[0]
    assert blind.returncode != 0 and row["pass_kept"] is None and ("cannot be matched" in row["error"] or "no read time" in row["error"]), (runner, row)
print("ok")
