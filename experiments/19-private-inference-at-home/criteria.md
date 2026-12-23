# Experiment 19 · Can You Run Your Own Private AI Inference Service at Home?

**What happened when the Mac I use for builds also became a private inference server?**

Future retrospective · December 23, 2026. This study starts after I have built the server, tested it and used it for everyday work.

## Start with what already exists

Take an inventory of saved logs, configuration snapshots, fixes and engineering notes. Record the period each source covers, gaps, model digest, runtime, context, slot count and cache policy where known. Preserve the original records privately.

| Evidence | What it can establish | What remains open |
|---|---|---|
| [Model selection](../10-choosing-a-local-coding-model/criteria.md) and [context measurements](../15-context-for-debugging/criteria.md) | Why Qwen4, Glimmer and Huihui were available on a 64 GB Mac | What a remote client actually experienced |
| [Two local sessions](../12-two-agents-one-mac/criteria.md) | In one run a second slot raised aggregate output by 16.6% and lengthened the slower job by 13% | How a phone request fared behind a long stream |
| [Tool calls and cache](../13-hidden-cost-of-tool-calling/criteria.md) | The effect of history and prompt reuse under the recorded conditions | Whether the remote client's prompts and cache behavior matched |
| [Client traffic](../16-local-agent-network-traffic/criteria.md) | Which connections the earlier proxy observed | Which protections the deployed service actually enforced |
| Server and client records from daily use | Queue time, client wait, cancellations, failures, recovery and changes in behavior across releases | User experience during gaps in logging |

## Reconstruct real sessions

Pick a continuous period with known coverage before inspecting the best and worst requests. Separate simulations, local integration, private remote checks and everyday traffic. State how many requests, devices, days and software versions the evidence covers. Count busy replies, failed switches and interrupted streams even when a retry later succeeded.

- For each request with both records, match the client and server by request ID. Use the client's elapsed time to first visible text or a complete tool call. Distinguish queue wait, model loading and generation. Keep unmatched rows visible.
- Look for a short request behind a long one. Show what the user experienced and whether the gateway waited, refused the request or changed models. Include the before-and-after records if a fix followed.
- Match build windows to host samples. Compare like workloads when available. Separate timeouts, pauses, sleep and periods without client probes. Missing logs cannot establish uptime.
- For one change that mattered, reconstruct the symptom, original assumption, fix and outcome from dated notes. Report what else changed between observations. A successful stream alone says nothing about whether the code passed its tests.
- Check whether access to the private network alone was enough to start a request. Review test records for missing, mismatched and revoked credentials. Distinguish verified controls from assumptions in the [proposed design](architecture.svg).

## Decide what the evidence supports

Use the logs we already have before scheduling any new measurements. If a specific gap changes the conclusion, propose the smallest follow-up and report it separately. Never require a new benchmark battery to ship the server.

Explain when the Mac was useful as a shared server, what interrupted the owner's work and which settings survived real use. Report latency distributions only with their sample sizes. Keep energy measurements optional and local. Publish reviewed aggregates and sanitized examples. Keep private prompts, keys, certificate identifiers, hostnames and raw logs off the public repository.
