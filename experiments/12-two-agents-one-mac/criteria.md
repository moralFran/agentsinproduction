# Experiment 12 · Can two local coding agents share one Mac?

**If I start two independent jobs in two terminals, does serving both at once get more working software out of the machine each hour?**

2026-12-21 · Retrospective on a Mac mini M4 Pro with 64 GB of unified memory. We ran each configuration once. The repeated comparison in section 3 is still open.

The [model builds](../10-choosing-a-local-coding-model/criteria.md#model-builds) include the exact Ollama tags. Qwen4 refers to Huihui's community build.

## 1. Terminals and parallel requests

Each terminal starts its own Codex session with a separate project, conversation and deadline. The sessions share Qwen4 Q5_K_M on one Ollama server with a 131,072-token context setting. They never exchange plans or patches. [Experiment 05](../05-one-agent-or-a-team/criteria.md) studied agents working together on one assignment.

`OLLAMA_NUM_PARALLEL` controls how many model requests the server can handle at once. With one slot, a second terminal can still run tests while the first generates text. With two slots, both can generate at once.

The first session ran `data-pipeline`, the second added `log-forensics` and the third added `py-bughunt`. We multiplied each original deadline by the session count. Recovery was available. No session used it.

## 2. What changed at a fixed number of sessions?

| Sessions | Slots | Points in launch order | Slowest run | Total output tokens/s | Minimum free memory | Swap growth |
|---:|---:|---|---:|---:|---:|---:|
| 1 | 1 | 30 | 371 s | 52.6 | 27% | Flat |
| 2 | 1 | 29, 20 | 867 s | 52.5 | 22% | Flat |
| 2 | 2 | 30, 20 | 980 s | 61.2 | 16% | 0.9 GB |
| 3 | 1 | 27, 20, 27 | 880 s | 51.5 | 18% | Flat |
| 3 | 2 | 30, 20, 27 | 1,053 s | 62.0 | 15% | 2.3 GB |
| 3 | 3 | 30, 20, 27 | 1,402 s | 64.3 | 13% | 4.4 GB |

The projects were worth 30, 20 and 27 points. Historical throughput divides total generated tokens, including reasoning, by the longest session duration. Swap growth is relative to the start of that batch.

With two sessions, adding a second slot raised output by 16.6% and lengthened the slowest run by 13%. With three sessions, moving from one to three slots raised output by 24.9% and lengthened the slowest run by 59.3%. The pipeline alone generated between 13,000 and 54,000 tokens across runs. The token counter rewards extra work even when that work changes no tests.

## 3. How to decide whether two slots are worth it

Start with Qwen4 Q5_K_M. Repeat the two-session comparison separately on Muse Glimmer 1.5 and Huihui Qwen3.8-27B if the runner honors both slot settings. Keep one model loaded at a time. In an earlier two-session trial with one slot, Huihui finished the pipeline in 6,284 seconds and timed out on log forensics with full marks in the saved files. No matched two-slot result exists for Huihui.

Use two independent jobs as the main comparison. Give both slot settings the same queue, start times and per-job deadlines. Add a serial run of both jobs as a separate baseline. Freeze the model digest, runtime, effective context, tool permissions, recovery policy and background workload.

Run five paired batches with each setting, alternating which starts first. Rotate which project launches first. Load the model before starting the clock and record load time separately. Verify the active slot count. Use a dedicated runner so a restart cannot interrupt other sessions.

Measure elapsed time from the first submission to the last exit or deadline. Divide the number of jobs that finish on time with full marks by elapsed hours. Include failed jobs in elapsed time. Record the first useful response, queue time, wall time and hidden score per terminal. Sample wired memory, memory pressure and swap throughout each batch. Treat the batch as the comparison unit.

For continuous work, prefer two slots only if completed jobs per hour improve across paired batches without extra timeouts or persistent swap growth. Show the individual differences and any conflicting results. For interactive use, prioritize the wait in the slower terminal. The original measurements support keeping one slot for occasional overlap. They leave the continuous-work decision open.
