# Experiment 19 · Can You Run Your Own Private AI Inference Service at Home?

Future retrospective · No remote service results yet

Can I use a coding agent on a second Mac and ask a question from my phone while my 64 GB Mac mini runs a build and serves both clients?

I will build and test the server separately. After using it for everyday work, I will review the logs and engineering notes to see when it helped, when I had to wait and which changes made a difference.

![Proposed design. Tailscale forwards encrypted traffic to a Go gateway. Both ends verify certificates. The gateway checks a separate key before queuing a request for the local model.](architecture.svg)

[Open the diagram](architecture.svg) · [How to review the evidence later](criteria.md) · [All experiments](../../README.md#planned-experiments)
