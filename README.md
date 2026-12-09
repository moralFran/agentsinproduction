# Agents in Production

Code, data and results behind the videos on the **Agents in Production** YouTube channel: real experiments with
AI agents, run for real, with the numbers you see on screen.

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

Each experiment folder has its own README with how to run it, the question set, the grader(s), the saved raw
answers of every run and a `results.md` with the numbers and their limits.

Secrets never live in this repo: the scripts read the API key from the macOS keychain (`run.sh`), from the
`ANTHROPIC_API_KEY` environment variable, or (experiments 03 to 06) from standard input straight into a cluster Secret;
experiment 04's miner reads its GitHub token from `GH_TOKEN`. Experiment 07's judge gets a Google Cloud access token from `gcloud`; Codex (experiments 07 to 09)
uses its own login, which is never copied into this repo. Experiment 09 reads the Anthropic key from the macOS keychain.

License: MIT.
