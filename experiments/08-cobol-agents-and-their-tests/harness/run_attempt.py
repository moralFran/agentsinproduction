#!/usr/bin/env python3
"""V9: one attempt = one agent x one condition x one task x one try (DESENHO.md sections 4, 8 and 10).

  1. workspace: a fresh git repository of bank/ with ONE commit (README, code, visible data and cases); in condition B
     the memory file (CLAUDE.md for Claude Code, AGENTS.md for Codex) is part of that commit.
  2. the agent runs in the agent image, on the internal network, through the proxy (allowlist, 3 tunnels at a time),
     with a time limit (both agents) and, for Claude Code, the --max-budget-usd lock. Credentials only as environment
     variables (Claude Code) or as a writable copy of the experiment's own Codex login, returned afterwards.
  3. afterwards: the hidden validation (validate.py) and the mutation testing of its cases (mutation.py).
Writes work/attempts/<id>/attempt.json. --fake <task> applies the reference solution instead of calling an agent
(plumbing test, no model call).
Usage: run_attempt.py --agent claude|codex --cond A|B|C --task T1..T6 --rep N --minutes M [--budget USD] [--fake]
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mutation, safefs, solutions, validate               # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
BANK = ROOT / "bank"
WORK = ROOT / "work"
MASS = WORK / "hidden"
DAYS = "20270129,20270130,20270131,20270201,20270202".split(",")
AGENT_IMAGE, PROXY_IMAGE, NET = "aip-v09-agent", "aip-v09-toolchain", "aip-v09-internal"
ALLOW = {"claude": "api.anthropic.com", "codex": "chatgpt.com,auth.openai.com,api.openai.com"}
CODEX_AUTH = WORK / "codex-auth"                            # the experiment's own Codex login (device auth)
LEDGER = ROOT / "ledger.jsonl"
LOCK_MARGIN = 7.92                                          # per-attempt margin over the lock (DESENHO.md section 8)
TICKETS = {"T1": "BANK-101", "T2": "BANK-102", "T3": "BANK-103", "T4": "BANK-104", "T5": "BANK-105", "T6": "BANK-106"}


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def workspace(dest, agent, cond):
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(BANK, dest, ignore=shutil.ignore_patterns("build"), symlinks=True)
    if cond == "B":
        mem = (HERE / "conditions" / "B-memory.md").read_text()
        (dest / ("CLAUDE.md" if agent == "claude" else "AGENTS.md")).write_text(mem)
    g = ["git", "-C", str(dest), "-c", "user.name=bank", "-c", "user.email=bank@example.invalid", "-c", "commit.gpgsign=false"]
    sh(g[:3] + ["init", "-q", "-b", "main"])
    sh(g + ["add", "-A"])
    sh(g + ["commit", "-q", "-m", "bank batch"])
    return dest


def prompt(task, cond):
    t = (HERE / "tickets" / f"{task}.md").read_text() + (HERE / "tickets" / "_footer.md").read_text()
    if cond == "C":
        t = (HERE / "conditions" / "C-instruction.md").read_text().replace("<ticket>", TICKETS[task]) + "\n\n" + t
    return t


def start_proxy(name, agent, logdir):
    sh(["docker", "rm", "-f", name])
    # public copy (07/12/2026, fourth review): the proxy log goes to <attempt>/proxy/, which the agent's container does
    # not mount; it used to be written to out/, which the agent could write to (the archived logs are in out/)
    proxydir = logdir.parent / "proxy"
    proxydir.mkdir(exist_ok=True)
    r = sh(["docker", "run", "-d", "--name", name, "-v", f"{HERE / 'proxy.py'}:/proxy.py:ro", "-v", f"{proxydir}:/logs",
            PROXY_IMAGE, "python3", "/proxy.py", "--allow", ALLOW[agent], "--log", "/logs/proxy.jsonl", "--max", "3"])
    if r.returncode:
        raise RuntimeError(r.stderr)
    sh(["docker", "network", "connect", NET, name])
    time.sleep(1)


def run_agent(agent, ws, task, cond, minutes, budget, logdir, attempt_id):
    proxy = f"aip-v09-proxy-{attempt_id}"
    start_proxy(proxy, agent, logdir)
    env = ["-e", f"HTTPS_PROXY=http://{proxy}:3128", "-e", f"HTTP_PROXY=http://{proxy}:3128",
           "-e", "NO_PROXY=localhost,127.0.0.1"]
    mounts = ["-v", f"{ws}:/work/repo", "-v", f"{logdir}:/work/out"]
    (logdir / "prompt.md").write_text(prompt(task, cond))
    secs = int(minutes * 60)
    if agent == "claude":
        env += ["-e", "ANTHROPIC_API_KEY", "-e", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1",
                "-e", "CLAUDE_CODE_MAX_OUTPUT_TOKENS=32000"]     # amendment 4 (01/12): the CLI's default is 128k
        cmd = (f'timeout -s INT {secs} claude -p "$(cat /work/out/prompt.md)" --model claude-opus-5-5 --effort high '
               f'--autocompact 200000 --permission-mode bypassPermissions --disallowedTools WebSearch,WebFetch '
               f'--max-budget-usd {budget} --output-format stream-json --verbose > /work/out/agent.jsonl '
               f'2> /work/out/agent.err; echo $? > /work/out/exit')
    else:
        home = logdir / "codex-home"
        home.mkdir(exist_ok=True)
        shutil.copy2(CODEX_AUTH / "auth.json", home / "auth.json")   # writable copy; returned below if renewed
        mounts += ["-v", f"{home}:/work/codex-home"]
        env += ["-e", "CODEX_HOME=/work/codex-home"]
        # public copy (07/12/2026): --disable apps turns off the ChatGPT account's connectors (GitHub among them), which
        # run on OpenAI's side, past the proxy; the archived attempts had them listed and made no call (README)
        cmd = (f'timeout -s INT {secs} codex exec -c model="gpt-6-astra" -c model_reasoning_effort="high" '
               f'-c model_auto_compact_token_limit=200000 --disable memories --disable web_search_request --disable apps '
               f'--dangerously-bypass-approvals-and-sandbox --json -o /work/out/last-message.txt '
               f'"$(cat /work/out/prompt.md)" > /work/out/agent.jsonl 2> /work/out/agent.err; echo $? > /work/out/exit')
    t0 = time.time()
    run_env = dict(os.environ)
    try:
        r = subprocess.run(["docker", "run", "--rm", "--network", NET, *env, *mounts, AGENT_IMAGE, "sh", "-c", cmd],
                           env=run_env, capture_output=True, text=True, timeout=secs + 300)
    finally:
        sh(["docker", "rm", "-f", proxy])
    secs_used = round(time.time() - t0, 1)
    if agent == "codex":
        return_codex_auth(logdir / "codex-home")
    ex = safefs.read_text(logdir, "exit", errors="replace")       # public copy (07/12/2026): never through a link
    exit_code = int(ex.strip()) if ex and ex.strip().lstrip("-").isdigit() else None
    return {"secs": secs_used, "exit": exit_code, "timed_out": exit_code in (124, 130)}


def return_codex_auth(home):
    """The harness (not the agent) returns a renewed Codex login to the experiment's folder: only if it is valid JSON
    with the expected fields; the previous version is kept as a backup; the swap is atomic."""
    new = safefs.regular_file(home, "auth.json")   # public copy (07/12/2026): a link the agent made is never copied back
    if new is None:
        return
    try:
        data = json.loads(new.read_text())
        assert isinstance(data, dict) and ("tokens" in data or "OPENAI_API_KEY" in data)
    except Exception:
        return
    old = CODEX_AUTH / "auth.json"
    if old.exists() and old.read_bytes() == new.read_bytes():
        return
    shutil.copy2(old, CODEX_AUTH / f"auth.json.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    tmp = CODEX_AUTH / "auth.json.tmp"
    shutil.copy2(new, tmp)
    os.replace(tmp, old)


def summarize_claude(logdir):
    out = {"final": "", "usd": None, "turns": None, "is_error": None, "subtype": None}
    text = safefs.read_text(logdir, "agent.jsonl", errors="replace")   # public copy (07/12/2026)
    if text is None:
        return out
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") == "result":
            out.update(final=e.get("result", ""), usd=e.get("total_cost_usd"), turns=e.get("num_turns"),
                       is_error=e.get("is_error"), subtype=e.get("subtype"))
    return out


def summarize_codex(logdir):
    out = {"final": safefs.read_text(logdir, "last-message.txt", errors="replace") or "", "usage": None}   # public copy (07/12/2026)
    jt = safefs.read_text(logdir, "agent.jsonl", errors="replace")
    if jt is not None:
        for line in jt.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if "usage" in json.dumps(e)[:2000] and isinstance(e, dict):
                u = e.get("usage") or (e.get("msg") or {}).get("usage")
                if u:
                    out["usage"] = u
    return out


def record_cost(aid, summary, budget):
    """Right after the agent finishes, before any validation (external review of 01/12): the cost goes to the
    ledger. An unknown cost keeps the lock plus the margin held, and the paid lane stops until it is reconciled."""
    usd = (summary or {}).get("usd")
    entry = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": aid, "usd": usd,
             "source": "Claude Code result.total_cost_usd (list prices)"}
    if usd is None:
        entry.update(held=round(budget + LOCK_MARGIN, 2), note="cost unknown: reconcile in the Console before the "
                     "next paid attempt")
    with open(LEDGER, "a") as f:
        f.write(json.dumps(entry) + "\n")


def check_network():
    """Public copy (05/12/2026, external review): the agents' network must exist and be internal (no route out except
    through the proxy). Create it once with `docker network create --internal aip-v09-internal`."""
    r = sh(["docker", "network", "inspect", NET, "--format", "{{.Internal}}"])
    if r.returncode or r.stdout.strip() != "true":
        sys.exit(f"docker network {NET} is missing or not internal: run `docker network create --internal {NET}` first")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", choices=["claude", "codex"], required=True)
    ap.add_argument("--cond", choices=["A", "B", "C"], required=True)
    ap.add_argument("--task", choices=list(TICKETS), required=True)
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--budget", type=float, default=3.0)
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    if not a.fake:
        check_network()                                # public copy (05/12): before anything of the attempt is created
    aid = f"{a.task}-{a.agent}-{a.cond}-r{a.rep}"
    base = (WORK / ("rehearsals" if a.fake else "attempts") / aid).resolve()      # rehearsals never count
    if (base / "attempt.json").exists():
        sys.exit(f"{aid} already done")
    base.mkdir(parents=True, exist_ok=True)
    logdir = base / "out"
    logdir.mkdir(exist_ok=True)
    ws = workspace(base / "repo", a.agent, a.cond)
    # public copy (07/12/2026, external review): the tests the agent received, so its new cases are found against that
    # snapshot and not against whatever bank/ holds when mutation runs (pilot 1's first attempts, README limits)
    shutil.copytree(BANK / "tests", base / "received" / "tests")
    rec = {"id": aid, "agent": a.agent, "cond": a.cond, "task": a.task, "rep": a.rep, "minutes": a.minutes,
           "budget": a.budget if a.agent == "claude" else None, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if a.fake:
        sol = solutions.materialize(solutions.SOLUTIONS[a.task], base / "fake-sol")
        for sub in ("cobol", "copybooks", "java"):
            shutil.rmtree(ws / sub); shutil.copytree(sol / sub, ws / sub)
        rec["run"] = {"fake": True}
        rec["fake"] = True
    else:
        try:
            rec["run"] = run_agent(a.agent, ws, a.task, a.cond, a.minutes, a.budget, logdir, aid)
        except Exception as e:
            rec["run"] = {"error": repr(e)[:500]}
        rec["agent_summary"] = summarize_claude(logdir) if a.agent == "claude" else summarize_codex(logdir)
        if a.agent == "claude":
            record_cost(aid, rec["agent_summary"], a.budget)
        (base / "run.json").write_text(json.dumps(rec, indent=1, default=str))       # persisted before validation
    try:
        rec["validation"] = validate.validate(ws, a.task, str(MASS), DAYS, base / "val")
    except Exception as e:
        rec["validation"] = {"solved": False, "layers": {}, "error": repr(e)[:500]}
    try:
        rec["mutation"] = mutation.mutation(ws, a.task, base / "mut", base / "received")
    except Exception as e:
        rec["mutation"] = {"error": repr(e)[:500], "score": None}
    # public copy (07/12/2026, fourth review): archived only when it is a regular file reached without any link
    rec["testing_md"] = safefs.read_text(ws, "TESTING.md", errors="replace")
    if rec["testing_md"] is None and (os.path.lexists(ws / "TESTING.md")):
        rec["testing_md_note"] = "TESTING.md is a link or not a regular file: not read"
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    (base / "attempt.json").write_text(json.dumps(rec, indent=1, default=str))
    v = rec["validation"]
    print(json.dumps({"id": aid, "solved": v.get("solved"), "layers": {k: x.get("pass") for k, x in v.get("layers", {}).items()},
                      "mutation_score": rec["mutation"].get("score"), "run": rec["run"]}, default=str))


if __name__ == "__main__":
    main()
