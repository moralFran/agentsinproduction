# Experiment 07 · V8 · A-v09 · PR review workflows: criteria (written before the collection)

The protocol was written in the video script's protocol section:
- **Direction:** approved by Francisco on 23/11/2026.
- **Draft 3:** 29/11.
- **Frozen reading:** 29/11, after the smoke and before any review of the sample (`cases/sample.json`, field `frozen`).

This file records that protocol as run, translated, and every later change with its date. Dates are day/month, 2026.
"Before the key" means before `review/judge/key.json`, which maps blind ids to methods, was used to count anything.

## C1 · Question and comparisons (23/11; draft 3, 29/11)
- **Question:** which way of asking an agent to review a PR finds the real bug, which bugs it misses, how many
  unfounded claims it makes, and what it costs. Effectiveness first; cost and time after.
- **Draft 3 (29/11):** Plain replaces the earlier "D · Sequential". Francisco: "SIM melhor trocar pelo plain".
  - Plain is the floor: how most people ask today.
  - A × D was the finest difference, and expensive under the budget.
- **Comparisons for known-bug detection,** paired by case: A, B and C each against P; C against A; B against A.
  - P × A measures what the checklist and the evidence rule add to the plain request.
  - A × B measures what splitting the work adds. B also changes the number of samples and adds verification, so it
    isolates no single cause.
- **No fifth method.** If B beats A, "delegate vs focus" becomes a candidate for its own video.

## C2 · The four methods (29/11, with proposals 8–10 approved the same day: "Sim, concordo")
| Id | How it works |
|---|---|
| P · Plain | one agent; only "Review this pull request." plus the PR material |
| A · Generalist | one agent; the common checklist, evidence for every finding, a fixed report format |
| B · Specialists | four area agents in parallel → one verifier per finding (proposal 8: keeps it only if confirmed in the code) → a synthesis that merges duplicates and adds nothing |
| C · Ready-made skill | one agent following a published review skill as written (C5) |

- **Common checklist, in this order:**
  1. correctness and integration;
  2. security and data integrity;
  3. performance, concurrency and scalability;
  4. maintainability.
- **What every method receives** (proposal 9): the repository name, the PR's title and description as its author
  wrote them, and the diff.
- **Agents investigate.** Each one works in several turns with the tools; specialists see the whole PR and may report
  problems outside their area.
- **No minimum number of findings.** "No findings" is a valid review, scored by what it missed.
- **What gets scored:** the report the user receives. Findings dropped in B's synthesis are diagnostics only.

## C3 · Same means and limits (23/11–29/11)
- **Model:** `claude-opus-5-5` with adaptive thinking for every method and role. Francisco, 27/11: experiments use
  Opus 5.5.
- **Tools:**
  - **What every reviewer gets:** read-only tools in a copy of the PR's head with no `.git` and no history:
    `read_file`, `search`, `list_dir` and `view_diff`.
  - **What no reviewer can do:** run code, use the network, or write anything (draft 2, 23/11).
  - **What stays out of reach:** the fix, its test and the discussion that revealed the bug.
- **Limits per agent:** 16,000 output tokens per call, 40 turns, 60 tool calls; verifiers 8,000 / 15 / 20. At the tool
  limit, the agent gets one last turn without tools.
  - A stop by budget, by `max_tokens` or by refusal is recorded as incomplete, never as a clean review.
  - Reaching a limit is a recorded outcome, not a failure.
- **Same cap for every method:** the same cap per review, every stage included. Spending is not equalized: the cap is
  equal, and the spend may differ.
- **Where it runs:** on the Mac (Francisco, 29/11: "pode rodar tudo na minha máquina mesmo").
  - The collection is a Python harness with no shell.
  - Each answer-key proof runs in one Docker container per case, with no network after the dependencies are installed.
  - Third-party code is read by the reviewers and is never executed on the host.

## C4 · Cases and answer key (draft 2, 23/11; external review of the mining, 29/11)
**Bug cases.** Each is a PR that introduced a defect, paired with a later fix that cites it, with a regression test.
- **Sources** (Francisco, 29/11: "só pegar repos confiáveis"): established open-source projects, run by organizations
  or foundations, with open licenses and active maintainers.
- **Languages:** Python and Go.
- **Dates:** PRs merged after 2026-07-01, so recent; each PR's date is recorded.
- **What may never be created on third-party repositories:** a PR, a fork or a comment.

**Proof in three states** (`proof/prove.py`; external review of 29/11):
- **Base**, the commit before the PR plus the fix's tests: the test **passes**, or the tested code was born in the PR
  (recorded).
- **PR**, the PR's merge commit plus the fix's tests: it **fails for the expected reason**. The reason is a regex per
  case, in `proof/setup/`.
- **Fix**, the merge commit plus the fix's diff, with docs and changelog left out: it **passes**.

How the proof was run:
- **Repetitions:** timing and race tests were repeated a fixed number of times, fixed before running.
- **Adaptations:** every adaptation is recorded in the result.
- **Python dependencies:** resolved as of the day after the fix (`uv --exclude-newer`).

**Controls.** PRs with no known fix: no fix found months later. Since 01/12 the wording is "no known fix", never
"clean" (A8).

**Defect scope.** Only the defect the PR introduced counts. An old bug unrelated to the change is never a hit.

## C5 · The ready-made skill (criteria 29/11, before the choice)
**Selection rules:**
- public, free, and under a license that allows archiving its bytes;
- written as a code or PR review procedure;
- used as published, with only the input adapted;
- compatible with the same model, the read-only tools and the same cap;
- among the most used of its category on a recorded date.

**Choice:** `ponytail-review`, MIT, pinned at commit `2a1fe842d078cf66ec7f3e6096a8ca4279c2cad7`, with its bytes and
hash archived in `review/skills/ponytail-review/`. The reserve choice was the Codex review rubric. The Anthropic
`code-review` plugin mixes models and calls `gh`, so it could not run as shipped.

**What C measures:** C stands for the class "a ready-made skill". It is not an evaluation of that skill or a ranking of
skills.

## C6 · Block 2: "Or just turn on the bot" (29/11)
- **Codex** (Francisco: "codex vamos usar a opção do code review dele mesmo na cli aqui"):
  - **Command:** `codex review --base main` as shipped, with its built-in prompt and no extra instructions.
  - **Version and model:** codex-cli 0.172.0, his configured model and effort.
  - **Sandbox:** read-only, with no network.
  - **Scoring:** the same answer key and noise measure.
  - **Status:** descriptive, a separate track, because the model changes too.
- **Copilot is out** (Francisco will not subscribe). The video does not name it. It says the review bots built into
  GitHub or GitLab were not tested, and gives his view from use as an opinion, not a measurement.
- **Judge family:** with Codex in, the judge must come from neither OpenAI nor Anthropic.

## C7 · Judging and measures (draft 2, 23/11; judge fixed 29/11)
**The judge:** `gemini-4-hydrogen` on Vertex AI (Francisco, 29/11), at temperature 0, with JSON output. It works blind:
- report ids are shuffled with seed 20261130;
- the method key is kept out of its input;
- absolute paths are stripped.

It is only partly blind, because wording can reveal style.

**Stages, primary score first:**
1. **norm:** each report becomes a neutral list of claims, adding nothing.
2. **detect:** on bug cases, does the list contain the known defect? yes / partial / no. **Only "yes" counts.**
   "Partial" is reported apart.
3. **noise:** claims not matched to the known defect. All of them are judged on the 4 controls, and a fixed sample of
   K = 2 per review on bug cases, seeded. The classes are confirmed, refuted, inconclusive and maintenance; each vote
   is judged against the diff and the code around the cited location.

**Rules for the measures:**
- **Duplicates:** they are merged within a review, by cause. Five agents pointing at the same bug count as one hit.
- **Missing evidence:** a missing reproduction alone does not make a claim false.
- **Maintenance:** it is reported in its own column.
- **Francisco's check:** he checks a sample of the votes.

**Secondary measures:** cost per review (ledger), time, tool calls, and whether the review finished. They are read
after quality.

## C8 · Frozen reading (29/11, after the smoke, before any review of the sample)
- **Sample** (`cases/sample.json`, seed 20261129). Francisco, after the smoke: "US$ 60: 14 casos + 4 controles".
  - **14 bug cases:** the 20 proven, minus the 4 with a proof caveat, minus one of each correlated pair.
  - **4 controls:** 2 per language, closest in changed lines to the bug cases' median.
  - **One review per method per case.** Cases are in a seeded order; within a case, the four methods run as a block,
    in a seeded order.
- **Budget:**
  - **Total:** US$ 60 of model calls, smoke and judging included. It was US$ 25 in draft 3 and was raised by Francisco
    after the smoke.
  - **Per review:** US$ 6.
  - **Before a block starts:** the block's estimate must fit under the total minus the judging reserve. The reserve was
    US$ 3, raised to US$ 6 on 29/11 when the judge was chosen (ledger note).
- **Detection rule:** paired over the 14 bug cases. A difference is declared only when the exact two-sided sign test on
  the discordant pairs gives **p ≤ 0.10**; with 14 cases, for example, 5 to 0 or 7 to 1. Otherwise, "we didn't detect a
  difference on these PRs". Never "tie", "equal" or "can't say".
  - The five comparisons get no correction for multiple tests; the video says so as a limit.
- **Sentences written in advance for each outcome:**
  - **A method beats P:** "on these N changes, X caught more known bugs than just asking".
  - **No difference detected:** "We didn't detect a difference on these PRs.", then each method's counts, cost and
    noise.
  - **B beats A:** "delegate vs focus" becomes a candidate video.
- **Noise:** refuted + inconclusive per review, from the noise sample and from all control claims. The reading is
  descriptive: "noisier" only with **twice as many or more, and at least 2 more per review**. Maintenance is reported
  apart.
- **Codex:** reported with the same measures, descriptively. It enters none of the five comparisons.

## C9 · Smoke (29/11, cap US$ 10 approved: "Sim, teto US$ 10")
- **Case:** celery #9604, outside the sample (not proven, not scored).
- **Runs:** each method once, with the limits of C3.
- **Cost:** P US$ 0.139, A US$ 0.178, C US$ 0.159, B US$ 1.074, for US$ 1.549 in 91 calls (`review/smoke.md`).
- **Result:** all four found that case's bug, which sits in the diff itself.
- **What it set:** the sample size and the budget (C8).

## Amendments, with dates
**A1 · 29/11, first external review of the frozen harness.** The collection was stopped at once.
- **Unknown cost:** a cut stream or killed call keeps its worst case held as unreconciled until it is settled
  (`llm.py --reconcile`). Only HTTP 400/401/403/404/413/422 release it.
- **B incomplete, never "No findings":** B is incomplete if any specialist or verifier stopped by budget, was cut by
  `max_tokens`, or returned unreadable JSON.
- **The proof's count:** `prove.py` counts a state only with container exit 0 and every planned run.
- **Two bases corrected:** tailscale-21359 and django-22039 had the PR's own first commit as base. They were corrected
  to `16d19a7` and `31c3e4c`, and the snapshots and proofs were rebuilt.
- **Logs:** they keep full tool results.
- **Tool limit:** it is checked before each call.
- **Discarded reviews:** the 4 reviews of black-ctl-5430 made with the old harness were moved to
  `review/runs/discarded-29-11/` and are not data.

**A2 · 29/11, second external review.**
- **Codex isolated:**
  - its own `CODEX_HOME`, with memories off;
  - a read profile limited to the copy and the OS minimum, with no network;
  - none of the user's instructions loaded.

  The first Codex smoke had read a user memory file, and it is discarded (`review/codex-runs/discarded-29-11/`).
- **Attempts:** every attempt has its own id, folder and cost.
- **B's findings:** each specialist finding must have all six fields.
- **B's metrics:** they add every stage.
- **The judging reserve:** it is enforced on every non-judge call.

**A3 · 29/11, third external review.**
- **Attempt numbers:** the number is claimed with an atomic `.started` marker before anything runs. An interrupted
  attempt is never reused.
- **Reconcile:** `--reconcile` rejects a non-finite or negative amount.
- **Git config for Codex:** Codex runs with git's global and system config disabled.

**A4 · 29/11–01/12, the API account's usage limit.** After 22 reviews, the API account hit its monthly usage limit.
The 87 refused calls were HTTP 400 and not billed.
- **New stop label:** a refusal by the account is now its own stop, `account_refused`. It halts the collector and is
  not an attempt of the review.
- **Resumption:** the collection resumed on 01/12, when access returned.
- **One redo:** `grpc-go-9226/C` was redone once after an infrastructure error. The machine slept mid-call, and the
  call ended in a read timeout; its worst case is held.

**A5 · 01/12, judge fixes, before any result was opened.**
- **Per-send accounting:** every Gemini send is accounted on its own. Refused sends are released, unknown outcomes are
  held, and a 401 is retried once with a fresh token.
- **Complete answers only:** an answer counts only with `finishReason` STOP.
- **Thinking room:** the stages get room for thinking tokens, with one retry at twice the room when cut.
- **Final review:** attempts refused by the account are skipped when picking each review's final report.

**A6 · 01/12, wording of the "no difference" outcome, before any result was opened.** "Tie" becomes "We didn't
detect a difference on these PRs.": p above the threshold does not show the methods are equal. The rule did not change.

**A7 · 01/12, after unblinding: vote check and the reading of noise.**
- **Vote check:** a sample of 12 votes was drawn before unblinding (seed 20261201, `review/vote_sample.py`) and
  checked against the code (`review/judge/vote-audit.md`).
  - **Detection:** 1 disagreement, "no" vs "partial", which does not change the primary score.
  - **Noise:** 2 of the inconclusive votes were real defects that the judge had too little code to see. Its diff was
    cut at 15,000 characters, and it saw only the code near the first cited location.
- **Declared deviation:** "alarms = refuted + inconclusive" is reported as frozen. The video reads the difference
  between methods as volume (claims per review), with the judge's split and this limit stated. The frozen noise
  verdict, "no method noisier", does not change.
- **Audit of the inconclusive votes:** an external review recommended it. All 32 inconclusive noise votes were
  re-judged after unblinding (`review/audit_inconclusive.py`), with the same judge and rubric and expanded context.
  - **Context given:** the whole diff and every cited file.
  - **Cuts:** up to 120,000 characters per file and 300,000 per package, which cut 10 of the 32 packages.
  - **Records:** the original votes stay in `noise.json`; the audit is in `noise-audit.json`, labelled as
    post-unblinding.

**A8 · 01/12, controls.**
- **The Django defect:** the judge confirmed, and an external review reproduced, a real defect in the Django control
  `django-ctl-21754`. Searching `""` on an `IntegerField(choices=..., blank=True)` raises `ValueError`.
- **Wording:** controls are called "changes with no known fix", never "clean".
- **Our reproduction:** it ran in a container with no network (`review/repro/`).
