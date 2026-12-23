# Experiment 10 · How Do You Choose a Local Model for a Coding Agent?

**Can a short benchmark predict how a coding agent performs on software engineering tasks?**

2026-12-21 · Retrospective. We knew the project scores when we wrote these criteria. The prediction test in section 4 is a proposal for new data.

## 1. Which build would you pick before seeing the projects?

The first shortlist had three Qwen3.8-27B builds and one 31B Gemma build. Gemma led the short benchmark with 36/40. It averaged 11.8 output tokens/s and scored 16/20 with the library. We chose Huihui for its speed. Gemma never ran the eight projects, so we cannot say how it would have ranked there.

The plain RVN build generated 13.7 tokens/s. A second file with multi-token prediction reached 23.6, close to Huihui's 25.6. Keep that comparison separate from the later sweep. The runtime changed from Ollama 0.40.10 to 0.40.25.

All three Qwen4 entries in the later comparison use Huihui's community modifications to the weights. The [build records](#model-builds) identify each tag and the hashes we could recover. The later benchmark requested `think: false` for all five builds. Glimmer still generated reasoning, so the same request setting left the models with different reasoning behavior. In the Codex project runs, Glimmer used its default `xhigh` setting.

On a Mac mini M4 Pro with 64 GB of unified memory, five builds ran the same 20 short tasks twice. Each run had five tool checks, eight Python or Go problems, five triage tasks and two repairs. A pass earns one point. Output speed is the mean of per-task rates. The last column measures prompt processing in a separate recall test.

| Build | Runs out of 20 | Total /40 | Output tokens/s | Library /20 | Input tokens/s at 128K |
|---|---|---:|---:|---:|---:|
| Huihui Qwen3.8-27B | 16, 16 | 32 | 25.7 | 20 | 60.7 |
| Qwen4 35B-A3B Q3_K_XL | 17, 15 | 32 | 81.1 | 18 | 502.1 |
| Qwen4 default tag, 36 GB | 13, 16 | 29 | 79.5 | 19 | 495.3 |
| Qwen4 Q5_K_M, 43 GB | 15, 18 | 33 | 76.1 | 19 | 480.5 |
| Muse Glimmer 1.5 | 16, 19 | 35 | 44.1 | 19 | 110.4 |

The library used a Python loop with search and read tools. We rescored the original answers under the December 21 rules and read both finalists' answers by hand. Keep these questions separate from coding scores. Glimmer's two-point lead over Q5_K_M came entirely from tool checks, 10/10 against 8/10. Each scored 12/16 on coding, 9/10 on triage and 4/4 on repairs.

## 2. What happened when Codex had to deliver working files?

Three builds ran eight projects once each in isolated containers. Each project had starting files, hidden checks, a reference solution and a deliberately wrong solution. Verify that the reference gets full marks and the wrong solution loses points. Score the files at exit or at the 45 to 60 minute deadline. Record whether the agent finished separately.

| Project | Maximum | Huihui | Qwen4 Q5_K_M | Glimmer |
|---|---:|---:|---:|---:|
| `data-pipeline` | 30 | 30 | 29 | 30 |
| `go-configmerge` | 29 | 29 | 29 | 29 |
| `go-ratelimit` | 30 | 0 | 29 | 30 |
| `interp-staged` | 40 | 40 | 40 | 40 |
| `log-forensics` | 20 | 20 | 20 | 20 |
| `py-bughunt` | 27 | 27 | 27 | 27 |
| `py-ledger` | 30 | 30 | 30 | 30 |
| `shell-rotate` | 25 | 25 | 25 | 25 |
| Total points | 231 | 201 | 229 | 231 |
| Projects at full marks | 8 | 7 | 6 | 8 |
| Timeouts | | 3 | 0 | 0 |
| Elapsed time | | 305 min 54 s | 68 min 12 s | 136 min 17 s |

The benchmark ranked these three builds in the same order as total points. Counting perfect projects puts Huihui ahead of Qwen4. Requiring the agent to finish as well puts Huihui back behind it. Two perfect Huihui submissions came from timeouts. Its third timeout left the starter files untouched.

Qwen4 missed a time zone case and a case sensitivity check. It finished seven projects faster than Glimmer. Glimmer could resume twice and never did. Huihui and Qwen4 ran without recovery. The 231 points come from eight projects. Treat each project as one observation.

## 3. Which choice did the measurements support?

We kept Qwen4 for interactive debugging and long inputs. Glimmer got unattended work where a complete repair mattered more than waiting an extra hour across eight projects. Both recalled three planted facts at 128K. That leaves cross-file reasoning open.

A separate load test repeated an offline Docker build beside the rate limiter task. Builds averaged 43 seconds alone, 63 with Qwen4 and 58 with Glimmer. [Experiment 11](../11-recovering-early-stops/criteria.md) separates early stops from interrupted runs.

The 43 GB label describes Qwen4's files on disk. During the library evaluation, the macOS process footprint measured 32.1 GiB for Qwen4. Using the same measure, Glimmer went from 20.7 GiB at minute two to 35.2 GiB at minute 36 in its control run. Its initial memory advantage disappeared during that run. We have no upper bound for longer sessions.

## 4. How to test the prediction on unseen projects

Freeze the available build digests, runtime, prompt, benchmark ranking, container, hidden checks, budgets and recovery policy before revealing any new project score. Start with the three installed builds, Qwen4 Q5_K_M, Huihui Qwen3.8-27B and Muse Glimmer 1.5. Test the two missing builds in a separate extension if their original builds are available. Report the scope of each ranking. Use fresh public projects and three repetitions per build and project. Randomize build order within each repetition.

The primary outcome is the share of runs that finish on time with full marks. For every pair of builds, count agreements and reversals between the benchmark and this outcome. Show ties on either measure separately. Report whether the benchmark leader also led on the primary outcome. Show points and time per successful project, including time spent on failures, as secondary outcomes.

Keep per-project results and resample whole projects for uncertainty. Label any change to the frozen plan with its date and reason. Release only reviewed fixtures and aggregate results. The original library and private transcripts stay local.

## Model builds

Use these names throughout Experiments 10 to 17. A tag can change. For the three installed builds we hashed the local Ollama manifests on December 21. For two removed builds the runner log identifies the first weight file it opened. A file digest covers only that file. The original runs did not save a complete set of manifest hashes.

| Short name | Ollama tag | Quantization | SHA-256 covers |
|---|---|---|---|
| Huihui Qwen3.8-27B | `huihui_ai/Qwen3.8-abliterated:latest` | Q4_K_M | Installed manifest |
| Qwen4 Q3_K_XL | `huihui_ai/Qwen4-abliterated:35b-a3b-UD-Q3_K_XL` | UD-Q3_K_XL, reported as Q3_K Medium by the runner | First weight file |
| Qwen4 default tag | `huihui_ai/Qwen4-abliterated:latest` | Q4_K Medium in the recorded run | First weight file |
| Qwen4 Q5_K_M | `huihui_ai/Qwen4-abliterated:35b-a3b-UD-Q5_K_M` | UD-Q5_K_M | Installed manifest |
| Muse Glimmer 1.5 | `muse-glimmer-1.5:latest` | NVFP4 | Installed manifest |

```text
f4d763e756761bb61eb143305ee0a4d702b00b7db852d3a83d0f134f93dd606c  Huihui Qwen3.8-27B
3a6db945cdeb9598efac0f1504c672540069d3a9898831cb53f59fe048c3c2b9  Qwen4 Q3_K_XL
b565fa2e0fab71d01e987948ac17048089072b2dbbf97dfa4d137088141997e0  Qwen4 default tag
0cbb2905b3f226de7d775dd279b0e0249e46a82638a1b21fcb87c54340e8c11b  Qwen4 Q5_K_M
7f96bfba070b8a4c5d36b18d07aaccce8e7ac6b9863979755f747ffa084c65ed  Muse Glimmer 1.5
```

### Earlier shortlist

The first round also used `hf.co/mradermacher/gemma-4-31B-it-heretic-GGUF:Q4_K_M` and two local imports. Apostate used `mradermacher/qwen-3.8-27b-abliterated-GGUF`, file `qwen-3.8-27b-abliterated.Q4_K_M.gguf`. RVN used `0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF`, file `RVN-Q4_K_M.gguf`. We could not recover complete digests for those three builds. The later RVN file `RVN-Q4_K_M-mtp.gguf` had SHA-256 `5df52200763806fad5c01add7b1be13e9ef96dd1932a41226632693aac321b7b`.

The training runs used a separate MLX conversion of the 27B model. Its recovery procedure appears in [Experiment 17](../17-knowledge-distillation-for-agents/criteria.md#restore-the-student-before-the-pilot).
