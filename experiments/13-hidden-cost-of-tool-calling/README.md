# Experiment 13 · The Hidden Cost of Tool Calling in Local AI Agents

Completed · Video pending · December 21 to 23, 2026

A local agent can spend more time reading its own history again than writing. Two settings of our Python loop changed that.

| Setting | Tested on | Result |
|---|---|---|
| Send the model's thinking back with its tool calls | Muse Glimmer 1.5 | 68% less time in a fixed replay on a new load, 29% less in live runs |
| Keep the tool descriptions in the forced last turn | Qwen4 Q5_K_M | 9% less time over 100 questions at `low` and 18% with thinking off. Neither setting changed the automatic score within its comparison |
| Keep the tool descriptions in the forced last turn | Huihui Qwen3.8-27B and Glimmer | About half the time per final call in ten cut histories per model |

The live runs on Glimmer had the disk cache off. Everything ran on a Mac mini with an M4 Pro and 64 GB of memory, on Ollama 0.40.25.

**The agent answered a question it could no longer see.** When one history outgrew the context window, Ollama dropped the oldest messages, including the question. The agent still answered, on the right subject and wrongly, with no sign that anything was missing. [What happened](criteria.md#when-the-question-no-longer-fits)

We keep the thinking field for Glimmer and the tool descriptions for Qwen4 and Huihui. Few questions reach the last turn. On Qwen4 at `low`, keeping the tool descriptions saved about 54 seconds per forced answer on average. The samples are small, and one Glimmer answer was worse with the descriptions kept.

[Read the criteria and results](criteria.md) · [Final-turn measurements](criteria.md#5-how-to-decide-the-default) · [Defaults](criteria.md#6-where-the-settings-apply) · [Run it](criteria.md#7-run-it) · [All experiments](../../README.md)
