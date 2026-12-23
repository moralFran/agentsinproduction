# Experiment 13 · The Hidden Cost of Tool Calling in Local AI Agents

**How much time does a local agent spend reading the same evidence again after it calls a tool?**

2026-12-21, updated 2026-12-23 · Retrospective. On Glimmer, keeping the thinking field cut the time of a fixed replay by 68% on a new load. Keeping the tool descriptions in the last turn made that turn faster on all three models, and we turned it on for two of them.

Everything ran on a Mac mini with an M4 Pro and 64 GB of memory, on macOS 27.2 with Ollama 0.40.25. Times on other machines will differ.

The Qwen4 runs used [Huihui's Q5_K_M build](../10-choosing-a-local-coding-model/criteria.md#model-builds).

## 1. Follow one request

The Python library loop gives Muse Glimmer 1.5 two tools, `search` and `read`. After each tool call it sends back the conversation plus the result. If the prefix matches what the runner has cached, the runner can process just the new tokens.

In the first two runs the loop omitted the model's thinking field from assistant messages with tool calls. The next prompt could then diverge from the cached sequence. The MLX runner tried to restore an earlier prefix. Keeping the field with `LIB_KEEP_THINKING=1` changed that behavior. The underlying reason a restore can fail remains open.

On the first control question, the third request logged a restore warning. A second lookup recovered 4,356 of 4,954 tokens. The runner processed 598. Counting 4,954 tokens as reread would overstate the cost of that warning.

## 2. Reconstruct the three Glimmer runs

Each column covers the same 20 questions once. Off and on refer to `LIB_KEEP_THINKING`. The agent chose its own tool calls. We used the December 21 grading rules throughout.

| Measurement | After benchmark, off | Fresh load, off | Fresh load, on |
|---|---:|---:|---:|
| Parallel slots | 8 | 4 | 2 |
| Projected context at load | 16,384 | 65,536 | 65,536 |
| Wall time | 3,172 s | 2,168 s | 1,765 s |
| Model calls | 59 | 54 | 57 |
| Tool calls | 77 | 72 | 76 |
| Restore warnings | 17 | 13 | 0 |
| Recovered on second lookup | 0 | 6 | 0 |
| Whole prompt processed after warning | 17 | 7 | 0 |
| Previously seen tokens in those full rereads | 179,751 | 63,519 | 0 |
| All prompt tokens processed | 380,307 | 247,171 | 191,182 |
| Automatic score | 19/20 | 19/20 | 20/20 |

Match cache events to each request. Count the final prompt processing total once per call. Exclude intermediate progress updates. Record the earlier prefix actually lost and the lookup that ultimately served the request. Flag ambiguous matches.

The control processed 55,989 more prompt tokens than the last run. The 63,519 repeated tokens measure something different. They count old input within seven control requests. The runs also differed in new input and tool choices.

Wall time fell 31.7% between the first two runs and 18.6% between the fresh loads. The full difference was 44.4%. Parallelism changed every time. We cannot assign that full saving to the history option. We read the disputed question by hand in all three runs. The later 20/20 still depends on automatic grading for 19 answers.

## 3. How to isolate the cost of changing the history

The three runs above differ in parallel slots, disk cache and the searches the model chose. On December 22 we fixed the first two at 2 slots, a window of 65,536 and no disk cache. We then replayed four recorded conversations, 24 model calls on made-up records, with the thinking field kept or omitted. Each setting ran on a new load and after one run of a benchmark, in three blocks of random order.

| Fixed replay on Glimmer | New load, kept | New load, omitted | After benchmark, kept | After benchmark, omitted |
|---|---:|---:|---:|---:|
| Mean time of three blocks | 626 s | 1,977 s | 1,108 s | 1,960 s |
| Mean time reading prompts | 555 s | 1,897 s | 1,038 s | 1,880 s |
| Prompt tokens sent | 243,115 | 241,528 | 243,115 | 241,528 |
| Prompt tokens processed | 66,903 | 236,737 | 130,335 | 236,737 |
| Calls that reused nothing | 1 | 17 | 7 | 17 |
| Replies equal to the recorded ones | 24 | 5 | 15 | 6 |

Keeping the field took 68% less time on a new load and 43% less after the benchmark. Replies and token counts were identical in the three blocks, so the blocks repeat the timing of four conversations. They are not twelve conversations.

After the benchmark, the runs that kept the field reused the cache in all 14 calls that followed an exact repeat of the recorded reply, and in none of the 6 that followed a different one. A replay always sends the recorded reply. A live session sends the reply it just wrote, so the new load is the closer comparison.

We then let Glimmer choose its own searches on the 20 questions of section 2, twice with each setting and from a new load each time.

| Live runs on Glimmer | Kept, run 1 | Kept, run 2 | Omitted, run 1 | Omitted, run 2 |
|---|---:|---:|---:|---:|
| Time | 1,709 s | 1,789 s | 2,558 s | 2,383 s |
| Model calls | 55 | 57 | 58 | 52 |
| Tool calls | 68 | 75 | 69 | 69 |
| Prompt tokens processed | 178,987 | 195,762 | 292,483 | 275,534 |
| Calls that reused nothing | 1 | 1 | 17 | 11 |
| Automatic score | 20/20 | 20/20 | 20/20 | 20/20 |

Keeping the field took 29% less time and processed 34% fewer tokens. One reader read all 80 answers and found the requested point in each. Twenty questions that every run answers cannot show a small difference in quality. Daily use has the disk cache on, and we did not measure the gain there. Why the runner cannot return to a prefix it recognizes remains open.

## 4. What happens on the last turn?

If the model still requests tools on turn eight, the loop returns the results and asks for a final answer. The original loop dropped the tool descriptions on turn nine. That changed the beginning of the prompt. With `LIB_FORCE_KEEP_TOOLS=1` the descriptions stay in place. The loop blocks tool execution on that turn in both conditions.

We matched the runner log to the 20 saved questions by order, starting prompt length and elapsed time. The three Qwen4 Q5_K_M runs had 57, 58 and 68 model calls. The first domain run ended on December 19, local time. Both later runs took place on December 21.

| Qwen4 run | Questions reaching turn nine | Automatic score | All 20 questions | q06 alone | Other 19 |
|---|---|---:|---:|---:|---:|
| Sweep, list dropped | q06 | 19/20 | 589 s | 151 s | 438 s |
| Second run, list dropped | q06 | 18/20 | 685 s | 205 s | 480 s |
| List kept | q04 and q06 | 19/20 | 609 s | 96 s | 513 s |

The runner recorded the following values for the ninth request alone. Reading time excludes answer generation and earlier searches.

| Run and question | Full prompt | Reused tokens | Processed tokens | Reading time | Answer grade |
|---|---:|---:|---:|---:|---|
| Sweep, q06 | 34,892 | 0 | 34,892 | 69.3 s | Fail |
| Second run, q06 | 47,352 | 0 | 47,352 | 97.9 s | Fail |
| List kept, q06 | 40,308 | 33,634 | 6,674 | 14.1 s | Fail |
| List kept, q04 | 31,773 | 28,708 | 3,065 | 6.5 s | Pass |

The largest read with the list kept was 12,316 tokens on the second call of q07. Only q06 reached turn nine in all three runs. The agent used 11, 15 and 12 tool calls on that question. The second run also enabled `LIB_KEEP_THINKING`. The prompts differed before the final turn, so the 109-second difference between the last two q06 runs cannot be attributed entirely to keeping the list.

Glimmer reached the limit in none of its three full runs. A separate two-step probe took 58.3 seconds to process 7,725 tokens with the list dropped. Only 118 tokens were new. With the list kept, Glimmer answered before the limit. The probe provides no matched estimate.

## 5. How to decide the default

### First paired replay

On December 21 we replayed all 100 questions from [Experiment 14](../14-lora-vs-the-agent-loop/criteria.md) on Qwen4 Q5_K_M with `think=false`. For each question the agent gets eight turns. If it answers on its own, both conditions share the answer. If it reaches the limit, the evaluator submits the same history and final instruction twice. Both requests use temperature zero and seed one. Neither can execute another tool.

The evaluator sent the request with the list first, while the original prompt was warm. It then dropped the list without restoring the cache. The two requests shared the same search history, but their starting cache states could differ.

The replay counted attempted calls directly in each reply. The ordinary loop discards them on the last turn. The automatic grader checks a matching answer span, a source path and the absence of a refusal. It cannot verify support for each claim.

Count one complete record per question. Report how often the limit was reached, then compare the final requests within those cases. Report the two overall scores separately. To estimate time under each policy, count the shared loop once and add only that policy's last call. The replay's elapsed time includes both last calls and a half-second logging delay on each.

All 100 questions completed without infrastructure errors. Of the 93 that ended on their own, 64 passed. Only seven required a second version of the final request. We matched all 14 requests to the runner log by prompt length, processed tokens and reading time. Every reply contained text. None requested a tool.

| Qwen4 Q5_K_M | List dropped | List kept |
|---|---:|---:|
| Total prompt tokens across seven final calls | 269,967 | 272,074 |
| Tokens processed by the runner | 269,967 | 23,176 |
| Full rereads | 7/7 | 0/7 |
| Prompt processing time, seven calls | 557 s | 50 s |
| Median prompt processing time | 83.5 s | 8.4 s |
| Empty replies or attempted tool calls | 0/7 | 0/7 |
| Forced answers passing the automatic grader | 1/7 | 1/7 |
| Overall automatic score | 65/100 | 65/100 |
| Estimated time for one policy across 100 questions | 46 min 44 s | 38 min 14 s |

Keeping the list added 301 tokens to each prompt. The runner reused 248,898 tokens across the seven requests. Prompt processing was faster on every pair and took about 91% less time in total. The same question passed and the same six failed.

A review of all seven pairs found that six gave the same substantive answer in different words. In the seventh, both replies said they could not find the requested command. The reply without the list quoted the expected flags from a nearby result, but still failed. Seven pairs give little information about rare changes in answer quality.

The single replay took about 48 minutes because it made both final calls. To estimate either policy alone, we added the shared 2,219 seconds of earlier turns to that policy's final calls and subtracted the half-second logging delay per call. This gives an estimated saving of 8 min 30 s across all 100 questions. The 91% figure applies only to prompt processing on the seven final calls. The estimated overall saving was about 18%.

### A short trial at the interactive thinking level

`make agent-lib` uses `think=low`. We tried that setting on the first ten questions with a two-turn limit to provoke more forced answers. Three questions reached the limit. Keeping the list reduced prompt processing across those three replies from 32,352 tokens in 63.6 seconds to 14,233 tokens in 29.3 seconds. All three answers failed under both policies. The model returned text each time and requested no tools with the list kept.

This trial used the same fixed order and final decoding settings as the replay. We verified the timings against the printed results and runner log. The temporary file with individual answers was lost.

### The full replay at the interactive thinking level

On December 22 we ran all 100 questions on Qwen4 with `think=low`, once with the loop's eight turns and once with a limit of two to provoke more forced answers. Pass counts come from the automatic grader.

| Qwen4 at `low` | Eight turns, list kept | Eight turns, list dropped | Two turns, list kept | Two turns, list dropped |
|---|---:|---:|---:|---:|
| Questions reaching the limit | 5 | the same 5 | 31 | the same 31 |
| Prompt tokens in the final calls | 216,214 | 214,709 | 352,564 | 343,233 |
| Tokens processed | 81,300 | 214,709 | 128,518 | 343,233 |
| Prompt processing time | 172 s | 444 s | 272 s | 692 s |
| Forced answers passing | 1 | 1 | 17 | 16 |
| Correct when read by hand | 3 | 2 | 21 | 19 |
| Correct and supported by retrieved text | 1 | 1 | 17 | 17 |
| Empty replies | 0 | 0 | 1 | 0 |
| Overall automatic score | 67/100 | 67/100 | 71/100 | 70/100 |
| Estimated time for one policy | 2,722 s | 2,992 s | 2,214 s | 2,666 s |

At eight turns the list saved 9% of the evaluation, against 18% with `think=false`. Fewer questions reached the limit. The one empty reply at two turns was a search request, which the loop does not run on the last turn.

#### When the question no longer fits

One of the five long histories outgrew the 65,536-token window. For the final call, Ollama dropped the three oldest messages after the system prompt, including the question. Its log at the default level has no line about it.

The model still wrote an answer under both policies. Both stayed on the subject, which later searches in the history showed, and both were wrong. Nothing in the reply told the user that the question was missing. Both policies also read the whole prompt again, in 133 seconds. The loop has no guard for this.

#### Which call runs first

The replay always makes the call with the list first. To check the order, we made both calls in both orders from the five saved histories, each order on a new load after a warm-up request. Each policy processed the same number of tokens in either position. Summed over the five questions, the times differed by less than 1%.

### Huihui and Glimmer

On December 23 we ran 30 questions at `low` on each model. Only one of the 60 runs reached eight turns. We therefore cut ten finished histories per model after two turns and made both final calls from each.

| Ten cut histories per model | Huihui, kept | Huihui, dropped | Glimmer, kept | Glimmer, dropped |
|---|---:|---:|---:|---:|
| Prompt tokens in the final calls | 75,504 | 71,394 | 101,425 | 94,825 |
| Tokens processed | 27,607 | 71,394 | 41,324 | 93,389 |
| Prompt processing time | 276 s | 691 s | 316 s | 698 s |
| Whole call, reading and writing | 456 s | 903 s | 377 s | 761 s |
| Automatic passes | 3 | 2 | 4 | 4 |

The list made all 20 pairs faster. Two histories per model were also run in both orders, and each call processed the same number of tokens in either position. All 40 answers were complete and none requested a tool.

One reader found the same conclusion in 19 of 20 pairs. In the exception, on Glimmer, the search results lacked the expected link. Without the list the model said it had found nothing. With the list it blamed an unrelated issue. The grader failed both, but the first answer is better. The grader also passed one Huihui pair that named the expected command only to say it could not do the job.

The one question that reached eight turns by itself was on Huihui. The final call took 25 seconds with the list and 200 without it, and both answers were right.

The 20 pairs cover 13 different questions. Ten pairs per model would show a large loss of quality and could miss a small one. A cut after two turns is artificial. We did not run the 100-question stage on these two models.

## 6. Where the settings apply

The defaults of the standalone library loop since December 23:

| Model | Keep thinking with tool calls (`LIB_KEEP_THINKING`) | Keep tool descriptions on the final turn (`LIB_FORCE_KEEP_TOOLS`) |
|---|---|---|
| Qwen4 | Off | On |
| Huihui Qwen3.8-27B | Off | On |
| Muse Glimmer | On | Off |
| Other models | Off | Off |

Glimmer never reached the limit in 30 questions, and its one pair with different conclusions was better without the list. Its second setting stays off for those two reasons.

The loop looks for `qwen4`, `qwen3.8-abliterated` or `glimmer` in the model name, ignoring case. Other Qwen4 quantizations inherit the setting. We ran the replay only on Q5_K_M.

Set either variable to `0` or `1` to override it. To reproduce the baseline with both options off, set `LIB_KEEP_THINKING=0 LIB_FORCE_KEEP_TOOLS=0` and match the recorded search width, turn limit and context. Check the settings for each run before comparing times.

These defaults apply to `make agent-lib` and evaluations that call the same loop. Codex manages its own history in `make agent` and `make task`. A library lookup from Codex does not invoke the loop. We saw no restore warnings in eleven Glimmer agent runs.

[Experiment 06](../06-long-sessions-and-the-cache/criteria.md) covers the earlier long-session cache study.

The first setting matters only when a model returns thinking next to a tool call. We counted that in the API replies.

| Replies with a tool call | Total | With thinking |
|---|---:|---:|
| Qwen4, `low`, 10 questions | 22 | 12 |
| Qwen4, `think=false`, 10 questions | 20 | 0 |
| Huihui, `low`, 30 questions | 62 | 62 |
| Huihui, `think=false`, 10 questions | 22 | 0 |
| Glimmer, `low`, 30 questions | 58 | 58 |

An earlier check of two Qwen4 calls had found none and was too small. Omitting the field costs these two models almost no cache. After a reply with thinking, the runner recovered 99.9% of the earlier prompt on Qwen4 and on Huihui. We did not measure whether keeping the field changes their answers.

Track runner memory separately. In the control it rose from 20.7 GiB at minute two to 35.2 GiB at minute 36. That trace establishes neither a leak nor an upper bound. Publish only counts, timings and synthetic examples. Keep prompts, private evidence and model reasoning out of the report.

## 7. Run it

The scripts are the ones we ran, with a neutral system prompt and tool description. They need macOS, Ollama with the three models, `embeddinggemma`, Docker and a Python environment with `numpy`. They expect `OLLAMA_CONTEXT_LENGTH=131072`.

**Use a machine that nobody else is using.** The three shell scripts unload every model from Ollama, including one that another program is using. `history_blocks.sh` and `replay_tools.sh` also restart Ollama with other settings and restore them at the end. The lock file covers only this folder, so it cannot see another copy or another program. The scripts stop until you set `OLLAMA_EXCLUSIVE=yes`, and they stop if a container with `agent` in its name is running.

```
python3 -m venv .venv
.venv/bin/pip install numpy
python3 library/make_example.py
cd evals
export OLLAMA_EXCLUSIVE=yes
./replay_low.sh
./history_blocks.sh
./replay_tools.sh probe
./replay_tools.sh pilot
./replay_tools.sh mid
```

| Script | Measures |
|---|---|
| `evals/forced_answer_replay.py` | The final call with the list kept and dropped (section 5) |
| `evals/replay_low.sh` | Qwen4 at `low`, eight turns, order check, two turns |
| `evals/replay_tools.sh` | Thinking counts, then Huihui and Glimmer |
| `evals/history_replay.py`, `evals/history_blocks.sh` | The thinking field kept or omitted (section 3) |
| `evals/replay_summary.py` | Totals of a result file |

`check_history_blocks.sh`, `check_replay_low.sh`, `check_replay_tools.sh`, `check_replay.py` and `test_agent_settings.py` test the scripts against stand-ins and load no model. Run them one at a time, after `make_example.py`.

`make_example.py` writes a made-up library with 100 questions. It stops if `library.db`, `heldout-questions.jsonl` or `domain.jsonl` exists, and `--force` replaces them. A rerun of a replay continues its file only with the same questions and settings. `history_blocks.sh` skips a finished condition only if the conversations, questions, scripts and settings are still the ones it ran with. Our own library and questions are private, so your scores and times will differ from the tables. The made-up library has no embeddings and its search uses keywords alone. `bench/bench.py` replaces our private benchmark with 20 short requests. We ran a short test of this copy on Qwen4 and did not repeat the experiment on the made-up library.

Result files hold whole prompts and model reasoning. Keep them out of a public repository if you point the scripts at your own documents.
