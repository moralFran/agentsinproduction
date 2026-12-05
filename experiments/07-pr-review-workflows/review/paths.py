"""Where a collection's outputs live (public copy, 05/12/2026, after the external review of the public copy).

This folder (review/) holds the ARCHIVED run of 29/11-01/12: runs/, codex-runs/, judge/, ledger.json and
ledger-calls.jsonl. The scripts that only read (analyze.py, counts.py, vote_sample.py) recompute the report from it by
default. A NEW collection writes to a clean directory of its own, named by V08_RUN_DIR and created with
`python3 review/llm.py --init --cap 60 --judge-reserve 6`, so it never mixes with the archive: before this change,
moving only ledger.json aside left the archived attempts, Codex results and cached judge votes in place, and collect.py
printed COLLECTION DONE with zero new reviews; a ledger created on the fly also lost the US$ 6 judging reserve.
"""
import os, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ARCHIVE = HERE
OUT = pathlib.Path(os.environ["V08_RUN_DIR"]).expanduser().resolve() if os.environ.get("V08_RUN_DIR") else ARCHIVE
RUNS, CODEX_RUNS, JUDGE = OUT / "runs", OUT / "codex-runs", OUT / "judge"
LEDGER, CALLS = OUT / "ledger.json", OUT / "ledger-calls.jsonl"


def require_new_run():
    """Called by every script that writes results (run.py, collect.py, codex_review.py, judge.py, audit_inconclusive.py)."""
    if OUT == ARCHIVE:
        raise SystemExit("review/ holds the archived run and is read-only for the scripts. For a new collection, pick a "
                         "clean directory: export V08_RUN_DIR=<dir> and run `python3 review/llm.py --init --cap 60 "
                         "--judge-reserve 6` first.")
    if not LEDGER.exists():
        raise SystemExit(f"no ledger in {OUT}: run `python3 review/llm.py --init --cap 60 --judge-reserve 6` with "
                         f"V08_RUN_DIR={OUT} first.")
