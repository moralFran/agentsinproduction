#!/usr/bin/env python3
"""V9 pilot (DESENHO.md section 8): condition A on the 6 tasks and condition C on T1, T3 and T5, one try per agent:
18 attempts that do NOT count in the results. Two lanes run side by side, one per agent; inside a lane, one attempt at a
time (the Codex login is never used by two attempts at once).

Budget (Claude Code only): before each paid attempt, spent (ledger.jsonl) + the lock + the margin must fit under the
US$65 cap; after it, its total_cost_usd goes to the ledger. Pilot settings: 45 minutes and a US$4 lock per attempt
(the pilot measures what the collection's limits will be).
"""
import json, pathlib, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
LEDGER = ROOT / "ledger.jsonl"
CAP, LOCK, MARGIN, MINUTES = 65.0, 4.0, 7.92, 45
REP = int(sys.argv[1]) if len(sys.argv) > 1 else 0         # pilot 1: rep 0; pilot 2 (amendment 5): rep 90
JOBS = [(t, "A") for t in ("T1", "T2", "T3", "T4", "T5", "T6")]
if REP == 0:
    JOBS += [(t, "C") for t in ("T1", "T3", "T5")]
lock = threading.Lock()


def entries():
    return [json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()] if LEDGER.exists() else []


def spent():
    """Known costs plus what is held for attempts whose cost is unknown (until reconciled)."""
    return sum((e.get("usd") if e.get("usd") is not None else e.get("held", 0)) for e in entries())


def unknown():
    return [e["id"] for e in entries() if e.get("usd") is None and not e.get("reconciled")]


def lane(agent):
    for task, cond in JOBS:
        aid = f"{task}-{agent}-{cond}-r{REP}"
        if (ROOT / "work" / "attempts" / aid / "attempt.json").exists():
            continue
        if agent == "claude":
            with lock:
                if unknown():
                    print(f"STOP {aid}: unknown cost of {unknown()}; reconcile before any paid attempt", flush=True)
                    return
                s = spent()
                if s + LOCK + MARGIN > CAP:
                    print(f"STOP {aid}: spent {s:.2f} + lock {LOCK} + margin {MARGIN} > cap {CAP}", flush=True)
                    return
        t0 = time.time()
        r = subprocess.run([sys.executable, str(HERE / "run_attempt.py"), "--agent", agent, "--cond", cond, "--task", task,
                            "--rep", str(REP), "--minutes", str(MINUTES), "--budget", str(LOCK)],
                           capture_output=True, text=True)
        line = (r.stdout.strip().splitlines() or [""])[-1]
        print(f"{aid} ({round((time.time() - t0) / 60, 1)} min): {line} {r.stderr.strip()[-400:] if r.returncode else ''}",
              flush=True)
        if agent == "claude" and not any(e["id"] in (aid, "pilot/" + aid) for e in entries()):
            # run_attempt writes the cost right after the agent; if it never did, the cost is unknown: hold it
            with lock, open(LEDGER, "a") as f:
                f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": aid, "usd": None,
                                    "held": round(LOCK + MARGIN, 2), "note": "attempt ended without a cost record"}) + "\n")


threads = [threading.Thread(target=lane, args=(a,)) for a in ("claude", "codex")]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("PILOT DONE · spent", round(spent(), 4), flush=True)
