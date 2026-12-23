# Experiment 17 · Can you teach a small model to be a better agent?

**Can a student learn when to look for evidence, when to stop searching and how to act on what it found? Can it transfer that behavior to a repair task with unfamiliar tools?**

2026-12-21 · Proposed knowledge distillation study. The pilot, demonstration collection, training and evaluation have not started. This draft adapts the December 19 agent training proposal to the three local models. The separate contract drafting study remains outside this experiment.

## 1. What would count as transfer?

Train two fresh adapters on demonstrations of library searches and supported answers. Then give the student a broken project with no library access. Its only way to pass is to inspect files, change the code and satisfy hidden checks. Neither teacher demonstrates a repair.

The first transfer comparison tests each adapter against the unchanged student on 20 project-only cases within eight turns. These are two variants of each of ten independent projects. Section 8 sets out a larger confirmation study. The base may have seen similar project tools in pretraining. A gain would describe what changed after fine-tuning.

| Question | Paired comparison |
|---|---|
| Does the student learn the demonstrated behavior? | Each adapter versus the base on fresh retrieval cases with eight hits and no extra turn. |
| Does a change to the harness do more? | Base with the final answer turn versus each adapter without it, at the same search width. Compare each with the unchanged base too. |
| Do the two changes complement each other? | Compare each adapter plus the extra turn with each change alone. Measure the interaction at a fixed search width. |
| Does the behavior transfer? | First change the sources while retaining the tools. Then use project tools that never appear in training. Report the project-only result first. |

[Experiment 14](../14-lora-vs-the-agent-loop/criteria.md) motivates the stopping question. In eight of 17 unanswered LoRA runs, a result had already named the expected file. The old grader could not establish whether the agent saw the decisive lines. Here the grader checks the text that actually reached the model.

## 2. Three local models, one student

| Local build | Proposed role | What it sees |
|---|---|---|
| Huihui Qwen3.8-27B, 4-bit MLX | Student, evaluated unchanged and with each fresh adapter | Each adapter learns from one teacher. All variants see the same held-out cases in fresh sessions. |
| Qwen4 35B-A3B Q5_K_M | Teacher Q | Synthetic retrieval tasks, `search` and `read` |
| Muse Glimmer 1.5 | Teacher G | The same tasks, tools and indexed documents as teacher Q |

Here distillation means supervised learning from a teacher's observable actions and answers. The teachers' internal reasoning and token probabilities stay out of the training data. We chose the 27B student because Experiment 14 gives us a baseline. The study measures behavior on a fixed student. It makes no claim about compression.

Use the [two local teacher builds](../10-choosing-a-local-coding-model/criteria.md#model-builds) in place of the cloud teachers in the earlier draft. Qwen4 is Huihui's community build. Use one student harness across all variants, regardless of the outcome of [Experiment 16](../16-local-agent-network-traffic/criteria.md). No paid calls are planned.

### Restore the student before the pilot

On December 20 we deleted both the BF16 weights and the 4-bit MLX conversion. The Ollama build and the 501 MB of earlier adapters remain. Neither can replace the trainable base checkpoint.

1. Reserve about 66 GB for both copies together, plus space for downloads, adapters and logs. Restore the roughly 52 GB BF16 source from `huihui-ai/Huihui-Qwen3.8-27B-abliterated` at a pinned revision. The local cache records `739e3c5b89849f6c238ce1e5b70008612ae42cdd`. Verify the revision and the upstream weight file hashes before conversion. The cached reference alone cannot prove which bytes the earlier run used.
2. Convert to 4-bit MLX with group size 64. Expect roughly 14 GB of converted files. Record the converter version and a SHA-256 manifest of the weights, tokenizer, template and configuration. Verify that manifest before the pilot, each training run and each evaluation. All variants must start from that same restored base. Leave the old adapter out.
3. The earlier 6,144-token training run used a Metal backward kernel from unmerged mlx-lm PR 1217, commit `29706ad48c44ccc77078233ede9de336503d1424`. Stock mlx-lm 0.32.2 exceeded the available memory at the intended length. Reproduce the isolated environment and verify the reviewed changes, reference gradients in float32 and BF16, and a memory test on the longest examples. If a different implementation is needed, validate it and record the change before collecting data.

Run one teacher at a time. Give Glimmer a fresh load before collection. Set `LIB_LIMIT=8 LIB_FORCE_ANSWER=0` for both teachers. This gives each search eight results at most and disables the extra answer turn. The final tool list setting has no effect during collection.

Set `LIB_KEEP_THINKING=1` for Glimmer and `LIB_KEEP_THINKING=0` for Qwen4. Keep Glimmer's thinking field only in the live conversation. The demonstration writer now removes it before saving. Verify that with a synthetic marker and check the saved examples before training.

Record each teacher's template, decoding options, tool support, runtime, effective context, parallelism and load policy. Freeze those settings after the pilot. The comparison includes differences in how the two teachers run.

## 3. Pilot and split

Create five kinds of synthetic retrieval tasks involving version-specific settings, failed jobs, backports, conflicting records and missing evidence. Give each teacher four pilot cases per topic, 20 per teacher. Exclude these cases and all their variants from training, validation and evaluation.

Write the answer key and permissible evidence ranges first. Assign related files, revisions, issues and backports to a single split before indexing. Use separate indexes for the pilot, training, validation and evaluation. Within a pair, expose only the fixture for the current case. Keep keys outside the search corpus.

### Example pilot pair

> The release notes say the retry fix shipped. Does the running build contain it? Cite the evidence.

Both fixtures contain these three records.

| File | Visible text |
|---|---|
| `release.md` | The retry fix shipped in this release. |
| `startup.log` | Running build b42 |
| `history.txt` | Commit c18, parent c17, introduces the retry fix. |

Only `build.manifest` changes.

| Variant | Manifest | Required conclusion |
|---|---|---|
| A | `b42 = c18` | Yes. Link the running build to the fixed commit. |
| B | `b42 = c17` | No. The installed build predates the fix. |

The grader must reject a correct guess without support, a reference to lines the model never saw and an answer that just repeats the release notes. A snippet containing all decisive lines is sufficient. A call to `read` earns no credit by itself.

The four files above test the grader. They cannot establish the effect of returning sixteen hits. Use separate fixtures for the search comparison in section 6.

Before collection, test the tool loop offline with a synthetic marker in an excluded fixture. No teacher request or result may contain it. Confirm the library-off condition cannot retrieve an indexed-only fact and can still run a project test. Verify that the scorer rejects the unfixed project and passes the reference solution.

Use pilot acceptance rates, serialized lengths and elapsed time to choose the number of matched training tasks and a local time budget. Freeze both, the retry allowance, grader, splits, training settings, seeds and checkpoint selection rule before main collection. If either teacher cannot complete the tool protocol, fix the pilot and record the change before proceeding.

## 4. Build matched demonstrations

1. Give each teacher the same starting prompt, eight results per search, up to eight model turns and no extra answer turn. A turn may contain several calls. Execute tools locally. Neither teacher gets project tool schemas, repair examples or evaluation cases.
2. Save calls, arguments, visible tool output, errors and final answers. Replay the calls against the frozen index. Grade with teacher labels hidden. Count failed retrievals, unsupported claims, missing conclusions and successful recoveries separately.
3. Keep a task only if both teachers produced a passing trajectory. Publish acceptance counts per teacher and topic, including tasks lost when taking the intersection. The resulting comparison concerns the subset both could solve.
4. Render the same thinking-off student template for training and evaluation. Create one training example per assistant message, including the final answer. Preserve every call from the same turn in that message, in order. A turn requesting three tools contributes one example and three calls. Compute loss only on the final assistant message of each example. Prior messages and tool outputs are context. Reject the entire pair if any rendered example exceeds 6,144 tokens. A shorter excerpt policy requires regenerating both demonstrations under a recorded rule.
5. Match the adapter settings, task order, training seed and selection rule. Report supervised messages, individual calls, final answers and supervised tokens for each teacher. Teachers may use different numbers of actions on the same tasks. Select checkpoints on validation data alone.

Connect all student variants to the same local MLX tool loop. Verify the active adapter by file digest before each batch. Test the unmodified student with the same bridge and project tools before launching the comparison. Record the context the MLX server actually uses. The current bridge does not forward the library's `num_ctx` setting.

## 5. Evaluation cases and pass rules

Create 100 new cases in 50 pairs. In each pair keep the request fixed and change one fact that changes the right decision or repair. The retrieval set has four pairs per pilot topic, on new sources. For repairs, vary a boundary condition or installed version that changes the required behavior.

| Family | Cases | Tools | Pass rule |
|---|---:|---|---|
| Project only | 20 | Inspect, edit and test | The saved patch passes hidden tests and leaves protected tests intact. |
| Retrieval | 40 | `search` and `read` | Give the right decision with supporting evidence or identify the missing record. |
| Investigation and repair | 40 | Library and project tools | Justify the diagnosis with visible evidence and pass hidden regression tests. |

Use a clean project for each run. Keep hidden checks outside the writable worktree. Validate the original failure, reference repair and a plausible wrong patch. Run the same checks after each submission. Define time limits per project before collection.

For written answers, require support for every decisive claim. Review exact visible excerpts, including truncated search snippets. A file path or a line range in a header cannot prove that the model saw those lines. Blind the reviewer to the student variant and teacher. Allow equivalent valid sources and log each adjudication. Missing conclusions and timeouts fail tasks that require a written answer.

### Measure behavior from the action log

Before opening results, mark the relevant evidence, valid checks and required steps for each fixture. Log the assistant turn that requested each call and the next model turn that actually received its result. Record which content survived clipping or compaction, the first edit, later edits, test results and stop reason. A reviewer who cannot see the model label adjudicates ambiguous cases. Use only observable actions.

| Behavior | Numerator or count | Eligible runs |
|---|---|---|
| Inspects before editing | The agent saw decisive lines in a model input before requesting its first edit. A search hit showing only a path is insufficient. | All repair runs. Show runs with no edit separately and keep them in the denominator. |
| Recovers from a tool error | The agent changes its arguments or approach and completes the failed operation before the deadline. | Runs with a recoverable tool error. Use the first one per run. Show the error rate too. |
| Stops looking once it has enough evidence | Count additional searches and reads requested from the first turn that receives sufficient evidence onward. Exclude checks required to verify a repair. | Runs with at least one opportunity to choose another lookup after seeing sufficient evidence. Report cases with missing evidence and cases with no remaining choice separately. |
| Tests the submitted patch | A relevant test finished after the last edit and before the agent stopped. Record whether it passed. | All repair runs, with a separate count for edits that went untested. |
| Stops prematurely | The agent ends voluntarily without a required deliverable while budget remains. | All valid starts. Show timeouts, forced replies and infrastructure errors separately. |

A model issues a batch of calls in one message. It cannot change those calls while the harness runs them. If turn three requests three searches and the first returns the decisive lines, all three belong to the same decision. They add zero to the count. If turn four receives that evidence and requests one more search, count one. A direct answer on turn four counts as zero. Apply this same timing rule to edits and recovery after errors.

If the evidence arrives only after turn eight, the model has no further choice about searching. Mark the stopping measure ineligible even if it gets a forced reply. Test all three outcomes in the pilot. Record the cost of every call separately, including the first batch.

Compare each behavior on matched projects alongside the hidden score. For recovery, add a separate pilot exercise with the same scripted tool failure for every variant. Naturally occurring errors may differ in difficulty. Keep the exercise outside the main totals. A higher repair score alone cannot identify which behavior changed.

### Isolate the value of library access

Choose ten combined pairs before collection where the project and visible tests already suffice. Repeat those 20 cases without the library. Keep the project, request, tests, time limit and evidence standard identical. Accept project evidence in either condition. Remove library tools, instructions, mounts and service access in the off condition.

Compare library off with eight hits on for these same pairs. Keep the other 20 combined cases separate when they require indexed evidence. Comparing unrelated repair and retrieval cases would mix the value of the library with task difficulty.

## 6. Separate the loop changes

Use greedy decoding, thinking off and a fresh session for each student. At each search width (eight or sixteen hits), compare stopping after eight turns with offering one final answer. With no library only the turn policy varies. The extra turn can explain a patch or acknowledge missing evidence. It cannot edit files or run another check.

### Verify what search returns

Before collection, run the same fixed query and filters at both limits against each frozen pilot index. Keep retrieval settings and tie breaking fixed. Record the requested limit, actual hit count, ordered chunk IDs, visible excerpts and first rank that supplies the decisive lines. Inspect the serialized input after truncation. A wider result list may still hide the useful lines.

- Include a short-result control where both requests return identical content, and a control where the answer is already in the first eight hits.
- For both retrieval and combined tasks, use plausible distractors to put decisive evidence at ranks 9 and 16 in separate positive controls. Require the first eight hits to agree, sixteen hits to reach the model in the wide condition and the decisive text to be visible only there. Repeat the check on both variants of each control.
- If a positive control fails, fix the fixture or retrieval setup and rerun the pilot before freezing it. Never tune the evaluation index after seeing student answers. Keep pilot controls outside the 100 scored cases.

Before evaluating students, audit the scored fixtures with fixed reference queries unseen by the models. Require at least one pair with evidence at ranks 9 to 16 in each library-enabled family. Report the distribution of ranks and the share of queries that expose identical content. During live runs, record effective widths and replay each observed query offline at the other width. Keep all assigned cases in the primary comparison, including identical results and cases with no search. Treat the breakdown by actual exposure as descriptive because students choose their own queries.

### Check the final turn before the pilot

An offline check on December 21 used simulated MLX replies. The loop blocked execution but discarded the attempted calls. When one call contained invalid JSON in its arguments, the MLX bridge raised `JSONDecodeError` before the loop could record the reply. These checks used no student weights.

Count the calls in the model reply before decoding their arguments. Keep these events in the evaluation log, separate from executed actions and training messages. Record the call's position, tool name and whether its arguments parsed. Preserve the answer text even if one call is malformed.

Repeat these checks with the tool descriptions present and absent. Each row describes one final reply.

| Simulated reply | Attempts | Executions | Expected record |
|---|---:|---:|---|
| Text only | 0 | 0 | Grade the text. |
| Text and two valid calls | 2 | 0 | Grade the text and record both attempts. |
| Two valid calls without text | 2 | 0 | Record an empty answer and both attempts. |
| Two calls, the first with invalid argument JSON | 2 | 0 | Flag the first call and count the second. Test with and without text. |

Verify that the last turn leaves project files unchanged and never invokes a tool. A blocked request cannot earn credit for inspecting, editing or testing the project. A malformed call in a valid model reply stays in the evaluation. If the evaluator loses a reply or runs a tool on this turn, fix it and repeat the checks before starting the pilot.

### Decide how to request the final answer

Use retained tool descriptions as the candidate policy in the pilot. In the [100-question Qwen4 replay](../13-hidden-cost-of-tool-calling/criteria.md#5-how-to-decide-the-default), this cut prompt processing across seven forced answers from 557 to 50 seconds. Both policies scored 65/100. The Ollama replay always kept the list first. It counted attempted calls directly in all 14 replies and found none.

Verify the effect independently in the restored 27B student's MLX loop before freezing the protocol. Use identical pilot histories, restore the same cache state for each condition and vary which condition runs first. Compare end-to-end latency, empty replies, attempted calls and evidence-supported answers. Measure prompt processing separately only if the MLX runner reports it. The current bridge records the whole request in a single duration. Include cases that reach the turn limit.

Keep the descriptions only if the student repeatedly saves time without losing supported answers or increasing empty replies. Otherwise omit them. Apply one policy across all weights and search widths. If kept, include only the descriptions already available to that arm. Never introduce library tools into a library-off case. Block execution on the final request in both policies and log any attempted calls. This pilot choice adds no condition to the scored evaluation.

Save the state when the student finishes or reaches turn eight. Score that state first. For an unfinished run still within budget, append the final prompt under the frozen policy and score again. For an already finished run, both policies share the outcome. Verify this procedure against independent pilot runs before reusing prefixes. Project-only patch scores must stay identical across policies. A difference means the evaluator needs repair.

| Evaluation | Cases | Student variants | Search settings | Traces | Linked scores |
|---|---:|---:|---:|---:|---:|
| Project only | 20 | 3 | 1 | 60 | 120 |
| Retrieval | 40 | 3 | 2 | 240 | 480 |
| Investigation and repair | 40 | 3 | 2 | 240 | 480 |
| Same combined cases, library off | 20 reused | 3 | 1 | 60 | 120 |
| Total | 100 distinct | | | 600 | 1,200 |

Rotate student order across batches. Key each row by case, student and adapter digests, tool set, corpus, search width and turn policy. Record the runtime, seed and elapsed time. Resume only when the saved configuration matches the frozen settings, including the turn limit and final tool list. Use a fresh results file for each repetition.

Stop on missing or duplicate cells, an invalid checker or an unverified adapter. Retry infrastructure failures under the frozen allowance, retaining the incident record. Keep genuine model failures in the denominator.

## 7. Reading the result

The 1,200 scores share 600 traces. The ten project-only pairs make this stage exploratory. For each teacher, calculate the difference between adapter and base in the fraction of variants solved on each project. A project can contribute −1, −0.5, 0, 0.5 or 1. Average those differences and report percentage points. Also report the share of projects where both variants pass.

Count a project as a win, loss or tie by the sign of its difference. For each adapter report a two-sided exact sign test. Exclude ties only from the test, retain them in the effect estimate and report their count. Under the null, each non-tied project has an equal chance of favoring either setup. Double the smaller binomial tail and cap the result at one. With no non-tied projects report no directional information.

For example, four project wins and six ties give an exact p-value of 0.125. Even a positive bootstrap interval in that example would leave transfer unresolved. The sign test measures consistency of direction and the mean difference measures size. For the latter, report a 95% percentile interval from 10,000 bootstrap draws of whole projects. Keep both variants, all students and all settings together. Use a recorded seed. For other task families resample their independent fixture pairs.

For each teacher, compute the interaction as `(adapter - base) with the extra turn` minus `(adapter - base) without it`. A combined gain can be additive. A positive interaction means the extra turn increased the adapter's advantage. Compare sixteen hits against eight separately at fixed weights and turn policy.

Report tool calls after the first sufficient evidence only when a reviewer can identify that moment. Include unanswered cases, unsupported claims, voluntary stops, forced answers, median and p95 latency and total elapsed seconds divided by successes. Count both the final replies that request tools and the total calls they request. Show failures even if there are no successes.

## 8. Proposed confirmation on new projects

Before making a stronger claim, repeat the primary comparison on 80 new independent projects with two variants each. Freeze the project list before generation. Keep the tools, eight-turn limit, grader and library-off policy fixed. Start from the same restored base and train both adapters again with a second seed. Evaluate the same three student variants without the optional answer turn. That adds 480 traces outside the 600 above. Keep the two studies separate.

The sample size assumes half the projects tie and the adapter wins 75% of the rest. Under those assumptions a two-sided sign test at 0.025 has about 81% power for one adapter. This calculation averages the exact rejection probability over the binomial number of non-tied projects. Smaller advantages or more ties generally reduce power. The estimate covers the sign test alone.

Report both teacher comparisons even if one loses. Use 0.025 per comparison to control the two-test family at 0.05. Claim evidence of improved repair performance for an adapter only if it wins more projects than it loses, its exact p-value meets that threshold and the 95% interval for its average gain is above zero. Otherwise report the estimate and uncertainty. A retrieval gain alone supports a narrower conclusion about familiar tools. Describe a behavior change only when the corresponding trace measure supports it.

## 9. Machine time

Plan for several days of access to one Mac. These estimates use earlier runs and illustrate the scale of the work. The new synthetic tasks have not been timed.

| Work | Basis for planning |
|---|---|
| Restore and convert the student | About ten minutes on the earlier connection, plus verification. |
| Teacher collection | The earlier 20-question library runs took about 10 minutes on Qwen4 and 29 minutes on a fresh Glimmer load with history kept. At those rates the pilot takes about 39 minutes. Each additional 100 attempts per teacher takes about 3.25 hours together. Rejected pairs increase the attempts needed. |
| Train two adapters | One 849-step run took about 9.5 hours including validation. Budget about 19 hours if the new runs have comparable token counts. |
| Student retrieval | At 57 to 143 seconds per question, 240 retrieval traces would take about 3.8 to 9.5 hours. |
| Remaining 360 traces | Time a pilot with project setup, edits, tests and grading. At an illustrative five minutes each these would take 30 hours. |
| Confirmation | Budget separately for the second training seed and 480 repair traces. At the same illustrative rates that adds about 59 hours. |

For example, allowing 100 attempts per teacher after the pilot and five minutes per project trace gives roughly 57 to 63 hours through the first evaluation, before retries and manual review. The number of accepted pairs and training steps could change that total substantially.

The historical times include different final-turn policies. Do not apply the Qwen4 percentage saving to the student. The estimate has no separate allowance for rereading a long prompt. In the pilot, time the first eight turns and the final request separately in each family. Budget the latter as the number of traces times the fraction reaching that request times its mean elapsed seconds. Include any reread in those seconds. When using end-to-end measurements that already include turn nine, do not add it again.

Before committing to the main run, substitute the measured time per accepted teacher pair, training throughput and per-family pilot timings. Include retries and validation. Do not count the two scores from a shared prefix as two full runs.

Date any amendment and record whether results were already visible. Publish only reviewed synthetic fixtures, scoring rules and aggregate measurements. Keep private indexes and raw sessions out of the experiment.
