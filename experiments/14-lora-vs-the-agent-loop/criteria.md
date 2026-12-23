# Experiment 14 · I lowered validation loss by 24%. Did my agent get better?

**Does a LoRA adapter help a local agent find evidence and finish an answer? How does that compare with changing the search limit and giving it one more turn?**

2026-12-21 · Retrospective. The adapter was trained on Huihui Qwen3.8-27B. [Experiment 17](../17-knowledge-distillation-for-agents/criteria.md) proposes a separate study with teacher demonstrations.

The [Ollama builds](../10-choosing-a-local-coding-model/criteria.md#model-builds) identify the question generator and the models proposed for the repeat. The adapter comparison used a separate MLX conversion.

## 1. What changed in training?

We trained one epoch on a 4-bit MLX checkpoint with LoRA on 16 layers, batch size one and a learning rate of `5e-5`. The 849 examples comprised 502 issue-to-fix pairs, 245 assistant turns containing 325 tool calls and 102 final answers. Only the last assistant message in each example contributed to loss.

Validation loss fell from 0.805 to 0.615, a 23.6% drop. We had agreed to keep the adapter only if it improved task success under the same conditions. Validation loss alone could never meet that rule.

One assistant message may request several tools. We counted each such message once as a training example and each requested operation once as a call.

| Stage | Assistant turns requesting tools | Individual calls | Final answers |
|---|---:|---:|---:|
| Original trajectories | 303 | 417 | 151 |
| Training | 245 | 325 | 102 |
| Validation | 14 | 20 | 6 |
| Dropped for length | 44 | 72 | 43 |

The 6,144-token cap removed 43 of 151 final answers and 44 of 303 turns containing tool calls before the split. Some searches survived without their conclusions. The training template also enabled thinking. Both choices could affect stopping behavior. This run cannot tell us which did.

## 2. How did the same 100 questions turn out?

The original model generated questions from 41 documentation passages, 22 issues, 21 code samples, 11 pull requests and five logs. All variants ran locally with greedy decoding. The original loop returned eight hits per search and allowed eight model turns. Thinking was off except in the training-format run.

| Setup | Passed /100 | No answer | Tool calls | Mean seconds | Passed after exclusions /92 |
|---|---:|---:|---:|---:|---:|
| Base | 62 | 6 | 298 | 65 | 57 |
| LoRA, step 400 | 56 | 12 | 257 | 57 | 51 |
| LoRA, step 849 | 59 | 17 | 367 | 72 | 55 |
| LoRA, step 849, training format | 59 | 10 | 404 | 118 | 52 |
| Base, 16 hits and final answer turn | 68 | 0 | 301 | 143 | 62 |

The original grader required the expected answer span, no refusal and a source path somewhere in a tool result. A path could match even if the agent never saw the decisive passage. The historical rows lack the full tool outputs needed to regrade that distinction.

Eight questions overlapped training through search results or an issue prompt. The wider loop still leads after removing those eight, with 62/92 against the base's 57/92. The two prompt formats for the same step 849 adapter tied at 59/100. After exclusions the standard format scored 55/92 and the training format scored 52/92. A related backport escaped the path check and all five variants missed it. The model that wrote the questions may have had an advantage.

## 3. What did we keep?

Against step 849, the base alone passed ten questions and the adapter alone passed seven. Both passed 52. The paired sign test gave p = 0.63. We found no gain that justified deploying this adapter.

Wider search plus a tool-free ninth turn added six passes and lost none. Mean time more than doubled. The six questions originally left unanswered still failed even though the new loop answered all of them. Nine questions used the extra turn and two passed. The estimate of 66 passes with wider search alone comes from stopping those traces before turn nine. We never ran that condition independently.

On a separate set of 20 questions without library access, both the base and final adapter scored 5/20 by keyword and 4/20 by hand. Keep those questions out of the 100-question totals.

## 4. Proposed repeat

Use independently written public questions. Group related commits, backports and source documents before splitting. Freeze answer keys and acceptable evidence. Keep whole trajectories or reject them. Match the training and evaluation templates.

Cross eight or sixteen hits with the extra turn off or on for the base and its adapter. Also run the four loop settings on unmodified Qwen4 Q5_K_M and Muse Glimmer 1.5. These two models test whether the loop changes help elsewhere. Only the matched Qwen3.8 pair measures this adapter.

Grade a pass only when the answer is correct and the visible excerpts support its decisive claims. Blind the reviewer to the variant. Test the grader with a right answer and wrong evidence. Report paired wins, losses, missing answers and elapsed seconds per supported answer. Freeze the primary base versus adapter comparison before opening results and report the other contrasts separately.
