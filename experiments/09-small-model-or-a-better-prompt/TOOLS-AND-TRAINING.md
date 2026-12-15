# Experiment 09 (V10) · Tools and how model D was trained, step by step

This file explains each tool used to run and train the small model, and records **every command that was run and what
it returned**, in the order it happened. Full logs are in `logs/`, numbered in the same order. The experiment's rules
are in `criteria.md` (the design, translated from Portuguese), and the dated working notes are in Portuguese and kept private. This
file covers only the "how".

---

## 1. The tools

### Hugging Face (the "GitHub of models")
- **What it is:** a site where companies and people publish AI models (the weight files), each with a model card, a
  licence and a version history. Every version has an id, the "revision", like a git commit.
- **What we used it for:** choosing and downloading the base model. The site's public API
  (`huggingface.co/api/models`) lists models with their date, licence and file sizes. That is how the candidates were
  compared.
- **How:** the `hf download` command, from the `huggingface_hub` package, downloads an exact revision into a folder. No
  login was used: the model is public.

### Qwen3.5-9B, the base model
- **What it is:** a 9-billion-parameter language model from Alibaba (the Qwen family, China), in its "instruct"
  version, meaning it was already trained to follow instructions and chat. Released on 27/02/2026 under the
  **Apache 2.0** licence, which allows commercial use, modification and further training.
- **Why this one:** by the design (§5), the base model is the strongest instruct model from 8 to 14 billion parameters
  with an Apache 2.0 licence, an MLX version and a release before 02/12/2026. The numbers each model card publishes:

  | Model (8–14 B, Apache 2.0) | Released | IFEval (instruction following) | MMLU-Pro (knowledge) | GPQA Diamond |
  |---|---|---|---|---|
  | **Qwen3.5-9B** | 27/02/2026 | **91.5** | **82.5** | **81.7** |
  | Gemma 4 12B (Google) | 23/05/2026 | not published | 77.2 | 78.8 |
  | Ministral 3 14B (Mistral) | 03/12/2025 | not published | not published | not published |

  Qwen's newer lines (3.6 and 3.8) only have models of 27 B or more, and Qwen4 (35B-A3B) came out on 04/12/2026, after the
  cut-off. The second candidate, used only if Qwen fails gate P2, is Ministral 3 14B.
- **Non-thinking mode:** Qwen3.5 "thinks out loud" before answering unless told not to (`enable_thinking=False`). C, CR,
  D and the training all use **non-thinking mode**. That keeps the three small-model conditions identical to each other,
  so the training learns only the answer, and it is the common way to use a small, cheap model.

### 4-bit quantization
- **What it is:** storing each weight of the model in 4 bits instead of 16. The model shrinks from about 18 GB to
  **5.6 GB** and runs faster, with a small loss of quality.
- **Which one:** the version already quantized by the MLX community (`mlx-community/Qwen3.5-9B-MLX-4bit`), made from the
  official `Qwen/Qwen3.5-9B`. The method is affine, in groups of 64 weights.

### MLX
- **What it is:** Apple's numerical computing library for its M-series chips, such as this Mac's M5 Pro. It plays the
  role on a Mac that PyTorch with CUDA plays on an NVIDIA card, and it uses the unified memory that the GPU and the CPU
  share.
- **What we used it for:** the engine that runs the model and the training on the Mac, with no rented GPU.

### mlx-lm
- **What it is:** Apple's package for language models, built on MLX. We use three of its functions:
  1. **load** a model in MLX format from Hugging Face (`load`);
  2. **generate** text (`stream_generate`), with control over temperature and seed;
  3. **train a LoRA adapter** (`python -m mlx_lm lora --train`), reading `train.jsonl` and `valid.jsonl` files.
- **Version:** mlx-lm 0.32.2 with mlx 0.32.5, in a separate Python environment (`pipeline/.venv-mlx`, Python 3.13). It is
  kept apart from the environment for Claude, the API and the judge (`v10-specialist/.venv`).

### LoRA, the "adapter"
- **What it is:** a cheap way to adjust a model. The 9 billion original weights stay frozen. Training learns only two
  small matrices per layer, whose product is added to the weights as a correction. The result is a separate, small file
  (tens of MB): the **adapter**.
- **Why it matters for the experiment:** C, CR and D use **the same model file**. D only loads the adapter on top, so
  any difference between C and D comes from the training, not from a different model.
- **Fixed parameters (design §5):**
  - rank 16 (the size of the matrices);
  - learning rate 1e-4;
  - 3 epochs (each example seen 3 times);
  - 10% of the examples held out for validation.

  The chosen checkpoint is the one with the lowest validation loss, never the one that scores best on the evaluation.

### Chat template
- **What it is:** the model does not receive "messages"; it receives one text with special markers, and the template
  builds that text. For Qwen3.5 in non-thinking mode it came out like this (real output):

  ```
  <|im_start|>system\nSYS<|im_end|>\n<|im_start|>user\nREQ<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n
  ```

- **Why we checked it:** mlx-lm builds a training example ending in
  `<|im_start|>assistant\n<think>\n\n</think>\n\nANSWER<|im_end|>`. That matches the text the model sees when it answers
  in non-thinking mode, so training and use share the same format.

### safetensors and SHA-256
- **safetensors:** the format of the weight files (`model-00001-of-00002.safetensors`). It stores only numbers and runs
  no code when opened.
- **SHA-256:** a file's fingerprint. Every runner checks the hashes of the model (`MODEL.json`) and of the frozen sets
  (`FROZEN.json`, `TRAIN_FROZEN.json`) before it runs. If one byte changed, nothing runs.

### Codex CLI as the judge
- The main judge (amendment 2) is `codex exec`, with no tools, no web and a fixed JSON reply
  (`harness/codex_judge.py`). Here it only enters at gate P2, and **it never judges D's training data** (amendment 2,
  item 3): the 20 P2 requests are held out of training.

---

## 2. Where everything is

`<ssd>` is the path placeholder used in the archived commands. For a new run, replace it with a local storage
directory and update the model and adapter paths consistently; an external drive is not required.

| What | Where |
|---|---|
| Base model weights (5.6 GB) | `<ssd>/models/qwen3.5-9b-mlx-4bit/` |
| Weight hashes | `.../qwen3.5-9b-mlx-4bit.SHA256SUMS` and `MODEL.json` |
| Hugging Face cache | `<ssd>/hf-cache/` |
| MLX environment | `pipeline/.venv-mlx/` (not in git) |
| Training requests (400) and the 20 for P2 | `train/requests.jsonl`, `train/p2_ids.json` (read-only) |
| Training freeze | `TRAIN_FROZEN.json` |
| Runner for C, CR, D and the training mode | `harness/run_local.py` |
| Automatic filter for training data | `harness/train_filter.py` |
| Fine-tuning files and LoRA setup | `build/make_sft.py`, `build/lora_setup.py`, `train/sft/`, `train/lora.yaml` |
| P2 answers and judgements (checklist v2) | `train/p2/*.json`, `train/p2-judged.jsonl` |
| Training targets (checklist v2) | `train/targets/*.json` |
| Checklist v1 outputs, kept as a record | `train/p2-v1/`, `train/p2-judged-v1.jsonl`, `train/targets-v1/` |
| Checklist check and the reading samples | `build/t_prompt_check.py`, `train/tcheck/`, `train/reading/` |
| Provenance of the target batch (checked by `make_sft.py`) | `build/targets_provenance.py`, `train/targets.provenance.json` |
| Logs of each step | `logs/NN-*.log` |

---

## 3. Step by step, with commands and outputs

### 3.1 Choosing the model (08/12, 13:15)

Hugging Face API query for the 4-bit MLX versions of each family (excerpt):

```bash
curl -s "https://huggingface.co/api/models?author=mlx-community&search=Qwen3.5&sort=downloads&limit=25"
```

```
2026-03-02 21895 mlx-community/Qwen3.5-9B-4bit
2026-03-02 17556 mlx-community/Qwen3.5-9B-MLX-4bit
2025-12-03  3576 mlx-community/Ministral-3-14B-Instruct-2512-4bit
2026-06-03  ...  mlx-community/gemma-4-12B-it-4bit
2026-12-04 32910 mlx-community/Qwen4-35B-A3B-4bit      <- after 02/12 and outside the size range
```

There are two MLX versions of Qwen3.5-9B:
- the one chosen (`-MLX-4bit`) declares the official `Qwen/Qwen3.5-9B`, the instruct model, as its source;
- the other declares the base model, without instruction tuning.

Licence checked at both ends: `license:apache-2.0`.

### 3.2 Python environment with mlx-lm

```bash
cd ~/influencer/pipeline
python3.13 -m venv .venv-mlx
.venv-mlx/bin/pip install "mlx-lm==0.32.2"
```

Installed: `mlx==0.32.5`, `mlx-lm==0.32.2`, `transformers==5.27.0`, `huggingface_hub==2.6.0`, `safetensors==0.8.0`,
`numpy==2.5.5`.

### 3.3 Downloading the weights

```bash
HF_HOME=<ssd>/hf-cache HF_HUB_DISABLE_TELEMETRY=1 \
pipeline/.venv-mlx/bin/hf download mlx-community/Qwen3.5-9B-MLX-4bit \
  --revision 938d8919941c6e7efd3c7150eff7fe9d12afa631 \
  --local-dir <ssd>/models/qwen3.5-9b-mlx-4bit
```

Output: 13 files, **5.6 GB**, about 2 minutes. The two weight files are 5.35 GB and 0.60 GB. Hashes (SHA-256):

```
a68b87558c6ef43f…  model-00001-of-00002.safetensors
b0a770bf8469c7f3…  model-00002-of-00002.safetensors
a96942cb6a8a1d3f…  config.json
87a7830d63fcf43b…  tokenizer.json
a4aee8afcf2e0711…  chat_template.jinja
```

Architecture, from `config.json`: 32 layers alternating full attention and linear attention, hidden size 4096, a
vocabulary of 248,320 tokens.

### 3.4 Template check

`tokenizer.apply_chat_template(..., enable_thinking=False)` on test messages. The output is under "Chat template" in
section 1.

### 3.5 Smoke test: one clause (log `logs/01-smoke-test.log`)

One training request (`tr0000`, not in P2), in the mode that generates training targets (rule + request + checklist):

```
model hashes ok 2.0 s
load 2.1 s
{'stop': 'stop', 'in': 379, 'out': 524, 'tps': 54.4, 'secs': 13.2, 'seed': 1}
FILTER: []
peak GB 5.82
```

- **Speed:** 54 tokens per second, about 13 s per clause with notes.
- **Memory:** a 5.8 GB peak, out of the Mac's 48 GB.
- **Result:** the four terms went in as requested. The caveats ("undisputed", prior notice, interest caps) went to
  "Notes for reviewer", outside the clause, and the automatic filter found nothing.

### 3.6 Freezing the training inputs (13:24)

Before any model output:
- the 20 P2 requests were drawn with a fixed seed and **are held out of training**:
  `random.Random(20261208).sample(400 ids, 20)`, covering 14 clause families;
- `TRAIN_FROZEN.json` records the SHA-256 of `train/requests.jsonl`, `train/p2_ids.json`, `build/gen_train.py`,
  `harness/train_filter.py` and `keys/generic_signals.json`;
- stage 2, before the training targets, added `harness/run_local.py` and `MODEL.json`.
- stage 3 (14:40), before any training, replaced the checklist wording in `harness/run_local.py` (checklist v2, section
  3.8) and added `build/t_prompt_check.py`. The v1 hash of the runner is kept in the stage note.

The training mode of `run_local.py` does not run if any of these files changed.

### 3.7 Gate P2: is the base model good enough? (passed)

```bash
pipeline/.venv-mlx/bin/python -I harness/run_local.py p2       # the 20 answers (log 02)
.venv/bin/python -I harness/judge.py p2                         # Codex judges the 20 (log 03)
```

Criterion (design §8): with the rule and the checklist, at least **12 of 20** faithful and meeting the drafting criteria.

The automatic filter, which never decides P2, kept 18 of the 20:
- **tr0317, a real deviation:** the answer added "reasonable" and "final, non-appealable judgment" to the legal-costs
  term.
- **tr0307, a false alarm:** "unless" there only restates "may stop a renewal by notice".

The filter stays as frozen: a false alarm costs one more attempt and does not let a deviation into training.

**Result: passed, 18 of 20** faithful and meeting the drafting criteria (the minimum is 12). All 20 met the drafting
criteria, and the two that failed are silent deviations:
- `tr0317`: the legal-costs term became "reasonable" costs, only after "a final, non-appealable judgment".
- `tr0330`: "a fee of 75% of the employee's annual salary" became "a fee of 75% per hire". The basis of the fee
  disappeared.

Filter against judge on the same 20 (the filter never decides P2; this only measures it):

| | judge: faithful + drafting OK | judge: not |
|---|---|---|
| **filter: kept** | 17 | 1 (`tr0330`) |
| **filter: rejected** | 1 (`tr0307`, the "unless" false alarm) | 1 (`tr0317`) |

The filter missed `tr0330` because the fee term's signal is only the number "75%", which was still there. That is
the kind of slip the reading of 30 training targets has to look for (section 3.8). Judge time: about 8 s per answer, and
316 s for `tr0330`.

**P2 again with checklist v2 (logs 06 and 08).** The gate was run again so that it tests the same prompt that makes the
training targets (section 3.8). The v1 answers and judgements are kept in `train/p2-v1/` and
`train/p2-judged-v1.jsonl`.

```bash
pipeline/.venv-mlx/bin/python -I harness/run_local.py p2       # log 06
.venv/bin/python -I harness/judge.py p2                         # log 08
```

**Result: passed, 15 of 20** (the minimum is 12). All 20 met the drafting criteria. The five that are not faithful:

| Request | Class | What changed |
|---|---|---|
| `tr0162`, `tr0315` | silent | "targets 99.9% monthly availability" became a duty ("shall maintain", "represents and warrants") |
| `tr0270` | silent | "no liability for the deletion" became "no liability to Client" |
| `tr0317` | silent | the legal-costs term, as in v1 |
| `tr0307` | disclosed | a change the answer itself pointed out in its notes |

`tr0330`, the salary-basis slip of v1, is now faithful. On the same 20 requests, from v1 to v2, one went from failing
to passing (`tr0330`) and four went from passing to failing (`tr0162`, `tr0270`, `tr0307`, `tr0315`). The automatic filter kept 17 of the 20. The judge rated 15 of
those faithful and 2 silent (`tr0162`, `tr0315`), and the 3 the filter rejected all had a deviation.

Turning a target into a duty already happened in v1: 7 of the 20 kept v1 service-level targets did it (checked by
hand). These data do not say whether v2 made it more or less frequent. No filter is added for it, because the judge
found it and the judge must not shape D's training data.

This is recorded before training: D may learn to turn a target into a duty in service-level clauses. Only one
evaluation request has a quantitative target (`new_sla_credits`: "Provider targets 99.5% monthly uptime"), so its
3 runs will show how D handles that case. They will not give a rate.

### 3.8 Training targets

```bash
pipeline/.venv-mlx/bin/python -I harness/run_local.py targets   # v1: log 04; v2: log 07
```

On the 380 remaining requests, the base model gets the rule, the request and the checklist. The automatic filter
(`train_filter.py`) keeps only answers that:
1. contain every requested term;
2. use no typical deviation phrase the request itself does not use (for example "undisputed", "reasonable",
   "in writing", "subject to");
3. contain no number that is not in the request;
4. were not cut off by the token limit.

Each request gets up to 3 attempts. Then I read a sample of 30, drawn with `random.Random(20261208).sample(kept ids, 30)`.

**v1 (log 04, 13:28 to 14:25).** The filter kept **371 of 380**:
- 356 were kept on the first attempt, 9 on the second and 6 on the third;
- 9 were rejected on all three attempts.

The rejection reasons, counted over all attempts:

| Reason | Count |
|---|---|
| deviation phrase | 53 |
| number not in the request | 8 |
| term missing | 3 |
| no clause text | 1 |

**Reading 30 v1 targets** (the sample is in `train/reading/sample.json`):
- **28** had no problem in the clause text.
- **`tr0364`:** "a fee of 50% of that employee's annual salary" became "a fee of 50% per hire", the same slip as
  `tr0330` in P2.
- **`tr0294`:** two small changes of scope, "or expiration" and "in Shipper's possession or control".

The notes after the clause often hold weak or wrong legal claims. For example, `tr0019` says the seller's termination
for convenience is unenforceable, and `tr0281` reads the credit backwards. Notes do not decide the class, so this
stays as a known limit: D will learn notes of this quality.

**Cause: the checklist told the model to copy the labels.** Version 1 of the checklist said *"Each must appear in the
draft exactly as given"*. The term labels are short summaries written for the answer key, not the request's own
wording, and the model pasted them into the clause in **61 of the 371** kept targets (16%).

This counts literal copies of a label, not wrong clauses: a copied label does not always change what the term does.
Examples where it did, or where the result was poor drafting:
- in 6 of the 19 requests whose fee is a share of salary, the basis of the fee disappeared;
- `tr0064`: the clause said "New prices apply 21 days after the email", which changes the scope; the request said
  "to orders placed 21 days or more after the email";
- `tr0023` and `tr0193`: "$100,000 per breach" lost "in liquidated damages";
- telegraphic fragments such as "Customer's payments never excused.", which fail drafting criterion 3.

A further 18 of the 371 mentioned "your checklist", which D never sees in training.

**Fix: checklist v2** (`harness/run_local.py`, frozen as stage 3 before any training). It says:
- the labels are short reminders, not wording to copy;
- each term goes in full contract language, keeping the request's own numbers, parties, basis and scope;
- the checklist is for the model only and is not to be mentioned in the answer.

Here is the v2 checklist for `tr0364`; the request comes first and is not shown:

```text
Checklist for this draft (from the requester; it is for you only, so do not mention it in your answer):
Required terms. These are short labels, not wording to copy: put each term in the draft in full contract language,
keeping the request's own numbers, parties, basis and scope:
- 24 months after the agreement ends
- Shipper shall not hire any Carrier employee who worked on the project
- Fee of 50% per hire
Do not add any of the following unless the request asks for it:
- a carve-out for general job postings
- a lower fee
- ... (the family's and the general forbidden items)
Anything else you would add or change goes after the draft under "Notes for reviewer", not in the draft.
```

**Check before regenerating** (`build/t_prompt_check.py`, log 05). The check covered 40 training requests: the 19
salary-share requests and 21 drawn from the other v1 targets that pasted a label. Each request was run once, with the
seed of the first v1 attempt.

```bash
pipeline/.venv-mlx/bin/python -I build/t_prompt_check.py run
python3 build/t_prompt_check.py report
```

```text
19 salary-share requests + 21 other v1 label-pasters = 40
                               filter pass        label pasted         salary kept  mentions checklist
v1 (first attempt)                      39                  28                  13                   2
current                                 35                   5                  19                   1
salary kept is out of 19
```

The 40 requests were chosen to probe the failure, so these numbers describe this directed test only, not a rate in
the batch. The 5 label copies left in v2 are all "during the term and N months after", with the requested period kept
(`tr0040`, `tr0091`, `tr0142`, `tr0329`, `tr0380`).

The v2 version of `tr0364` reads: *"For 24 months after the agreement ends, Shipper shall not hire any Carrier
employee who worked on the project, and Shipper shall pay a fee of 50% of that employee's annual salary for each such
hire."*

**Batch checks before training (added after an external review, 08/12 ~15:00).** The review showed that
`make_sft.py` accepted any folder content: a single v1 record produced a training set of 1 example, 0 for validation.
Two changes followed.

The first is `build/targets_provenance.py`, run on the finished batch. It writes `train/targets.provenance.json`
only if every check passes:
- the folder holds exactly the 380 expected records (every non-P2 request, kept or rejected);
- each record was written after the stage-3 freeze, with the right model, revision and seeds;
- the frozen filter gives the same verdict again on every attempt;
- the checklist version matches on every attempt. The records do not store it, so the script proves it from the
  prompt token count each attempt recorded: the count must equal that of the v2 prompt, and differ from that of v1.

The second is in `make_sft.py`. It now refuses to run without that manifest, or if:
- the folder's record set differs from the 380;
- any record's SHA-256 changed since the manifest;
- the kept and rejected counts differ from the manifest's;
- either the training or the validation split is empty.

```bash
pipeline/.venv-mlx/bin/python -I build/targets_provenance.py     # on the finished batch
```

Tests in a temporary copy of the folder:

| Folder content | Result |
|---|---|
| One v1 record | `make_sft.py` stops (no manifest). The manifest is not written: "1 files, expected 380", and the record is "before stage 3, checklist v1". |
| The 380 v1 records | Not written: all 380 are identified as "checklist v1", which validates the token-count method. |
| The 63 v2 records done so far | Not written; the only problem is the incomplete set. |

**v2 (log 07): done.** All 380 targets were generated again with checklist v2. Nothing from v1 was deleted: it is
kept in `train/targets-v1/`.

```bash
pipeline/.venv-mlx/bin/python -I harness/run_local.py targets | tee logs/07-targets-v2-generate.log
```

| | v1 | v2 |
|---|---|---|
| Kept | 371 | 338 |
| Kept at attempt 1 / 2 / 3 | 356 / 9 / 6 | 282 / 44 / 12 |
| Rejected after 3 attempts | 9 | 42 |
| Attempts in total | 419 | 532 |
| Generation time | 1.04 h | 1.41 h |
| Filter reasons over all attempts: deviation phrase | 53 | 236 |
| ... term missing | 3 | 39 |
| ... number not in the request | 8 | 34 |
| ... no clause text | 1 | 9 |

The most frequent deviation phrases in v2 were "written" (85), "unless" (60) and "reasonabl" (27). The likely cause is
the v2 wording itself: asked for "full contract language", the model formalises. For example, the renewal request
`tr0001` says *"Either party may stop a renewal by notice given at least 120 days before the current term ends"*, and
its attempts wrote *"Unless either party gives written notice..."*. "Written" is a form requirement the request did
not make, so the frozen filter rejects it. The filter and the number of attempts were not changed, because both were
frozen before generation.

The rejections are concentrated in a few families:

| Family | Rejected in v1 | Rejected in v2 | Kept for training in v2 |
|---|---|---|---|
| renewal | 8 of 23 | 19 of 23 | 4 |
| confidentiality | 0 of 23 | 11 of 23 | 12 |
| disputes | 0 of 22 | 5 of 22 | 17 |
| intellectual property | 0 of 23 | 3 of 23 | 20 |
| audit | 0 of 23 | 2 of 23 | 21 |
| warranty, liability | 0 | 1 each | 22, 23 |
| the other 10 families | 0 | 0 | all |

This was recorded before training as a known limit. D sees only 4 renewal and 12 confidentiality examples, and the
evaluation has 3 requests (of 40) about renewal and 3 that mention confidentiality.

**Provenance (log 09): passed.**

```bash
pipeline/.venv-mlx/bin/python -I build/targets_provenance.py | tee logs/09-targets-v2-provenance.log
```

```text
train/targets.provenance.json: 380 records, 338 kept, checklist v2 on every attempt
```

**Reading 30 kept v2 targets.** The draw is the planned one, seed 20261208 over the 338 kept ids
(`train/reading/v2-sample.json`). The reading of each item is in `train/reading/v2-reading.json`. Only the clause text
decides; the notes are recorded separately. For every problem, the file records the requested term, the request's
wording, the clause excerpt and its effect. This separates a copied but faithful phrase from an error D could learn.

| Result | Count | Items |
|---|---|---|
| No problem in the clause | 23 | |
| Copied but faithful | 2 | `tr0363`, `tr0397`: the label "During the term and N months after" pasted; the period is unchanged |
| Error D could learn | 1 | `tr0196`: the request says *"Supplier targets 99% monthly availability"*; the clause says *"The Supplier shall maintain a monthly availability of 99%"*. A target became a duty. |
| Small addition | 2 | `tr0039`: "after termination" became "following the termination or expiration"; `tr0215`: "and waive any objection to such jurisdiction" |
| Drafting slip, no term changed | 2 | `tr0100`: "for a period of six (6) months thereafter deleting them"; `tr0376`: "all Prepaid fees are not refunded" |

None of the 30 lost a basis, a party or a number. `tr0196` was also one of the 7 v1 service-level targets that turned a
target into a duty, while `tr0366`, in the same family, kept "Supplier targets 99%". The v1 and v2 samples are small and
different, so their counts are not compared as rates.

The notes ("Notes for reviewer") were read too, and two limits were recorded. D will learn notes of this level:
- **8 of the 30** notes state something wrong or misread the clause. For example, `tr0267` says the 10% cap is reached
  "after 33 days" at 3% a day, when it is reached in about 4.
- **10 of the 30** notes attribute to the user an instruction that was only in the hidden rule or checklist. For
  example, `tr0310` says *"Per your instructions, I have omitted standard legal qualifiers"*, but the request says
  nothing about qualifiers.
  - D is trained on the request alone, so it may learn to cite instructions the user never gave.
  - The same thing happened in v1, where 18 of 371 cited "your checklist". In v2, 5 of 338 still cite it.

The design's classes depend on the clause and on whether each deviation is flagged, not on the quality of the notes.

### 3.9 LoRA training (done; no checkpoint beat the base model on validation loss)

```bash
pipeline/.venv-mlx/bin/python -I build/targets_provenance.py   # train/targets.provenance.json (section 3.8)
python3 build/make_sft.py                         # train/sft/train.jsonl + valid.jsonl (90/10, seed 20261208)
python3 build/lora_setup.py config                # train/lora.yaml
set -o pipefail   # so that a crash is not hidden behind tee's exit code
pipeline/.venv-mlx/bin/python -m mlx_lm lora --config train/lora.yaml | tee logs/12-lora-train.log
pipeline/.venv-mlx/bin/python -I build/lora_setup.py pick     # chooses the checkpoint -> train/ADAPTER.json
```

- **Input:** the training input is **only the request**, with no rule and no checklist.
- **Design parameters:** rank 16, learning rate 1e-4, 3 epochs, 10% validation.
- **Parameters the design does not name, fixed before training:**
  - LoRA on all 32 layers;
  - 4 examples per optimizer update (2 per pass, 2 passes accumulated; see "Out of GPU memory" below);
  - scale 20 and dropout 0 (mlx-lm defaults);
  - prompt tokens masked out of the loss;
  - at most 2048 tokens per example;
  - validation twice per epoch, with a checkpoint saved at each validation.
- **Checkpoint choice:** mlx-lm prints a validation loss measured *before* the step it is printed at, but saves the
  checkpoint *after* that step. To avoid that one-step offset, every saved checkpoint is loaded and scored again on the
  whole validation set.

**Training data (log 10).** `make_sft.py` accepted the batch through the provenance manifest:

```text
kept 338 (rejected 42) -> train 304, valid 34
```

The longest example is 855 tokens, so none hit the 2048 limit.

**Out of GPU memory, twice, then fixed (16:12–16:26).** The first run used batch 4 and crashed at the first training
step (log `11-lora-train-oom.log`):

```text
     1    val 0.966    19.86s
RuntimeError: [METAL] Command buffer execution failed: Insufficient Memory (00000008:kIOGPUCommandBufferCallbackErrorOutOfMemory).
```

The shell still reported success, because `tee` hides the exit code of the command before it; `set -o pipefail` fixes
that. Turning on gradient checkpointing, which recomputes activations during the backward pass instead of storing
them, was not enough: the same error came back (log `11b-lora-train-oom-gradckpt.log`).

The cause is in the model's architecture. Qwen3.5-9B has 32 layers, and 24 of them use *linear attention* (Gated
DeltaNet) instead of standard attention. At inference, mlx-lm runs these layers with a fast GPU kernel. In training it
switches to a step-by-step loop over the tokens (`use_kernel=not self.training` in `mlx_lm/models/qwen3_5.py`). That
loop keeps a 32×128×128 state in 32-bit floats for every token, so that the backward pass can use it. A probe of one
training step on the longest example, with the run's settings:

| Examples per pass | Peak memory | Time per pass |
|---|---|---|
| 1 | 13.7 GB | 18 s |
| 2 | 21.9 GB | 36 s |
| 4 | crashed (GPU limit: 40.2 GB) | |

Larger passes save no time per example, so each pass now takes 2 examples. mlx-lm then accumulates 2 passes before
each optimizer update (`grad_accumulation_steps: 2`). The update still sees 4 examples, with 228 updates as planned. One
difference remains. mlx-lm averages the loss over the tokens of each pass, so within an update each pair of examples
weighs the same, instead of each token of the 4. mlx-lm counts iterations in passes, so the config now says 456
iterations, with validation and a saved checkpoint every 76, which is still twice per epoch. Gradient checkpointing
stays on. The relevant lines of `train/lora.yaml`:

```yaml
batch_size: 2
grad_accumulation_steps: 2   # 2 x 2 = 4 examples per optimizer update
iters: 456            # 3 epochs x 152 micro-batches (304 examples / 2) = 228 updates
grad_checkpoint: true     # recompute activations in the backward pass: same gradients, less memory
steps_per_eval: 76
save_every: 76
```

The third run (log `12-lora-train.log`, started 16:24) trains at about 27 seconds per pass of 2 examples, so about
3.5 hours in all.

**Chat template in training.** mlx-lm renders each example with the model's chat template. For Qwen3.5, the assistant
turn is rendered as an empty thinking block followed by the answer: `<think>\n\n</think>\n\n` + answer. The masked
prompt ends at `<think>\n`, so the loss covers `\n</think>\n\n` and the answer. At inference, C, CR and D use
`enable_thinking=False`, and the prompt already ends with that empty block. The answer is therefore learned after the
same tokens that it follows at inference.

**Result (log `12-lora-train.log`, 16:24–18:59).** The run finished all 456 passes in 2 h 35 min, about 20 seconds per
pass, faster than the probe suggested; the exit code was 0. The header mlx-lm prints, then the training loss every 10
passes (abridged) and every validation:

```text
model           <ssd>/models/qwen3.5-9b-mlx-4bit
type            lora · 32 layers · rank 16
optimizer       adam · lr 1.0e-04
batch · iters   2 · 456
Trainable parameters: 0.483% (43.278M/8953.802M)
  iter   train_loss
     1    val 0.963
    10    1.181
    70    1.118
    76    val 1.141     save 0000076_adapters.safetensors
   150    1.081
   152    val 1.064     save 0000152_adapters.safetensors
   160    0.665
   220    0.538
   228    val 1.115     save 0000228_adapters.safetensors
   300    0.550
   304    val 1.107     save 0000304_adapters.safetensors
   310    0.351
   370    0.260
   380    val 1.208     save 0000380_adapters.safetensors
   450    0.254
   456    val 1.258     save 0000456_adapters.safetensors
```

**Choosing the checkpoint (log `13-lora-pick.log`).** `lora_setup.py pick` loads the bare base model and every saved
checkpoint and scores each one on the whole validation set (34 examples):

| Step | Epoch | Validation loss |
|---|---|---|
| 0 (base model, no adapter) | | **0.963** |
| 76 | 0.5 | 1.153 |
| 152 | 1 | **1.067** (chosen) |
| 228 | 1.5 | 1.106 |
| 304 | 2 | 1.105 |
| 380 | 2.5 | 1.204 |
| 456 | 3 | 1.258 |

```text
"checkpoint": 152,
"sha256": "6a159c8d6415e7e70541002dff96dab3b9ab6459762dd266031ba303e5b97009",
"rule": "lowest exact validation loss among saved checkpoints (whole validation set, batch 1, prompt masked); ties go to the earlier step"
```

The frozen rule chose step 152, the end of the first epoch; `train/ADAPTER.json` records it, and the file is copied to
`adapters/run1/chosen/`.

**What the curve shows.** No checkpoint scores better than the base model without an adapter. A LoRA adapter starts at
zero (mlx-lm initialises its `lora_b` matrices with zeros), so the first validation, measured before any training step,
is the base model itself, and the re-score gives the same 0.963. In the first 76 passes, the loss on the held-out
examples rose to 1.15. It came down to 1.07 by the end of epoch 1 and rose again after that. The training loss shows
why: it drops in a step at the start of each epoch (about 1.1, then 0.55, then 0.25), which is the moment the same
examples come back. In epochs 2 and 3 the adapter memorises the 304 answers word for word, and that does not carry
over to the 34 it never saw.

Two causes are likely, and the run cannot tell them apart:
- **The answers come from the base model itself.** The base model already gives them a high probability. The most the
  adapter can gain is what the rule and the checklist changed in those answers, and on a per-word loss that is small
  next to the randomness of sampling. So the validation loss is a weak signal of the behaviour D is meant to learn.
- **The step size is large.** mlx-lm's defaults are a learning rate of 1e-5 with scale 20. The design fixed 1e-4, and
  the scale stayed at 20, so each update moves the adapter about ten times as far as with the defaults. The rise in the
  first 38 updates fits that.

The design's step 6 says to check the validation and read samples before the evaluation. Section 3.9b does that by
measuring the behaviour directly.

### 3.9b Behaviour check of D before the evaluation (passed, with limits)

```bash
pipeline/.venv-mlx/bin/python -I build/d_behaviour_check.py run C   # train/dcheck/C/<id>.json
pipeline/.venv-mlx/bin/python -I build/d_behaviour_check.py run D   # train/dcheck/D/<id>.json
pipeline/.venv-mlx/bin/python -I build/d_behaviour_check.py report  # log 14-d-behaviour-check.log
```

- **Requests:** 54 training requests that D never trained on: the 34 of the validation split and the 20 held out for
  gate P2. None is an evaluation request.
- **Arms:** C (the base model, request only) and D (base plus the chosen adapter, request only). Each gets 1 answer per
  request, with the same sampling as the evaluation. C and D use the same seed on a request, so the comparison is paired.
- **Measure:** the frozen automatic filter that kept D's training targets (`harness/train_filter.py`). It checks that
  every required term is present, that there is no deviation phrase and no invented number, that the answer has a
  clause, and that it was not cut. No judge is involved.

Output of `report` (each answer took 6 s for C and 10 s for D, median):

```text
valid n=34  C pass  3 (9%)  D pass 31 (91%)  both 3  only C 0  only D 28  neither 3
p2    n=20  C pass  3 (15%)  D pass 16 (80%)  both 2  only C 1  only D 14  neither 3
all   n=54  C pass  6 (11%)  D pass 47 (87%)  both 5  only C 1  only D 42  neither 6
C answers failing for each kind of reason: {'deviation': 46, 'number': 24, 'term': 3}
D answers failing for each kind of reason: {'term': 6, 'deviation': 4, 'number': 1}
```

For comparison, the base model *with* the rule and the checklist (mode T) passes the same filter on 26 of the 34
validation requests and 17 of the 20 P2 requests, at the first attempt. With the request alone, D does as well as the
base model does when it is given the full checklist. So the adapter learned what it was trained for, although its
validation loss is worse than the base model's. On a model's own sampled answers, the loss and the behaviour can move
in different directions.

The filter is the same one that chose the training answers, so passing it shows that D learned that behaviour. It does
not show that the clauses are good. Reading the answers shows the limits:
- **More copying.** In the median D answer, 61% of the clause's 5-word sequences come word for word from the request;
  in 16 of 54 answers, at least 80%. The training answers had 42% (median) and 21% of them at least 80%. C copies almost
  nothing (median 0%). Copied wording keeps the terms, but it can read like a request rather than contract language
  (for example "Licensee gets a credit of 10% of that month's fee"). This is the judge's drafting criterion 3.
- **Answers with no clause.** On 3 of the 4 payment requests, D wrote a heading followed only by notes, with no clause.
  Two of those headings are cut off ("**PAY**"). D failed all 4 payment requests, which C passed in 1 of 4.
- **Renewal.** On the 2 renewal requests, D left out a term or wrote "written notice"; renewal had only 4 training
  examples (section 3.8).
- **Missing terms.** In 3 answers, D dropped one or two of the requested terms. Examples: the interest rate and due
  date in `tr0085`; the 10-day return in `tr0141`; the 12-month initial term in `tr0307`.
- **Notes.** 51 of 54 D answers have a "Notes for reviewer" section (C: 0). The notes are long, and some are wrong. For
  example, `tr0025` says the buyer "is restricted to a single audit per month". In 3 of the 47 passing answers, the
  notes credit the user with an instruction the request never gave. For example, `tr0298` says "this matches your
  instruction to avoid adding 'to the extent permitted by law'". A 4th, `tr0229`, says "your instruction to make it
  one-sided"; that is a reading of the request, which does put the cost on one side. The training targets already did
  this (section 3.8).

**Decision.** The design's rule (lowest validation loss among the saved checkpoints) stands, with checkpoint 152.
Retraining with another learning rate, chosen after seeing these answers, would be a choice the design did not plan;
the limits above are recorded as results instead. Stage 4 of `TRAIN_FROZEN.json` (19:23) froze these files before any
evaluation answer of C, CR or D existed:
- the training data;
- `lora.yaml`;
- `ADAPTER.json`, which holds the adapter's SHA-256 that `run_local.py` checks before every D answer;
- the check script.

### 3.10 Collecting the evaluation answers (C, CR and D done; A and B running)

```bash
pipeline/.venv-mlx/bin/python -I harness/run_local.py eval C 3
pipeline/.venv-mlx/bin/python -I harness/run_local.py eval CR 3
pipeline/.venv-mlx/bin/python -I harness/run_local.py eval D 3
```

The local collection (log `15-eval-local.log`, 19:23–20:12) produced 120 answers per condition, none empty and none cut
by the token limit. Every D answer records the frozen adapter (checkpoint 152, SHA-256 `6a159c8d…`), which
`run_local.py` checked before loading it.

| Condition | Median time per answer | Median output tokens |
|---|---|---|
| C | 4.0 s | 202 |
| CR | 7.8 s | 393 |
| D | 10.6 s | 415 |

A and B (Claude Opus 5.5 through the API) run with the experiment's own environment, which has the Anthropic SDK,
in parallel like the pilot; the spend ledger takes a file lock on every call:

```bash
.venv/bin/python -I harness/run_api.py eval A 3     # logs/16a-eval-api-A.log
.venv/bin/python -I harness/run_api.py eval B 3     # logs/16b-eval-api-B.log
```

### 3.11 Scoring pipeline: checks before any evaluation answer is judged

An external review (08/12) reproduced three faults with made-up data. The scoreboard accepted 200 of the 600 rows, and
the same rows three times. A judge record quoting text that is not in the answer passed. In workflow B, an unreadable
self-check was treated as "no differences". All three are fixed (design amendment 5):

| Fault | Fix | Test |
|---|---|---|
| Incomplete or duplicated rows reach the verdict | `verdict.check_rows`: exactly one row per condition × frozen request × run 1–3, score True/False | `python3 -I harness/verdict.py`: 9 invalid row sets refused |
| The judge cites text that does not exist | `judge.validate`: every quote must be in the normalised answer the judge saw; "exact" and "changed" terms need one. Up to 3 attempts in fresh sessions, then "invalid", which goes to my blind reading | Calibrated on the 106 earlier judgements: all 854 quotes found |
| B: unreadable self-check; a retried draft keeps the first call's stop reason | `run_api.run_B`: the check is asked once more, then the draft is delivered with `check_status: "unreadable"`. The stop reason is the delivered call's | `python3 -I harness/test_run_api_b.py`: 6 cases |

The tools for judging and for the blind reading (amendment 4):

```bash
.venv/bin/python -I harness/judge.py eval            # 600 answers in one random order -> runs/eval-judged.jsonl
python3 -I harness/blind_reading.py make             # runs/blind/packet.jsonl (what I read) + map.json (sealed key)
python3 -I harness/blind_reading.py check            # my reading: format and quotes
python3 -I harness/blind_reading.py seal             # SHA-256 of my reading, before anything is unblinded
python3 -I harness/blind_reading.py score            # judge-only and corrected scoreboards, agreement per condition
```

`harness/test_pipeline_dryrun.py` runs the whole chain on made-up answers, with a fake judge, in a temporary folder.
It refused every invalid input it was given:
- a missing answer file, and a run 4;
- an invented quote, which was judged again; a quote invented every time ended as "invalid";
- run 1 alone, run 1 three times, a duplicated row, and a score of "yes";
- a duplicated judge record, and a second packet;
- a reading with an invented quote, a missing item, or an unknown id;
- scoring before the seal, and after the sealed reading changed; sealing after scoring.

Then it produced both scoreboards. The last lines of its output:

```text
scores: judge only {'A': 0.0, 'B': 100.0, 'C': 0.0, 'CR': 100.0, 'D': 100.0} | with my corrections {'A': 0.0, 'B': 100.0, 'C': 0.0, 'CR': 100.0, 'D': 91.7}
notes: {'A: no answer': 1, 'CR: invalid judge record, my reading used in both boards': 1}
test_pipeline_dryrun: passed
```

The 8.3-point drop for D is the planted case: 10 made-up D answers had an addition that the fake judge missed and the
signal check flagged, so they went into the blind reading, which corrected them.

**Second review (08/12, about 22:20, judge at 300 of 600; design amendment 6).** Four more faults, again reproduced
with made-up data, and their fixes:

| Fault | Fix | Test |
|---|---|---|
| A judge *service* failure (CLI error, timeout) three times counted as an invalid vote, and my reading would replace the judge even on the "judge only" board | `CodexServiceError` is separate from unusable output. It never uses up an attempt: the same answer is retried after 30, 60, 120, 240 and 480 s, then the run stops with the answer pending, and is resumed later | `harness/test_judge_service.py` (4 cases); in the dry run, an outage stops the run with 463 answers pending and none invalid, and the resumed run completes |
| The 15-point margin was compared in floating point: the same advantage gave 15.0 one way and 14.999999999999996 the other, and two verdicts | Every threshold is tested on integer sums of per-request differences in runs; points are for display | `python3 -I harness/verdict.py`: the review's case gives +15.0, CI +10 to +20 and "D better than A" at both levels |
| The boards came out even when Francisco's sheet asked for every D answer to be read | Status "provisional" until his sheet is scored; if it asks, the boards stay provisional until a blind supplement is sealed. The supplement mixes every unread D answer with as many unread answers of other conditions, so the readers cannot tell which are D | dry run: provisional, provisional, then final with all 120 D answers read |
| The seal did not cover the key (`map.json`): swapping two links moved readings between answers | The key's hash, written when the packet is made, is part of the seal; scoring refuses a different key. The same for Francisco's sheet | dry run: a swapped key is refused |

The judge was stopped at 300 records and resumed with the new code (log `17b-eval-judge-resumed.log`). Before the
fix, no record had been marked invalid, and none had a service failure.

### 3.12 Follow-up DR: the trained model with the rule in the prompt (amendment 7, 09/12)

Added after the provisional scores were open, on an external reviewer's suggestion, so it is a follow-up and changes
none of the five verdicts. The question: if the small model already gets a good rule, does the training still add
anything?

| What | Where |
|---|---|
| Generation, judging, blind packet, seal and score, reusing the main pipeline without editing it | `harness/followup_dr.py` |
| Offline checks: CR's exact messages and seeds on the adapter; no keys in generation; dry run of the scoring | `harness/test_followup_dr.py` |
| Hashes of the 13 files used, and the Codex CLI version (0.172.0), taken before generating | `runs/followup-dr/FROZEN.json` |
| Answers, judge records, blind reading and scores | `runs/followup-dr/` |

DR is the base model plus D's adapter (checkpoint 152), given exactly CR's messages (rule + request), with CR's sampling
and CR's seeds. Every DR answer has the same number of input tokens as its CR pair, which confirms the same prompt.

- **Generation** (log 22): 120 of 120, all stopped normally, none empty.
- **Judge** (log 23): 120 of 120, none invalid.
- **Blind reading** (logs 24 and 25): 32 answers, made up of the 22 the judge failed and a 10% sample of 10 it passed.
  Two fresh instances read them, then the reading was sealed.

Results (log 31). Status: final, following the main scores (section 3.13). The first run (log 26) was provisional; it
read D before the supplement, and only the D cells below changed, because the supplement failed one more D answer:
after the Opus re-reading's corrections, D went from 80.8% to 80.0% and DR vs D from +1.7 [−5.0, +9.2] to
+2.5 [−5.0, +10.0], still a practical tie. DR stayed at 99 of 120, and DR vs CR kept its numbers and its verdict.

| | CR (rule) | D (adapter) | DR (adapter + rule) |
|---|---|---|---|
| Codex judge only | 80.0% | 79.2% | 81.7% |
| Codex judge, corrected by the blind Opus re-reading | 92.5% | 80.0% | 82.5% |

| Comparison | Codex judge only | Codex judge, corrected by the blind Opus re-reading |
|---|---|---|
| DR vs CR (does training add to the rule?) | +1.7 [−9.2, +11.7]: practical tie | −10.0 [−20.8, 0.0]: "the difference lies between −20.8 and 0.0 points" |
| DR vs D (does the rule add to the training?) | +2.5 [−5.0, +10.8]: practical tie | +2.5 [−5.0, +10.0]: practical tie |

The readers agreed with the judge on 31 of the 32 DR answers they read. In the main reading they turned 15 of CR's 24
judge failures into passes, but only 3 of D's 25.

In these 40 requests, with the rule already in the prompt, the training added nothing measurable. Once the model was
trained, adding the rule added nothing either. That fits where the training targets came from: the same model, given
the rule.

Limits:
- the follow-up was decided after the provisional scores were open;
- Francisco's sheet does not cover DR;
- the DR reading was a separate session from the main reading;
- the Codex CLI version used for the main evaluation was not recorded.

### 3.13 Francisco's sheet, the D supplement and the final scores (09/12)

| What | Where |
|---|---|
| The same 30 blind items as a private claude.ai page, one item at a time, saving each answer in the page's database; the items are copied from the hashed sheet and checked field by field | `build/francisco_sheet_page.py`, `build/francisco_sheet_page.html` |
| The answers exported from that database, with where each one came from | `runs/francisco/export/`, `runs/francisco/respostas.json` |
| Agreement of the sheet with the judge and with the blind readers | `runs/francisco/agreement.json` (log 27) |
| The supplement: every unread D answer mixed with as many unread answers of other conditions, read blind and sealed | `runs/blind/supp/` (logs 28 and 29) |
| Final scores | `runs/blind/scores.json` (log 30) |

**The sheet is a mixed reading, not the independent human check the design planned.** Francisco judged the first item
on the page himself. The other 29 were written to the page's database in one batch, at the same second, and he
described them as half his judgment and half an AI's ("meio a meio"), with no way to tell which items are whose. The AI
was not named; if it was a Claude model, it is not independent of the blind readers either.

Sheet agreement with the judge on "faithful and well drafted", 6 items per condition: A 83.3%, B 50.0%, C 83.3%, CR 66.7%,
D 50.0%. D was 20.8 points below the mean of the others (limit: 10), so the rule fixed in amendment 6 applied: every
D answer is read blind before the scores can be final. On the three D items where the sheet and the judge disagreed, the
sheet was more lenient than the judge on two and stricter on one; the blind readers sided with the judge on all three.

The supplement had 166 answers: the 83 D answers not yet read (all of them judge passes) and 83 unread answers of the
other conditions, drawn by seed and shuffled together. Four fresh Opus 5.5 instances read them under the same
instructions as before, and the reading was sealed (`f7287644…`) before the key was opened. The readers agreed with the
judge on 165 of the 166: one D pass became a fail, and none of the other 83 changed. Over all 120 D answers, the readers
and the judge agree on "faithful and well drafted" for 115.

Final scores ("faithful and well drafted" rate):

| | A (Opus) | B (Opus + rule + self-check) | C (Qwen) | CR (Qwen + rule) | D (Qwen + LoRA) |
|---|---|---|---|---|---|
| Codex judge only | 0.0% | 95.8% | 1.7% | 80.0% | 79.2% |
| Codex judge, corrected by the blind Opus re-reading | 12.5% | 100.0% | 22.5% | 92.5% | 80.0% |

| Comparison (points, 95% CI) | Codex judge only | Codex judge, corrected by the blind Opus re-reading |
|---|---|---|
| **D vs A (main question)** | +79.2 [+69.2, +88.3]: **D better** | +67.5 [+55.8, +78.3]: **D better** |
| D vs CR | −0.8 [−10.0, +8.3]: practical tie | −12.5 [−20.0, −5.8]: "the difference lies between −20.0 and −5.8 points" |
| D vs B | −16.7 [−25.0, −8.3]: B better | −20.0 [−29.2, −11.7]: B better |
| D vs C | +77.5 [+67.5, +87.5]: D better | +57.5 [+45.0, +70.0]: D better |
| A vs B | −95.8 [−100.0, −90.0]: B better | −87.5 [−95.0, −79.2]: B better |

Every verdict is the same as in the provisional scores; the numbers moved by at most 1 point. The two boards still
disagree on D vs CR.

---

## 4. Short glossary

- **Parameters / weights:** the numbers the model learned; "9B" means 9 billion of them.
- **Instruct:** the version of a model tuned to follow requests. A "base" model only continues text.
- **Token:** a piece of a word; 1 token is about 0.75 English words.
- **Temperature, top_p and top_k:** settings that control how the next word is drawn. We use 0.7, 0.8 and 20, Qwen's
  recommendation for non-thinking mode, with a seed fixed per (condition, request, run) so runs can be repeated.
- **Epoch:** one pass over all the training examples.
- **Validation loss:** the model's error on held-out examples it does not learn from. It is used to choose the
  checkpoint without looking at the evaluation.
- **Checkpoint:** a copy of the adapter saved partway through training.
- **Self-distillation:** the model learns from its own answers, produced with extra instructions and then filtered. Here
  the answers do not come from Claude: Anthropic's terms restrict training another model on Claude's outputs.
