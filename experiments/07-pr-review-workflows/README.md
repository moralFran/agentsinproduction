# Experiment 07 · Four ways to ask an AI agent for a PR review: known bugs found, claims to check, cost

> Video: "Which AI PR Review Workflow Actually Catches Bugs?"
> TODO: add the video link here once it is public.

**The question.** You ask an AI agent to review a pull request. Which way of asking finds the bug that is really in
there, which bugs does it miss, how many claims does it leave you to check, and what does it cost? Four methods on the
same model, tools and spending limit per review, on 14 public changes that each shipped a bug someone fixed later with
a regression test, plus 4 changes with no known fix. Codex's own review command ran on the same changes as a separate
track. Results: [`results.md`](results.md). Rules written before the collection, and every later change with its date:
[`criteria.md`](criteria.md).

Names: this is **experiment 07** of the channel and the eighth video (production id `A-v09`, private folder
`v08-review`; "V8" in the notes and docstrings). The ids come from that numbering and were kept, because the recorded
files refer to them:
- **case ids:** `<repo>-<PR>` for a bug case, named after the PR that introduced the bug (`django-22039`);
  `<repo>-ctl-<PR>` for a control (`django-ctl-21754`); `smoke-celery-9604` for the smoke test, outside the sample;
- **methods:** `P` Plain, `A` Generalist, `B` Specialists, `C` Ready-made skill, `codex` for Codex's own review;
- **review ids:** `<case>/<method>/r<repetition>/a<attempt>`; each attempt has its own summary,
  `review/runs/<case>__<method>__r1__a<N>.json`, and a `.started` marker claimed before it runs;
- **blind ids:** `R01`…`R90` (one per final report) and `R##`#n (claim n of that report) in `review/judge/`.

## What is and is not in this folder
Here: the case mining and the frozen sample (`cases/`); the three-state proof of every bug case, with its per-case
settings, adapted tests and results (`proof/`); the review harness, the four methods' prompts, the pinned ready-made
skill with its MIT license, the Codex runner, the judge, the analysis and the offline tests (`review/`); every review's
summary and final report (`review/runs/`, `review/codex-runs/`); the judge's inputs and votes, the key that maps blind
ids to methods, the vote checks and the post-unblinding audit (`review/judge/`); the budget ledger and one line per
model call (`review/ledger.json`, `review/ledger-calls.jsonl`); the reproduction of the crash found in a Django control
(`review/repro/`); and the script that printed the terminal captures in the video (`capture/show_v8.py`).

Not here:
- **Third-party code:** the repository clones and the review snapshots (the PR's tree, diff, title and description).
  `review/snap.py` rebuilds them from GitHub at the SHAs in `cases/candidates.json`.
- **The work folder's raw logs.** That covers every message of every review (thinking and full tool results included),
  the proof's container logs and Codex's stdout/stderr. The `log` fields point to them under `$V08_WORK`. The final
  reports, the proof's log tails and the counts are in the JSON files here.
- **The video's script and production files.**

Working notes written during the run are in Portuguese and kept as written:
- `cases/candidates.md`;
- `proof/summary*.md`;
- `review/smoke.md`;
- `review/judge/results.md`, `vote-check.md` and `vote-audit.md`;
- `review/repro/README.md`.

`criteria.md` and `results.md` carry everything in English, with each number's source file.

## Setup
**Cases** (`cases/`, mined 29/11/2026 from the GitHub API, read-only):
- **Bug cases:** a pair "PR that introduced a defect → a later fix that cites it, with a regression test". The PR was
  merged after 2026-07-01, from 16 established Python and Go projects.
- **Proof** (`proof/prove.py`, Docker on a Mac): every bug case is proven in three states. Dependencies are installed
  with network, then the test runs with `--network none`.
  - **Base**, the commit before the PR plus the fix's tests: the test passes (or the tested code was born in the PR).
  - **PR**, the PR's merge commit plus the fix's tests: it fails for the expected reason.
  - **Fix**, the PR's merge commit plus the fix's diff: it passes.
- **Proof outcome:** 20 of 20 bug cases proven. Timing and race tests were repeated 3 to 20 times.
- **Sample** (`cases/sample.json`, frozen 29/11 before any review of it):
  - **14 bug cases:** the 20 minus the 4 whose proof has a recorded caveat, and minus one of each correlated pair.
  - **4 controls:** changes with no known fix, 2 per language.
  - **One review per method,** in a seeded order.

**The reviewers** (`review/`, all on `claude-opus-5-5` with adaptive thinking). Every reviewer gets:
- the same system prompt;
- the same PR material: the repository name, the PR's title and description as written by its author, and the diff;
- the same read-only tools inside a copy of the PR's head with no `.git` and no history: `read_file`, `search`
  (ripgrep), `list_dir`, `view_diff`. Nobody runs code.

Limits per agent: 16,000 output tokens per call, 40 turns, 60 tool calls (verifiers: 8,000 / 15 / 20). Cap: US$ 6 per
review, all stages included.

The four methods (`review/conditions.py`):
- **P · Plain:** one agent; the only instruction is "Review this pull request."
- **A · Generalist:** one agent with a four-area checklist (correctness and integration; security and data integrity;
  performance, concurrency and scalability; maintainability), evidence for every finding, and a fixed report format.
- **B · Specialists:** four agents in parallel, one per area. Then one verifier agent per reported finding, which keeps
  it only if it confirms it in the code. Then a synthesis call with no tools, which merges duplicates.
- **C · Ready-made skill:** one agent following [`ponytail-review`](review/skills/ponytail-review/SOURCE) as written.
  It is pinned at commit `2a1fe842`, MIT, with its SHA-256 in `SHA256SUMS`. Only the input is adapted: the PR comes
  inline and through `view_diff`.

**Codex's own review** (`review/codex_review.py`, block 2, descriptive only):
- **Command:** `codex review --base main`, as shipped, with no extra instructions. It ran in a fresh git repository
  per case: the base on `main`, the PR on branch `pr`, and the PR's title and description as the commit message.
- **Version and model:** codex-cli 0.172.0 with its configured model, `gpt-6-astra` at effort `xhigh`.
- **Isolation:** a separate `CODEX_HOME` holding only that config and a read-only permission profile (the copy and
  the OS minimum; network off), with memories off.
- **What it does not isolate:** the model changes too, so it does not separate workflow from model.
- **Cost:** none measured; it ran on a subscription, not the API.

**The judge** (`review/judge.py`): `gemini-4-hydrogen` on Vertex AI, a third company's model, blind to the method
(shuffled ids, absolute paths stripped). It works in three stages:
1. It turns each report into a neutral list of claims.
2. On bug cases, it decides whether that list contains the known defect: yes / partial / no. Only "yes" counts.
3. It judges claims as confirmed / refuted / inconclusive / maintenance, against the diff and the code around the
   cited location: all claims on the controls, and a seeded sample of 2 per review on bug cases.

Then:
- **Vote check:** a fixed sample of 12 votes, drawn before unblinding (`review/vote_sample.py`), was checked by hand
  (`review/judge/vote-audit.md`).
- **Audit:** after unblinding, the 32 "inconclusive" votes were re-judged with more context
  (`review/audit_inconclusive.py`). The original votes are kept.

**Budget:** US$ 60 of model calls for everything (smoke, reviews, judging), with a US$ 6 judging reserve.
`review/llm.py` holds each call's worst case before sending it:
- input is priced as a 5-minute cache write, and the output at `max_tokens`;
- a call that would pass the review's cap or the total is refused;
- a call cut off with an unknown cost stays held until it is reconciled.

## Reading the numbers
```
python3 review/analyze.py     # unblinds the votes, applies the frozen reading rule -> review/judge/results.{json,md}
python3 review/counts.py      # attempts, tool calls, Codex runs, judging totals, spend by stage
```
Both only read files of this folder. Rerunning `analyze.py` here rewrites `review/judge/results.*` byte for byte.

## Running it
Needs: Python 3.15 with `anthropic==2.14.0` (`requirements.txt`), git, `gh` (read-only GitHub API), ripgrep and Docker.
Block 2 needs the Codex CLI. The judge needs `gcloud`, with Vertex AI enabled on your project. The Anthropic key is
read from the macOS keychain (service `anthropic`, account `ANTHROPIC_API_KEY`). The judge's token comes from
`gcloud auth print-access-token`, and its project from `AIP_PROJECT`.
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt     # review/collect.py runs .venv/bin/python
export V08_EXP="$PWD" V08_WORK="$PWD/work"         # the proof settings use $V08_EXP; snapshots and logs go to $V08_WORK
python3 proof/prove.py django-22039                # three-state proof of one case, in Docker
python3 review/snap.py --all                       # the review snapshots, from GitHub
python3 review/run.py django-22039 P 1 --dry       # builds the snapshot and exercises the tools, no model call
python3 review/run.py django-22039 P 1 --cap 6     # one review
python3 review/collect.py                          # the frozen sample, one block of four methods per case
python3 review/codex_review.py --sample            # block 2
AIP_PROJECT=<your-gcp-project> python3 review/judge.py --stage all
```
`review/ledger.json` already holds this run (US$ 50.39 booked of the US$ 60 cap). Move it aside before a run of your
own, or the caps will refuse the calls.

**Offline tests** (no model call; temporary ledger and folders): `python3 review/test_harness.py`. It runs 17 checks,
printed as `ok` lines, for the problems found by the external reviews of 29/11 and 01/12, then prints `ALL OK`. All pass
on the public copy. It needs the
`smoke-celery-9604` snapshot (`python3 review/snap.py smoke-celery-9604`) and `anthropic` installed.

## Edits for the public copy
Code is as it ran except for these lines, each marked `public copy` where it is:
- **Work folder:** `review/snap.py`, `proof/prove.py` and `capture/show_v8.py` read `$V08_WORK` (default `./work`).
  The work folder was a fixed path on an external disk.
  - `review/judge.py` and `capture/show_v8.py` build their path-stripping pattern from it, and also strip the
    `$V08_WORK` placeholder below.
  - The snapshot docstring in `snap.py` says where snapshots live.
- **GCP project:** `review/llm.py` reads it from `AIP_PROJECT`; the project id was written in the code. It adds
  `import os` for that.
- **Script paths:**
  - `review/analyze.py`: its docstring pointed to the private protocol file and now points to `criteria.md`.
  - `capture/show_v8.py`: it lived in the production pipeline. It now finds this folder from its own path, and its
    docstring says so.
- **Data, absolute paths only:**
  - The private folder's path is now `$V08_EXP`: in the `cp`/`cat` adaptation commands of
    `proof/setup/{cibuildwheel-3017,sigstore-2355,virtualenv-3417,w3lib-291}.json`, and in the same commands as
    recorded in `proof/results/`. `prove.py` runs them with `sh -c`, so `$V08_EXP` must be set.
  - The work folder's path is now `$V08_WORK`: in the `log` fields of `review/runs/`, `review/codex-runs/` and
    `proof/results/`; in the file paths inside Codex's reports in `review/codex-runs/`; and in
    `proof/summary-go.md`.
  - No other byte of the data changed.
- **Added:** this README, `criteria.md`, `results.md`, `requirements.txt`, `.gitignore` and `review/counts.py`
  (read-only counts for `results.md`).
- **Left out:** the virtualenv, `__pycache__` and the ledger's lock file.
