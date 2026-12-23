# Experiment 11 · My coding agent stopped early. What did "Continue" fix?

Local results and proposed repeat · December 21, 2026

Two Qwen4 runs resumed after a single continuation and delivered code. Both still missed a hidden check. In two other runs, a cleanup command interrupted the coding client itself.

The evaluator now records attempts and checks the final turn separately from the saved files. The proposed repeat compares recovery under build load and on an idle machine.

[Read the criteria](criteria.md) · [Evaluator changes](criteria.md#3-what-the-repaired-evaluator-does) · [All experiments](../../README.md#planned-experiments)
