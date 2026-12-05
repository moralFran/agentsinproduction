#!/usr/bin/env python3
"""Run one review: run.py <case-id> <P|A|B|C> <rep> [--cap USD] [--dry]

Writes the full log (every message, thinking included) to the SSD, WORK/reviews/<case>/<cond>-r<rep>/, and a summary
with the final report to review/runs/<case>__<cond>__r<rep>.json. Limits and the cap per review are recorded in it.
--dry builds the snapshot and exercises the tools without any model call.
"""
import argparse, json, os, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from conditions import CONDITIONS, material          # noqa: E402
from llm import MODEL, held, spent                          # noqa: E402
from snap import WORK, all_cases, build               # noqa: E402
from tools import Tools                               # noqa: E402
import paths                                          # noqa: E402  # public copy (05/12): outputs go to the run's directory

HERE = pathlib.Path(__file__).resolve().parent
LIMITS = {"max_tokens": 16000, "max_turns": 40, "max_tool_calls": 60}       # main agents and specialists
VLIMITS = {"max_tokens": 8000, "max_turns": 15, "max_tool_calls": 20}       # verifiers (condition B)


def claim_attempt(case, cond, rep):
    """Reserve the next attempt number PERSISTENTLY before anything runs (third external review, 29/11): an attempt
    interrupted before writing its summary keeps its number, id, folder and cost. The claim is a marker file
    runs/<case>__<cond>__r<rep>__a<N>.started created with O_EXCL (atomic); numbers already used by a marker, a summary
    or a review folder on the SSD are skipped."""
    runs = paths.RUNS; runs.mkdir(parents=True, exist_ok=True)  # public copy (05/12): was HERE / "runs"
    used = {int(p.name.split("__a")[-1].split(".")[0]) for p in runs.glob(f"{case}__{cond}__r{rep}__a*")}
    used |= {int(p.name.rsplit("-a", 1)[1]) for p in (WORK / "reviews" / case).glob(f"{cond}-r{rep}-a*") if p.name.rsplit("-a", 1)[1].isdigit()}
    n = max(used or {0}) + 1
    while True:
        try:
            fd = os.open(runs / f"{case}__{cond}__r{rep}__a{n}.started", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, time.strftime("%Y-%m-%dT%H:%M:%S").encode()); os.close(fd)
            return n
        except FileExistsError:
            n += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("cond", choices=list(CONDITIONS)); ap.add_argument("rep", type=int)
    ap.add_argument("--cap", type=float, default=3.0); ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    snap = build(a.case, all_cases()[a.case])
    tools = Tools(snap)
    if a.dry:
        mat = material(snap)
        print(json.dumps({"snapshot": str(snap), "material_chars": len(mat),
                          "list_dir": tools.run("list_dir", {})[0][:300],
                          "search": tools.run("search", {"pattern": "def |func ", "glob": "*.py"})[0][:300],
                          "escape": tools.run("read_file", {"path": "../../../etc/hosts"})}, indent=1))
        return
    paths.require_new_run()  # public copy (05/12): a review never writes into the archived run
    # external review of 29/11: a redo must not reuse the id (costs mixed, budget shared) or the folder (log overwritten)
    attempt = claim_attempt(a.case, a.cond, a.rep)
    rid = f"{a.case}/{a.cond}/r{a.rep}/a{attempt}"
    out_dir = WORK / "reviews" / a.case / f"{a.cond}-r{a.rep}-a{attempt}"
    out_dir.mkdir(parents=True, exist_ok=True)
    log, extra = [], {}
    ctx = {"rid": rid, "cap": a.cap, "snap": snap, "material": material(snap), "tools": tools, "limits": LIMITS,
           "vlimits": VLIMITS, "log": log, "extra": extra}
    t0 = time.time()
    try:
        res = CONDITIONS[a.cond](ctx)
    except Exception as e:                            # API failure (public copy: no SDK retries since 05/12): an infrastructure failure
        refused = any(m in str(e) for m in ("specified API usage limits", "credit balance is too low"))
        res = {"text": "", "stop": "account_refused" if refused else "infra_error", "complete": False, "limited": False,
               "turns": 0, "tool_calls": 0, "skipped_tool_calls": 0, "error": repr(e)[:500]}
    finally:
        (out_dir / "log.jsonl").write_text("\n".join(json.dumps(x, default=str) for x in log) + "\n")
    summ = {"review": rid, "case": a.case, "condition": a.cond, "rep": a.rep, "attempt": attempt, "model": MODEL, "cap_usd": a.cap,
            "limits": LIMITS, "vlimits": VLIMITS if a.cond == "B" else None, "usd": round(spent(rid), 4),
            "secs": round(time.time() - t0, 1), "stop": res["stop"], "complete": res["complete"], "limited": res["limited"],
            "turns": res["turns"], "tool_calls": res["tool_calls"], "skipped_tool_calls": res["skipped_tool_calls"],
            "held_usd": round(held(rid), 4), "error": res["error"], "extra": extra, "report": res["text"],
            "log": str(out_dir / "log.jsonl")}
    (out_dir / "report.md").write_text(res["text"] + "\n")
    paths.RUNS.mkdir(parents=True, exist_ok=True)
    (paths.RUNS / f"{a.case}__{a.cond}__r{a.rep}__a{attempt}.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: summ[k] for k in ("review", "usd", "secs", "stop", "complete", "limited", "turns", "tool_calls", "error")}))


if __name__ == "__main__":
    main()
