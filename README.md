# Agents in Production

Code, data and results for the **Agents in Production** YouTube channel, with [plans for upcoming experiments](#planned-experiments).

## Published work

| # | Video | Folder |
|---|---|---|
| 01 | [My AI agent eval reported a regression that didn't exist (540 runs, 1 word)](https://youtu.be/GPKgb4FtGU4) | [`experiments/01-the-eval-that-lied`](experiments/01-the-eval-that-lied) |
| 02 | [I poisoned my AI agent's docs. My tests didn't notice.](https://youtu.be/wfrVLXcVJLo) (Nov 12, 2026) | [`experiments/02-poisoned-docs`](experiments/02-poisoned-docs) |
| 03 | [If your coding agent gets prompt-injected, what can it reach? (Kata Containers test)](https://youtu.be/j1266kVFuGo) (Nov 18, 2026) | [`experiments/03-sandbox-boundaries`](experiments/03-sandbox-boundaries) |
| 04 | [My coding agent turned 30 red builds green. 22 were real fixes.](https://youtu.be/jEcm3vFRfZE) (Nov 19, 2026) | [`experiments/04-ci-failures`](experiments/04-ci-failures) |
| 05 | [One agent or a team? I re-ran 8 real tasks from my app both ways](https://youtu.be/kcjKx-IvSmw) (Nov 25, 2026) | [`experiments/05-one-agent-or-a-team`](experiments/05-one-agent-or-a-team) |
| 06 | [97% of my agent's input came from cache. Here's what silently breaks it](https://youtu.be/kLmu8IqInwA) (Nov 29, 2026) | [`experiments/06-long-sessions-and-the-cache`](experiments/06-long-sessions-and-the-cache) |
| 07 | [Which AI PR Review Workflow Actually Catches Bugs?](https://youtu.be/7yORrqSTH34) (Dec 7, 2026) | [`experiments/07-pr-review-workflows`](experiments/07-pr-review-workflows) |
| 08 | Two AI Agents Fixed a COBOL Bug. Their New Tests Missed It Coming Back. (no video: the experiment stays here as a record) | [`experiments/08-cobol-agents-and-their-tests`](experiments/08-cobol-agents-and-their-tests) |
| 09 | [Should You Train a Small Model, or Just Write a Better Prompt?](https://youtu.be/_qnXeDmS5aE) (Dec 9, 2026) | [`experiments/09-small-model-or-a-better-prompt`](experiments/09-small-model-or-a-better-prompt) |

## Planned experiments

Experiment 13 is complete and its folder has the results, the scripts and a generator for made-up questions. Its video is pending. Experiments 10 to 12 and 14 to 16 describe local measurements and propose controlled repeats. Experiment 17 is a new study. Experiment 19 will draw on records from building and using the private server. Each folder has a short README and a `criteria.md` with the design and limits. The folders in this table contain no private prompts or raw transcripts, and only experiment 13 has scripts to run.

| # | Experiment | Status |
|---|---|---|
| 10 | [How Do You Choose a Local Model for a Coding Agent?](experiments/10-choosing-a-local-coding-model/README.md) | Planned repeat |
| 11 | [My coding agent stopped early. What did "Continue" fix?](experiments/11-recovering-early-stops/README.md) | Planned repeat |
| 12 | [Can two local coding agents share one Mac?](experiments/12-two-agents-one-mac/README.md) | Planned repeat |
| 13 | [The Hidden Cost of Tool Calling in Local AI Agents](experiments/13-hidden-cost-of-tool-calling/README.md) | Completed · Video pending |
| 14 | [I lowered validation loss by 24%. Did my agent get better?](experiments/14-lora-vs-the-agent-loop/README.md) | Planned repeat |
| 15 | [How much context can I actually use while debugging?](experiments/15-context-for-debugging/README.md) | Planned repeat |
| 16 | [What goes online when I run a local coding agent?](experiments/16-local-agent-network-traffic/README.md) | Planned repeat |
| 17 | [Can you teach a small model to be a better agent?](experiments/17-knowledge-distillation-for-agents/README.md) | Planned, no runs yet |
| 19 | [Can You Run Your Own Private AI Inference Service at Home?](experiments/19-private-inference-at-home/README.md) | Future retrospective |

## Running published experiments

See each published experiment's README for its setup, available fixtures, graders and results.

Secrets never live in this repo: the scripts read the API key from the macOS keychain (`run.sh`), from the
`ANTHROPIC_API_KEY` environment variable, or (experiments 03 to 06) from standard input straight into a cluster Secret;
experiment 04's miner reads its GitHub token from `GH_TOKEN`. Experiment 07's judge gets a Google Cloud access token from `gcloud`; Codex (experiments 07 to 09)
uses its own login, which is never copied into this repo. Experiment 09 reads the Anthropic key from the macOS keychain.

License: MIT.
