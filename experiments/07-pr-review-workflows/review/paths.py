"""Where a collection's outputs live (public copy, 05/12/2026, after the external review of the public copy).

This folder (review/) holds the ARCHIVED run of 29/11-01/12: runs/, codex-runs/, judge/, ledger.json and
ledger-calls.jsonl. The scripts that only read (analyze.py, counts.py, vote_sample.py) recompute the report from it by
default. A NEW collection writes to a clean directory of its own, named by V08_RUN_DIR and created with
`python3 review/llm.py --init --cap 60 --judge-reserve 6`, so it never mixes with the archive: before this change,
moving only ledger.json aside left the archived attempts, Codex results and cached judge votes in place, and collect.py
printed COLLECTION DONE with zero new reviews; a ledger created on the fly also lost the US$ 6 judging reserve.
"""
import json, os, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ARCHIVE = HERE
OUT = pathlib.Path(os.environ["V08_RUN_DIR"]).expanduser().resolve() if os.environ.get("V08_RUN_DIR") else ARCHIVE
RUNS, CODEX_RUNS, JUDGE = OUT / "runs", OUT / "codex-runs", OUT / "judge"
LEDGER, CALLS = OUT / "ledger.json", OUT / "ledger-calls.jsonl"


def review_state(case, cond):
    """Public copy (05/12/2026, third external review of the public copy): ONE rule for which attempt stands for a
    review, shared by collect.py (is it done?) and judge.py (what gets judged). It is the rule collect.py always used;
    the judge used to take the last attempt of any kind, so a first infrastructure failure or an account refusal could
    be judged while the collector still counted that review as missing.
      - an attempt the API account refused (usage limit, no credit) is not an attempt of the review;
      - the last attempt that is not an infrastructure failure is the result: ("done", its summary);
      - two infrastructure failures (claimed attempts, refusals not counted): the second stays as the result:
        ("infra", the last infrastructure failure's summary, or None if it wrote none);
      - anything else: ("pending", None); collect.py redoes it and judge.py refuses to start."""
    att = sorted(RUNS.glob(f"{case}__{cond}__r1__a*.json"), key=lambda p: int(p.stem.rsplit("__a", 1)[1]))
    res = {p.name.split(".")[0]: json.load(open(p)) for p in att}
    good = [r for r in res.values() if r.get("stop") not in ("infra_error", "account_refused")]
    if good:
        return "done", good[-1]
    started = [p for p in RUNS.glob(f"{case}__{cond}__r1__a*.started")
               if res.get(p.name.split(".")[0], {}).get("stop") != "account_refused"]
    if len(started) >= 2:
        infra = [r for r in res.values() if r.get("stop") == "infra_error"]
        return "infra", (infra[-1] if infra else None)
    return "pending", None


def require_new_run():
    """Called by every script that writes results (run.py, collect.py, codex_review.py, judge.py, audit_inconclusive.py)."""
    if OUT == ARCHIVE:
        raise SystemExit("review/ holds the archived run and is read-only for the scripts. For a new collection, pick a "
                         "clean directory: export V08_RUN_DIR=<dir> and run `python3 review/llm.py --init --cap 60 "
                         "--judge-reserve 6` first.")
    if not LEDGER.exists():
        raise SystemExit(f"no ledger in {OUT}: run `python3 review/llm.py --init --cap 60 --judge-reserve 6` with "
                         f"V08_RUN_DIR={OUT} first.")
