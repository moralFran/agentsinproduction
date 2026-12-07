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

The working notes written by hand during the run were in Portuguese and are translated into English for this copy
(05/12/2026): `cases/candidates.md`, `proof/summary*.md`, `review/smoke.md`, `review/judge/vote-audit.md` and
`review/repro/README.md`. One count was corrected in the translation: `proof/summary-python.md` said "11 of 11" above
its own 12-row table. Two files stay in Portuguese because scripts generate them: `review/judge/results.md`
(`analyze.py`) and `review/judge/vote-check.md` (`vote_sample.py`); translating them would mean changing the scripts'
text, and rerunning the scripts here rewrites both byte for byte.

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
  the OS minimum; network off for its commands), with memories off. The profile did not cover the ChatGPT account's
  GitHub connector: see "Could a reviewer see the fix?" below.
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

### Could a reviewer see the fix?
No reviewer had the fix in its copy, and the logs show none went looking for it. Checked on 07/12/2026, after the run,
on the session logs kept in the work folder (they stay out of this copy: local paths and account details):
- **The copy:** `git archive` of the PR's merge commit, so no `.git`, no history and no remote. The fix was merged later,
  so it is not in the files. Codex's repository holds two commits (the base and the PR) and no remote.
- **Claude's four methods:** four tools, all inside the copy (`review/tools.py`); no web search, no web fetch, no shell.
  The 132 reviewer transcripts (scored, smoke and discarded attempts) hold 1,353 tool calls: `read_file` 830,
  `search` 514, `list_dir` 5, `view_diff` 4. None is a server tool.
- **Codex:** the permission profile turned the network off for the commands it ran, and its 19 session logs show no web
  search and no network attempt. **The profile did not cover the GitHub connector of the ChatGPT account Codex was
  logged into** (`codex_apps`, with tools such as `github_fetch_file`). Those calls run on OpenAI's side, outside the
  sandbox, and the tools were listed in every session. Codex used them once, in `tailscale-21359`: two files of a
  dependency, `golang/net` at `v0.59.0` (`internal/socks/socks.go`, `proxy/socks5.go`). Not Tailscale's repository,
  and not the fix; its verdict on that case was "no". So the fix stayed unseen because of what Codex did, not because
  the isolation blocked it.
- **Training data:** the PRs in the sample were merged from 13/07/2026 on, and their fixes from 29/07/2026 to
  20/11/2026. Claude Opus 5.5's training data ends in June 2026 and gpt-6-astra's on 30/04/2026 (the providers' model
  pages), so neither model can have seen a PR or its fix in training.

## Reading the numbers
```
python3 review/analyze.py     # unblinds the votes, applies the frozen reading rule -> review/judge/results.{json,md}
python3 review/counts.py      # attempts, tool calls, Codex runs, judging totals, spend by stage
```
Both only read files of this folder. Rerunning `analyze.py` here rewrites `review/judge/results.*` byte for byte.
`review/` holds the archived run; these two commands read it by default. With `V08_RUN_DIR` set, they read that run
instead.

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
export V08_RUN_DIR="$PWD/runs/2026-12-new"         # a NEW, clean directory for this collection's outputs
python3 review/llm.py --init --cap 60 --judge-reserve 6   # its ledger, with the cap and the judging reserve explicit
python3 review/run.py django-22039 P 1 --cap 6     # one review
python3 review/collect.py                          # the frozen sample, one block of four methods per case
python3 review/codex_review.py --sample            # block 2
AIP_PROJECT=<your-gcp-project> python3 review/judge.py --stage all
```
`review/` holds the archived run (`runs/`, `codex-runs/`, `judge/`, `ledger.json` with US$ 50.39 booked of the US$ 60
cap). Every script that writes results (`run.py` without `--dry`, `collect.py`, `codex_review.py`, `judge.py`,
`audit_inconclusive.py`) refuses to run there, and refuses a `V08_RUN_DIR` whose ledger was not created with
`llm.py --init`. `--init` refuses a directory that already has results. So a new collection never mixes with the
archive. Before this was in place, moving only `ledger.json` aside left the archived attempts, Codex results and cached
judge votes in place: `collect.py` printed COLLECTION DONE with zero new reviews, and the new ledger had no judging
reserve.

**Offline tests** (no model call; temporary ledger and folders): `python3 review/test_harness.py`. It runs 28 checks,
printed as `ok` lines, for the problems found by the external reviews of 29/11 and 01/12 and the reviews of the
public copy (05/12, checks 8a-8h and 9a-9c), then prints `ALL OK`. All pass on the public copy. It needs the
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
- **Translated:** the hand-written working notes (see "What is and is not in this folder").

**Behaviour changes for future runs** (05/12/2026, after an external review of this public copy; the archived run was
made before them, and rerunning `analyze.py`, `vote_sample.py` and `counts.py` on it gives the same files and numbers;
offline checks 8a-8d in `review/test_harness.py`):
- **Reads inside the PR's copy only.** `review/judge.py` (`excerpt`) and `review/audit_inconclusive.py` (`resolve`,
  `context`) read files named by the reviewer's claims, and what they read goes into the judge's prompt. They now go
  through `tools.inside()`, the same rule as the reviewer's own tools: the path is resolved after following symlinks
  and must stay inside the snapshot; otherwise nothing is read. In this collection, all 187 noise votes and the 61 file
  references of the audit resolved inside their copies (checked by the reviewer of the public copy).
- **One reservation per send.** `review/llm.py` builds the Anthropic client with `max_retries=0` (it was 4). With the
  SDK's own retries, one reservation could cover two sends: a 500 followed by a 401 on the retry released the whole
  reservation, and the first send's unknown cost was lost. A failed review is still redone once by `collect.py`.
- **A clean directory per collection.** New `review/paths.py`: outputs go to `V08_RUN_DIR`; `review/` is the archive.
  `llm.py --init --cap --judge-reserve` is the only way to create a ledger, and a missing ledger is an error (it used to
  be created on the fly with no judging reserve). `collect.py` takes the reserve from the ledger; its fallback of
  US$ 3 is gone.

Second review of the public copy (05/12/2026), same terms (checks 8e-8g; the blind key and reports rebuilt from the
archived attempts are identical, byte for byte, to `review/judge/key.json` and `reports.json`):
- **The blind key is frozen once judging starts** (`review/judge.py`, `blind`). The votes are cached by blind id, and
  `blind` reshuffled the ids whenever it ran: adding a review moved existing ids to other PRs, which kept their old
  votes. Now rerunning `blind` with the same reviews changes nothing; with a changed set or content after any vote
  exists it refuses (judge again in a new `V08_RUN_DIR`). It also refuses an incomplete set (each case needs P, A, B,
  C and Codex) and an empty one.
- **COLLECTION DONE only with every review** (`review/collect.py`). A pass where every run failed ended with COLLECTION
  DONE and exit 0. Now it checks every review of the sample at the end: `INCOMPLETE` with the count and exit 1 while any
  has no result; exit 4 when some ended as two infrastructure failures (the frozen rule keeps the second as the
  result).
- **The archived ledger is read-only** (`review/llm.py`). `--reconcile` without `V08_RUN_DIR` changed
  `review/ledger.json` (it settled the 8 held calls, US$ 3.56). Any write to the archived ledger now raises; `--status`,
  `spent()` and `held()` only read.

Third review of the public copy (05/12/2026), same terms (check 8h; on the archived run the same 72 attempts are picked,
and `analyze.py`, `counts.py` and `blind` give the same files and output):
- **One attempt rule for the collector and the judge** (`review/paths.py`, `review_state`, used by `collect.py`,
  `judge.py`, `analyze.py` and `counts.py`). The judge took the last attempt of any kind when none was good, so a first
  infrastructure failure, or an account refusal (which the protocol excludes), could be judged while the collector
  still counted the review as missing. Now, for both: an account refusal is not an attempt; a first infrastructure
  failure is pending (the collector redoes it, the judge refuses to start); after a second one, that failure is the
  result.

Review of the public copy and the video cut (05/12/2026), same terms (checks 9a-9c; `prove.py --check` on the archived
logs: all 20 proofs still pass, every PR repetition failed with the expected reason; the judge's archived votes all fit
the new schemas):
- **A PR state is fail-expected only when every repetition fails, each with the expected reason** (`proof/prove.py`,
  `repetitions`, `pr_verdict`, `proven`). It used to need one failing repetition and the reason anywhere in the log.
  Failing in some repetitions, each for the expected reason, is now `fail-intermittent`, recorded and never proven.
  Each repetition's stderr now stays in its own part of the log (`2>&1` inside the loop), and the result records
  every repetition. `--check` reads the logs under `$V08_WORK`.
  - `proof/setup/connect-go-1053.json`: the recorded pattern started at a `--- FAIL:` summary line, which go test
    prints after the assertion, so in the 20-repetition log each match ran into the next repetition and no repetition
    matched on its own. The same two parts, in the order go test prints them, match each of the 20 repetitions of the
    archived PR log and neither the base nor the fix log. The recorded pattern is kept as `expect_fail_recorded`.
- **The judge's answers are checked against each stage's schema** (`review/judge.py`, `check_norm`, `check_detect`,
  `check_noise`, also used by `audit_inconclusive.py`). norm needs a `claims` list of objects; detect a verdict in
  yes/partial/no with integer claim ids in range (empty only with "no"); noise a verdict in its four values. A valid
  JSON without `claims` used to become an empty list, and a verdict was stored without a check. An answer that breaks
  the schema or is not JSON gets one retry with the same prompt, then the stage stops with the error.
- **The block estimate survives a restart** (`review/collect.py`, `finished_blocks`). The cost of each finished block
  is rebuilt from the ledger, so the next block's estimate uses the largest finished block across runs of
  `collect.py` (it restarted from the US$ 4 floor; in the archived run the largest block cost US$ 3.82, under it).

Check of the archived logs on whether a reviewer could see the fix (07/12/2026; see "Could a reviewer see the fix?"):
- **Codex without the account's connectors** (`review/codex_review.py`). It adds `--disable apps` to `codex review`
  (codex-cli 0.172.0 has `apps` on by default), and `connector_calls()` lists any connector call in the run's session
  log; the list goes into the summary as `connector_calls`, with a warning. On the archived logs it finds the two calls
  of `tailscale-21359` and none in the other 18 sessions. Not yet exercised on a new collection.
