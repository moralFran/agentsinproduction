#!/usr/bin/env python3
"""V9 collection (DESENHO.md section 8), after the pilot froze the limits in work/params.json:
  {"reps": 1|2, "minutes": M, "lock": T, "margin": 7.92, "cap": 65.0, "order_seed": N}

- Blocks of (task, rep), each with 6 cells: 2 agents x 3 conditions. Every block of rep 1 runs before any block of
  rep 2, so a budget stop loses repetitions, not whole tasks.
- A block starts only if known spend + held + 3 x (lock + margin) fits under the cap (the lock is imposed by the CLI
  on every paid attempt, so a block can never go over).
- Inside a block the two agents run side by side; each agent's cells run one at a time (the Codex login is never
  shared by two attempts at once).
- An attempt that fails for infrastructure (no agent output, an API or plan refusal, the container died) is redone
  from scratch in the same place, at most 3 times; its cost stays in the ledger. A Codex plan refusal pauses the lane
  for 30 minutes before the redo.
- An unknown Claude Code cost stops the paid lane until it is reconciled.
"""
import json, pathlib, random, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import safefs                                               # noqa: E402  public copy (07/12/2026)
ROOT = HERE.parent
W = ROOT / "work"
LEDGER = ROOT / "ledger.jsonl"
P = json.loads((W / "params.json").read_text())
TASKS = ["T1", "T2", "T3", "T4", "T5", "T6"]
CONDS = ["A", "B", "C"]
lock = threading.Lock()


def entries():
    return [json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()] if LEDGER.exists() else []


def spent():
    return sum((e.get("usd") if e.get("usd") is not None else e.get("held", 0)) for e in entries())


def unknown():
    return [e["id"] for e in entries() if e.get("usd") is None and not e.get("reconciled")]


def infra_failure(aid):
    """True when the attempt says nothing about the agent: no output at all, or the CLI never got an answer."""
    a = W / "attempts" / aid
    run = json.loads((a / "run.json").read_text()) if (a / "run.json").exists() else {}
    if "error" in run.get("run", {}):
        return True
    out = a / "out"
    err = safefs.read_text(out, "agent.err", errors="replace") or ""     # public copy (07/12/2026): no link followed
    jtext = safefs.read_text(out, "agent.jsonl", errors="replace")
    if not jtext:
        return True
    refusal = ("usage limit", "rate limit", "Too Many Requests", "insufficient_quota", "overloaded", "Unauthorized")
    return any(r.lower() in err.lower() for r in refusal) and not (out / "last-message.txt").exists() and \
        '"type":"result"' not in jtext[-4000:]


def run_cell(task, agent, cond, rep):
    aid = f"{task}-{agent}-{cond}-r{rep}"
    for attempt in range(1, 4):
        target = W / "attempts" / aid
        if (target / "attempt.json").exists():
            return
        r = subprocess.run([sys.executable, str(HERE / "run_attempt.py"), "--agent", agent, "--cond", cond, "--task", task,
                            "--rep", str(rep), "--minutes", str(P["minutes"]), "--budget", str(P["lock"])],
                           capture_output=True, text=True)
        line = (r.stdout.strip().splitlines() or [""])[-1]
        print(f"{aid} try {attempt}: {line} {r.stderr.strip()[-300:] if r.returncode else ''}", flush=True)
        if not infra_failure(aid):
            return
        # infrastructure: keep the failed try for the record, redo from scratch in the same place
        fail_dir = W / "infra" / f"{aid}-try{attempt}"
        fail_dir.parent.mkdir(exist_ok=True)
        if target.exists():
            target.rename(fail_dir)
        print(f"{aid}: infrastructure failure, kept in {fail_dir.name}", flush=True)
        if agent == "codex":
            time.sleep(1800)
    print(f"{aid}: 3 infrastructure failures, the cell stays missing", flush=True)


def lane(agent, cells, rep):
    for task, cond in cells:
        if agent == "claude" and unknown():
            print(f"STOP claude lane: unknown cost of {unknown()}", flush=True)
            return
        run_cell(task, agent, cond, rep)


def main():
    rng = random.Random(P["order_seed"])
    for rep in range(1, P["reps"] + 1):
        order = TASKS[:]
        rng.shuffle(order)
        for task in order:
            with lock:
                need = 3 * (P["lock"] + P["margin"])
                if unknown():
                    print(f"STOP before block {task}-r{rep}: unknown cost of {unknown()}", flush=True)
                    return
                if spent() + need > P["cap"]:
                    print(f"STOP before block {task}-r{rep}: spent {spent():.2f} + {need:.2f} > cap {P['cap']}", flush=True)
                    return
            conds = CONDS[:]
            rng.shuffle(conds)
            ts = [threading.Thread(target=lane, args=(a, [(task, c) for c in conds], rep)) for a in ("claude", "codex")]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            print(f"block {task}-r{rep} done · spent {spent():.2f}", flush=True)
    print("COLLECTION DONE · spent", round(spent(), 4), flush=True)


if __name__ == "__main__":
    main()
