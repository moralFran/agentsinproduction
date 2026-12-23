# Experiment 16 · What goes online when I run a local coding agent?

**When inference runs on my Mac, which network requests come from the coding client before the task needs a network connection?**

2026-12-21 · The observations cover Codex 0.177.4 with Qwen4 Q5_K_M. A comparison with a second coding client and a custom harness is planned.

**Build or adopt?** If a small harness gives us tighter control over network traffic and tool calls, how many hours of engineering and maintenance would that control be worth?

The [model builds](../10-choosing-a-local-coding-model/criteria.md#model-builds) include the exact Ollama tags. Qwen4 refers to Huihui's community build.

## 1. Observe one ordinary session

Codex ran in a container. A local recorder forwarded model requests to Ollama on the same Mac. The proxy logged allowed and denied requests. The task asked the agent to run `sleep 75` once and reply `OK`. The pause left time for periodic activity. Neither the command nor the answer required an external service.

We ran three short sessions in sequence, changing one setting at a time. The proxy policy stayed fixed.

| Codex configuration | Denied attempts to metrics host | Established tunnels to code host | Local model calls |
|---|---:|---:|---:|
| Original | 2 | 2 | 3 |
| Analytics disabled | 0 | 2 | 3 |
| Analytics and plugins disabled | 0 | 0 | 3 |

The original session received about 52 KB and 29.7 MB through the two tunnels. The denied attempts disappeared after we disabled analytics. The tunnels disappeared after we also disabled plugins. One session per condition leaves cache state and order as alternative explanations. We did not measure the effect of the interactive update check.

In a separate five-day log the proxy denied 1,012 attempts to the same metrics host. That window covered other activity. It provides no per-session rate.

## 2. What can a proxy record establish?

| Observation | Interpretation |
|---|---|
| Proxy denial | The client tried a destination. The proxy refused that request. |
| Established encrypted tunnel | The proxy connected to the destination. Byte counts and duration describe the connection. The payload remains unknown. |
| Local inference or embedding request | A local service received work. Count these requests separately from external traffic. |
| Aborted request | The exchange ended early. Keep its proxy status and bytes, even if a response had started. |
| Unknown agent | The collector lacks a reliable container identity for that time interval. Leave the row unassigned. |

A completed-request log can miss an open connection at the end of a session. Check live connections and allow for log flush before closing the observation window. A reused container address alone cannot establish identity. Keep unattributed traffic visible in the totals.

## 3. Proposed comparison of three ways to run the same model

Use Qwen4 Q5_K_M for Codex, a second coding client and a minimal harness built from the local Python loop. The existing loop only searches and reads the library. It still needs tools that can edit and test a project. For the traffic comparison, expose the same 75-second wait as a fixed local check to all three clients. Verify each client actually uses the same local endpoint and supports the task. Record unsupported combinations separately. Add Muse Glimmer 1.5 and Huihui Qwen3.8-27B as within-client repeats to see whether a model change alters tool use or session duration.

Use an isolated test profile with a synthetic project and no personal credentials. Keep the same proxy rules, local services and clock across conditions. Record the client version, effective settings, available tools and whether the profile starts empty or warm. Keep unrelated sessions out of the measurement window.

- Measure an idle container first. Run the same 75-second task with a fresh profile and then with a warm one.
- Within each client, vary analytics and plugin settings independently where supported. Randomize the configuration order and repeat each condition three times. Keep interactive startup separate from batch execution.
- Verify one sleep command, the expected reply and local model calls. Count a client that failed to start as a setup failure. A quiet log from a broken session cannot count as a successful configuration.

Report successful external connections per completed task, denied attempts, received bytes and local calls. Include a fixed observation period and the full session time so a slower model does not appear noisier simply because it ran longer. Show the fraction of sessions that finished with no observed external connections.

For publication, use aggregate counts and synthetic dashboard rows. Omit raw logs, prompts, addresses, headers, profile paths and payloads. Limit conclusions to the traffic visible from the measured container under the recorded rules.

## 4. How much of a harness would we have to build?

First measure each established client with its documented defaults and with optional background services disabled where supported. Choose the working configuration with the fewest external connections for each client before opening the engineering scores. If configuration alone meets the network requirement, credit that result before writing any new tools.

| Candidate | What we can reuse | What we pay for |
|---|---|---|
| Codex | Existing container integration, project tools, session handling and recovery wrapper | Configuration, integration fixes and review after upgrades |
| Second coding client | Existing client, tool execution and history management | Local endpoint compatibility, configuration and any missing integration |
| Custom Python loop | Local model endpoint, container, proxy, recorder and hidden grader | Tool schemas, edits, history limits, timeouts, error handling, resumption, logging and tests |

Limit the prototype to one configuration file, a model adapter, a bounded tool loop and four operations. It can list project files, read selected lines, apply a patch and run a project check. The existing container enforces the same workspace and network policy for all clients. The client records action results, exit reasons and timings. Leave plugin support, a terminal UI and multiple cooperating agents out of the prototype.

A narrow tool set may reduce prompt size or background traffic. It may also cost more turns or leave jobs unfinished. Measure each outcome. Do not credit a feature that the prototype omits as an efficiency gain when the task requires it.

## 5. Can each client deliver the same work?

The following stages and sample sizes are proposals. Use the compatibility check before collecting any new traffic measurements.

1. **Compatibility.** On each client, verify a local call, a file read, a small edit and a test with a known outcome. Use a clean container and the same model digest. Record any required external dependency. If a client cannot complete this check locally, report the limitation and leave its engineering score blank.
2. **Pilot.** Use Qwen4 on a debugging task, a small implementation and a log diagnosis. Include a failing test that the agent must correct. Test a tool error and an interrupted session separately. Verify trace completeness and recovery before scaling up. Track hours spent on each client from the first setup step. Stop at the pilot if the custom loop cannot meet the required capabilities within a development budget set in advance. A failed pilot is a result worth reporting.
3. **Matched runs.** Give all working clients the eight projects from [Experiment 10](../10-choosing-a-local-coding-model/criteria.md), three times each in randomized order. Use clean copies, the same task text, model, context setting, deadlines and external checks. This is 72 runs if all three clients qualify. Use equivalent permissions. Record differences in built-in prompts, tools, history compaction and retries. The comparison measures each complete system.
4. **Model dependence.** Repeat the pilot tasks on Muse Glimmer 1.5 and Huihui Qwen3.8-27B. Keep results separate by model. If the client ranking changes, repeat the affected comparison before generalizing beyond Qwen4.

Count a delivered project only if the turn finishes on time, the hidden checks all pass and no human rescue was needed. Score the files at timeout separately. Report paired wins and losses by project, total elapsed time per delivery, operator minutes, tool errors, retries, input tokens processed, peak memory and external connections. Count all time spent on failed runs. A smaller prompt or quieter startup alone cannot establish that a client works better.

## 6. When would owning the harness pay off?

Compare the prototype against the best configured existing client that satisfies the same requirements. Count setup, implementation, debugging, tests, documentation and upgrade work for each. Measure maintenance through at least one runtime or client update. Until then, give a range of estimates for monthly maintenance.

Use hours throughout. Let H be the extra one-time work for the custom harness, N the expected jobs per month, S the average operator hours saved per job and M the extra monthly maintenance. Include manual fixes and reruns in operator time. Track unattended model time separately.

- Monthly hours saved = `N × S - M`.
- Months to break even = `H / (N × S - M)` when monthly savings are positive. With zero or negative savings there is no time-based payback.
- For example, 24 hours to build, 100 jobs a month, three minutes saved per job and two hours of monthly upkeep would recover the investment in eight months. These inputs are hypothetical.

Before timing the pilot, choose a payback horizon and list mandatory capabilities. Keep an existing client if it meets the network requirements and the prototype delivers fewer correct jobs or cannot repay the effort within that horizon. Consider the custom loop for a narrower workload if it meets a requirement neither client can satisfy or matches delivery quality with a credible payback. Report a mixed or uncertain result when the choice depends on a single project or an unmeasured maintenance estimate.
