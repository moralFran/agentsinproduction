# Experiment 11 · My coding agent stopped early. What did "Continue" fix?

**When Codex stops after planning, does a second prompt help it deliver a correct implementation within the original deadline?**

2026-12-21 · Retrospective. The evaluator changed after the runs below. Section 3 describes the implemented fixes. Section 4 proposes the next comparison.

The [model builds](../10-choosing-a-local-coding-model/criteria.md#model-builds) include the exact Ollama tags. Qwen4 refers to Huihui's community build.

## 1. What counts as a stop?

The task was to implement a Go rate limiter. Codex had 50 minutes in a fresh container. A separate Docker container repeated a large offline Go build with a fresh build cache while the agent worked. Two runs of Qwen4 Q5_K_M alone scored 29/30 each.

In three loaded runs the last model response contained only reasoning. Codex closed its turn without a message or another command. It left no implementation. A completed turn can still leave the user with no work.

Record four outcomes for each run.

| Outcome | Evidence |
|---|---|
| Delivered | A review of the saved diff finds an implementation of the requested behavior. Ignore plans, scratch files and formatting alone. |
| Finished | The final turn completed, the CLI and container exited successfully and the deadline held. |
| Correct | The saved project earns 30/30 on the hidden checks. |
| Resumed | The harness sent a continuation. Record its time, the attempt number and the state of the files beforehand. |

A submitted patch can pass every check even when the last turn was interrupted. A completed turn can still leave a failing patch. The main outcome for an unattended job is a finished run with a correct implementation.

## 2. What did the original runs show?

| Model under build load | Recovery | Delivered | Perfect | Interrupted during cleanup | Runs resumed |
|---|---|---:|---:|---:|---:|
| Qwen4 Q5_K_M | Off | 3/6 | 1/6 | 1/6 | 0 |
| Qwen4 Q5_K_M | Up to twice | 5/5 | 0/5 | 1/5 | 2 |
| Muse Glimmer 1.5 | Up to twice | 3/3 | 3/3 | 0/3 | 0 |

Without recovery, two of three Qwen4 runs stopped early before we added an instruction to act through tools. One of three stopped early after the change. Keep those groups visible.

Both Qwen4 runs that resumed wrote code after one prompt. All five recovery-enabled runs scored 29/30. Four finished their last turn. We saw two recoveries and no perfect submission in that group. Comparing five runs to six cannot tell us how often recovery will help on another task.

In each Qwen4 group, one cleanup command matched the project name in Codex's own command line and interrupted it. Both worktrees scored 29/30. One transcript still reported a token count. The original evaluator did not record the CLI's exit code. Keep both rows in the historical totals and flag them.

## 3. What the repaired evaluator does

The December 21 self-test passed 89 checks with a stand-in CLI and no model or container. A live container test verified that cleanup no longer interrupted the agent. A timed run kept its events, and the short `lru` task passed with recovery both off and on. The historical scores above still come from the earlier evaluator.

The evaluator passes the task through stdin and streams events to disk. Each attempt has a separate exit code and turn status. A deadline leaves the interrupted attempt's exit code null.

The evaluator resumes only after a successful CLI exit and a completed turn that ended in reasoning or had no completed item. An explicit answer, a nonzero exit, an interruption or a timeout cannot trigger recovery. It sends `Continue: write the files and run the checks.` in the same session and container. Both continuations share the original deadline.

The evaluator stops on a failed container launch, a run without a CLI event or an invalid grader score. These count as infrastructure errors. After a valid start, it marks timeouts as unfinished and grades the saved files.

### Interrupted edits

A December 21 offline check exposed one gap after the 89 checks above. Two simulated runs wrote the same file and exited with code 143 before the turn ended. With a completed `command_execution` event the evaluator scored the saved file and marked the run unfinished. With only a completed `file_change` event it stopped as an infrastructure failure and wrote no row. Its startup check counts completed shell commands and misses that edit.

Of 106 saved logs inspected, 35 contained parseable completed-item events. None of those events was a `file_change`. The remaining logs cannot rule out the case. Leave the historical totals unchanged.

Before the repeat, require a regression test in which both interrupted runs retain identical file scores, remain unfinished and receive no continuation. Preserve zero shell commands for the edit-only run. A launch failure without a client event must still produce no score.

## 4. Proposed repeat

Repeat the interrupted conditions with new IDs. Rerun any infrastructure failure after repair and retain the incident record. For a fresh comparison, cross idle and build load with recovery off and on. Run the same four conditions separately for Qwen4 Q5_K_M, Muse Glimmer 1.5 and Huihui Qwen3.8-27B. Freeze the instructions, build digests, task limits and build image. Include another project. Randomize the four conditions within each task and repeat each block five times.

Compare finished perfect submissions first, then delivery, early stops, time spent after a resume and build slowdown. Report the fraction rescued among eligible stops separately from success across all assigned runs. Keep the old and repaired evaluator results separate.
