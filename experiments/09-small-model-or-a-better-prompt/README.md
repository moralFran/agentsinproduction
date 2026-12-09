# Experiment 09 · Train a small model, or write a better prompt? Qwen3.5-9B with LoRA vs Claude Opus 5.5 on contract clauses

> Video: ["Should You Train a Small Model, or Just Write a Better Prompt?"](https://youtu.be/_qnXeDmS5aE) (Dec 9, 2026; production id `A-v11`).

**The question.** You ask a model for a contract clause with terms you already negotiated. Does a small open model,
trained by me for exactly this job, deliver a clause that is faithful to the request and well drafted more often than
Claude Opus 5.5? Five setups answered the same 40 requests, 3 times each:

| | Setup |
|---|---|
| A | Claude Opus 5.5, the request only |
| B | Opus 5.5 with a five-sentence rule as system prompt, a self-check and at most one revision |
| C | Qwen3.5-9B (4-bit, MLX, on a Mac), the request only |
| CR | the same Qwen with B's rule, one call |
| D | the same Qwen plus a LoRA adapter I trained, the request only |
| DR | follow-up: D's adapter given CR's exact prompt |

**Short answer** (details and limits in [`results.md`](results.md)):
- D was better than plain Opus on both scoreboards.
- On these requests, training showed no advantage over putting the rule in the prompt.
- Opus with the rule and the self-check had the highest observed rate. On the main scoreboard it was a practical tie
  with the small model that only got the rule (an unplanned check).

The rules, fixed before the data, with every later change and its date: [`criteria.md`](criteria.md) (translated from the
Portuguese design). Every tool and command, in order: [`TOOLS-AND-TRAINING.md`](TOOLS-AND-TRAINING.md).

Names: this is **experiment 09** of the channel (production id `A-v11`, private folder `v10-specialist`; "V10" in the
notes and docstrings). Ids kept from the run:
- **requests:** the paper's ids (`leg_*`, `hc_*`, `hr*_*`, `fin_*`) and `new_*` for the 16 I wrote;
- **answers:** `runs/eval/<setup>/<request>__r<k>.json` (k = 1..3), `runs/followup-dr/runs/DR/...` for DR;
- **judge records:** one JSON line per answer in `runs/eval-judged.jsonl` and `runs/followup-dr/judged.jsonl`;
- **blind ids:** random hex ids in `runs/blind/` (main reading and `supp/`) and `runs/followup-dr/blind/`; each
  `map.json` links them to answers and was hashed into the seal before the reading was opened;
- **Francisco's sheet:** `F01`…`F30` in `runs/francisco/`.

## What is and is not in this folder
Here:
- the 40 requests and their answer keys (`eval/`, `keys/`);
- the judge's planted controls (`controls/`) and the pilot (`pilot/`, `runs/pilot/`);
- the training data: generated requests, the Qwen's own answers, the filter's decisions, the train/validation split, the
  behaviour check (`train/`);
- the harness (`harness/`: API and local runners, the Codex judge, the blind reading, the verdict rule, offline tests)
  and the build scripts (`build/`);
- every answer, judge record, blind reading, seal and score, both scoreboards (`runs/`);
- the regrade of the paper's published Opus answers (`regrade/final.json`, `regrade/judged.jsonl`);
- the spend ledger and one line per model call (`ledger.json`, `ledger-calls.jsonl`), the frozen hashes
  (`FROZEN.json`, `TRAIN_FROZEN.json`, `runs/followup-dr/FROZEN.json`) and the numbered logs (`logs/`);
- an exploratory analysis added after the verdict, on which way each setup's changes pulled the clause (`analysis/`,
  results in section 9 of `results.md`).

Not here:
- **The model weights.** Base model: `mlx-community/Qwen3.5-9B-MLX-4bit` at the revision in `MODEL.json` (Apache 2.0,
  from `Qwen/Qwen3.5-9B`), with the sha256 of every file. The LoRA adapter (checkpoint 152, sha256 in
  `train/ADAPTER.json`) is not included; `build/lora_setup.py` and `train/sft/` rebuild it.
- **IntentBench itself** ([Writer/IntentBench](https://huggingface.co/datasets/Writer/IntentBench), MIT, revision in
  `FROZEN.json`). 24 of the 40 requests and the paper's labels come from it; the paper's published Opus answers
  (`regrade/opus_turn1.jsonl`) are rebuilt from it with `build/extract_opus_turn1.py`.
- **The dated working notes and the request-review notes,** written in Portuguese. `results.md` and
  `TOOLS-AND-TRAINING.md` carry their content, including every correction.
- **The video's script and production files.**

## Reading the numbers
- **Main measure:** an answer counts when it is faithful (every requested term exact, nothing in the clause that changes
  it) and meets all four drafting criteria. Definitions in `criteria.md` §6.
- **Two scoreboards:** "Codex judge only", and "Codex judge, corrected by the blind Opus re-reading". The second is the
  main one by design. Where they fall in different verdict categories, `results.md` says so in the main text.
- **Verdict rule** (`criteria.md` §7): unit = request; 95% bootstrap interval and exact sign test; "X better" needs a mean
  of at least 15 points, the interval above 0 and p < 0.05; "practical tie" needs the whole interval within ±15.
- **Unplanned checks** (B vs CR, CR vs C) were computed after the final scores with the same rule and are reported apart.

## Running it
Two Python environments, as in the run:
- API, judge and scoring: Python 3.15 with `anthropic==2.14.0` (`requirements.txt`). The Anthropic key is read from the
  macOS keychain (service `anthropic`, account `ANTHROPIC_API_KEY`). The judge is the Codex CLI (DR ran on codex-cli
  0.172.0), with its own login, which is never copied here.
- Local model and training: Python 3.13 with `mlx-lm==0.32.2` and `mlx==0.32.5` (`requirements-mlx.txt`) on Apple
  silicon. Put the weights anywhere and set `path` in `MODEL.json`, `train/ADAPTER.json` and `train/lora.yaml`
  (they say `<ssd>/...` here).

```
python3 -I harness/test_pipeline_dryrun.py                     # offline checks, no model call (also test_*.py)
.venv/bin/python -I harness/judge.py controls                  # gate P1: the judge on the 30 planted controls
.venv/bin/python -I harness/run_api.py eval A 3                # plain Opus; B the same way
.venv-mlx/bin/python -I harness/run_local.py eval CR 3         # C, CR and D (D checks the adapter's hash first)
.venv/bin/python -I harness/judge.py eval                      # all 600 answers, one fresh Codex session each
python3 -I harness/blind_reading.py make                       # blind packet + sealed key; then split/checkpart/merge/seal
python3 -I harness/blind_reading.py score                      # both scoreboards -> runs/blind/scores.json
```
`harness/followup_dr.py` runs the DR follow-up the same way (gen, judge, make, seal, score). Running these writes into
`runs/`; use a copy of the folder for a new collection, so the archived run stays as it is.

**Offline tests** (no model call): `test_pipeline_dryrun.py`, `test_judge_message.py`, `test_run_api_isolation.py`,
`test_run_local_isolation.py`, `test_run_api_b.py`, `test_llm_retries.py` and `test_judge_service.py` pass on this public copy;
`test_budget.py` runs under `pytest`. `test_followup_dr.py` needs the trained adapter, because the runner checks the
adapter's hash before any D or DR answer.

## Edits for the public copy
- **Local paths and one cloud project id** were replaced with placeholders: `<experiment>` (this folder), `<ssd>` (the
  external disk with the weights and adapters), `<venv-mlx>` and `<home>` (local folders), and `<gcp-project>` (in
  `harness/llm.py`, a Vertex code path this experiment never called). 253 files changed, almost all of them the `path`
  field of D's and DR's answer records and the logs. No other byte of the data changed.
- **Frozen hashes:** five of the hashed files carry a placeholder now, so their sha256 no longer matches the one recorded
  before the run: `MODEL.json`, `train/ADAPTER.json`, `train/lora.yaml` and `build/lora_setup.py` (in
  `TRAIN_FROZEN.json`), and `harness/llm.py` (in `runs/followup-dr/FROZEN.json`). The recorded hashes are those of the
  files as they ran.
- **One test line:** `harness/test_run_api_isolation.py` reads B's three texts from the appendix of `criteria.md` (copied
  verbatim from the Portuguese design) instead of `DESENHO.md`; it is marked `public copy`.
- **Added:** this README, `criteria.md` (the translated design), `requirements.txt` and `requirements-mlx.txt`.
- **Left out:** the virtualenvs, `__pycache__`, the ledger's lock file, `third_party/` and the files named above.

**Behaviour changes for future runs** (09/12/2026, after an external review of this public copy; the archived run was
made before them, and no archived Opus answer was affected: all 240 ended `end_turn`, and the ledger's one error line
is an import failure before any request existed, `logs/16-eval-api-wrong-python.log`):
- **One reservation per send.** `harness/llm.py` created the Anthropic client with `max_retries=4`, so the SDK could
  resend a failed request inside one budget reservation. The client now has `max_retries=0`; `call()` resends a
  retryable failure itself (408, 409, 429, 5xx, a dropped connection, a timeout), up to 4 sends, each with its own
  reservation and ledger line. Offline check: `harness/test_llm_retries.py`.
- **Cut answers are not accepted silently.** `harness/run_api.py` asked again only when an answer was under 40
  characters, so a long answer cut by `max_tokens` could pass, and a self-check counted as readable if its JSON parsed.
  Now an empty or cut draft or revision is asked once more and, if cut again, is kept and reported as cut (the record's
  `final_stop` and `check_status` say so); a cut draft gets no self-check; a self-check that did not end `end_turn` is
  unreadable. Offline check: cases 7–10 of `harness/test_run_api_b.py` (case 3 now expects the retry).
- `harness/llm.py` and `harness/run_api.py` therefore differ from the versions that ran (commit `e3bbe72` of this
  repo, with the placeholders); a new collection re-freezes its own hashes.
