# Experiment 15 · How much context can I actually use while debugging?

**At what point does sending more of a repository help an agent fix a bug within my time budget?**

2026-12-21 · The recall and timing measurements are retrospective. The repair test in section 3 has not run.

We used [two different Qwen4 builds from Huihui](../10-choosing-a-local-coding-model/criteria.md#model-builds). Only the 36 GB build ran the largest probes.

## 1. Measure what the runner reads

On a Mac mini M4 Pro with 64 GB of unified memory, we unloaded each model, requested a context size and filled approximately 85% of it with public documentation. The generator estimated four characters per token. It inserted three invented facts at 10%, 50% and 90% of the document chunks. One request asked for all three values with temperature zero, thinking off and an output limit of 200 tokens.

The script checked whether each value occurred anywhere in the answer. One value was a short number. This test can credit a coincidental match or a value assigned to the wrong question. A repeat should require the exact key and value together and include a missing-key control.

| Requested window | Qwen4 Q5_K_M input tokens | Glimmer 1.5 input tokens | Qwen4 input tokens/s | Glimmer input tokens/s | Recall per build |
|---|---:|---:|---:|---:|---:|
| 65,536 | 62,746 | 56,994 | 497.6 | 122.6 | 3/3 |
| 131,072 | 125,445 | 113,809 | 480.5 | 110.4 | 3/3 |
| 262,144 | 248,791 | 224,596 | 452.2 | 92.0 | 3/3 |

Huihui Qwen3.8-27B also found all three facts at each size. Its prompt processing rates were about 80, 61 and 41 tokens/s. At 128K the requests took about four minutes on Qwen4, 17 on Glimmer and 34 on Huihui. Each build ran once per window.

Keep the requested window, the runner's reported window and actual input tokens as separate fields. Glimmer's runner could retain its earlier load settings. We did not establish where it truncates. Record an HTTP error as a failed request. Requests that returned HTTP 400 at 32K provide no recall score.

## 2. What supports the daily setting?

In about 2,034 recorded agent calls, 90% used fewer than 43,000 input tokens. Six exceeded 100,000. The largest reached about 108,000. We kept 131,072 as the daily context setting with Codex compaction configured at 110,000. A full conversation uses many requests. Adding their token totals counts shared history repeatedly.

Only the 36 GB Qwen4 default build ran the 512K and 1M probes. At 1M it processed 992,186 input tokens, recovered all three values and took about 54 minutes. The runner reported 38% on CPU and swap grew by about 7 GB. Those measurements say nothing about how the installed Q5_K_M build would behave at 1M.

## 3. Proposed repair test

Use the three installed builds, Qwen3.8-27B, Qwen4 Q5_K_M and Muse Glimmer 1.5. Start with the same 64K, 128K and 256K requests. Keep the model build, coding client, edit and test tools, time budget and recovery policy fixed within each comparison.

1. Prepare public projects where a symptom in one file depends on a setting or type in another. Include paired versions in which one decisive value changes the required repair. Check that a known patch passes and a plausible wrong patch fails.
2. Keep each project's decisive files available at all three sizes. Vary the amount of distracting code and move the relevant passages between the start, middle and end. Randomize placement and run order. Record which passages actually reached the model.
3. Compare the long prompt with a smaller starting prompt that allows the agent to find files using the same tools. Record extra file reads, compactions, truncation, peak process memory, swap change and elapsed time.

A success requires a finished patch that passes hidden regression checks within the predeclared project deadline. Count timeouts and truncated runs in operational results and show each cause separately. Compare paired successes by project and time per successful repair. Prefer the smallest window that matches the best repair count within budget. Report uncertainty across projects before changing the daily setting.
