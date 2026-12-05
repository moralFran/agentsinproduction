# Experiment 07 · results

Collection 29/11–01/12/2026, judged and unblinded on 01/12. The rules are in [`criteria.md`](criteria.md).
- **Detection, noise, cost and time:** `review/judge/results.json`, written by `review/analyze.py`.
- **Attempts, tool calls, Codex runs, judging totals and spend:** printed by `review/counts.py`.
- **Proof counts:** `proof/results/<case>.json`.

## The sample
14 bug cases, each a public PR that introduced a defect, proven in three states (base passes, PR fails for the
expected reason, PR + fix passes):

| Case | PR (merged) | Fixed in | The bug | Proof runs per state |
|---|---|---|---|---|
| `aws-sdk-go-base-1496` | hashicorp/aws-sdk-go-base #1496 (2026-07-23) | #1503 | logged request/response body read from a pooled buffer that is recycled, so a later request overwrites it | 20 (PR: 20/20 fail) |
| `black-5610` | psf/black #5610 (2026-10-26) | #5626 | two consecutive `# fmt: skip` statements glued onto one line; internal error "produced invalid code" | 1 |
| `caddy-8284` | caddyserver/caddy #8284 (2026-10-29) | #8400 | clearing a read deadline re-arms the read_body timeout as a hard deadline, cutting long requests short | 20 (PR: 20/20 fail) |
| `celery-10646` | celery/celery #10646 (2026-09-17) | #10834 | an empty group followed by an empty chain raises IndexError on freeze/apply_async | 1 |
| `celery-10756` | celery/celery #10756 (2026-10-03) | #10823 | `map()` on a `_regen` being iterated from its cache is bypassed; some group tasks left unstamped | 1 |
| `connect-go-985` | connectrpc/connect-go #985 (2026-09-23) | #1053 | client transport failures mapped to CodeCanceled instead of CodeUnavailable, so clients don't retry | 3 (PR: 3/3 fail) |
| `django-21254` | django/django #21254 (2026-07-13) | #22064 | `@transaction.non_atomic_requests` on an async view returns a sync wrapper | 1 |
| `django-22039` | django/django #22039 (2026-10-13) | #22189 | `{%endverbatim%}` / `{%endcomment%}` without spaces no longer closes the block | 1 |
| `grpc-go-9226` | grpc/grpc-go #9226 (2026-07-22) | #9404 | a user stream interceptor sees the default interceptor's extra CloseSend/RecvMsg calls | 3 (PR: 3/3 fail) |
| `pydantic-13518` | pydantic/pydantic #13518 (2026-07-29) | #13537 | `SecretStr('café') == SecretStr('café')` raises TypeError | 1 |
| `sigstore-2355` | sigstore/sigstore #2355 (2026-07-31) | #2410 | Azure KMS ECDSA signatures re-encoded as r‖r instead of r‖s, so verification fails | 5 (PR: 5/5 fail) |
| `tailscale-21359` | tailscale/tailscale #21359 (2026-09-17) | #21524 | SOCKS5 proxy half-closes the read side after the peer's FIN (ENOTCONN) and leaks connections on error | 10 (PR: 10/10 fail) |
| `tox-4281` | tox-dev/tox #4281 (2026-10-29) | #4367 | `tox run --runner virtualenv` fails: built-in runners not registered during the preliminary parse | 1 |
| `w3lib-291` | scrapy/w3lib #291 (2026-07-28) | #293 | `http_content_type_encoding()` returns None when anything follows the charset | 1 |

4 controls, with no known fix: `django-ctl-21754` (django #21754), `black-ctl-5430` (black #5430),
`tailscale-ctl-21331` (tailscale #21331), `caddy-ctl-7975` (caddy #7975). Details: `cases/candidates.json`.

The other 6 proven cases stayed out by the sample's rule (`cases/sample.json`, `rules`). Four have a proof caveat;
`black-5627` and `connect-go-1053` are correlated with cases kept. `proof/summary.md` lists all 20.

## Collection
**72 reviews** (18 changes × 4 methods), all complete; none stopped by budget or by a limit. `review/counts.py`
shows them.
- **Attempt files:** 124. Besides the 72, there are:
  - 51 attempts refused by the API account when it hit its monthly usage limit (A4 in `criteria.md`; not billed, not
    attempts);
  - 1 infrastructure error, `grpc-go-9226/C`, redone once.
- **Codex:** 18 reviews, all exit 0, codex-cli 0.172.0 with `gpt-6-astra` at `xhigh`. 42.0 minutes in total.

## Known bugs found (primary score)
The judge's "yes" only; "partial" is shown apart (`review/judge/results.json`, `detection`):

| Method | Found | Partial | Missed |
|---|---|---|---|
| Plain | **11** of 14 | 1 | 2 |
| Generalist | **10** | 1 | 3 |
| Specialists | **11** | 1 | 2 |
| Ready-made skill | **10** | 2 | 2 |
| Codex CLI review (other model, descriptive) | **11** | 0 | 3 |

Per change (✓ found, ½ partial, ✗ missed):

| Case | Plain | Generalist | Specialists | Skill | Codex |
|---|---|---|---|---|---|
| aws-sdk-go-base-1496 | ✓ | ✓ | ✓ | ✓ | ✓ |
| black-5610 | ✗ | ✓ | ✓ | ✗ | ✗ |
| caddy-8284 | ✗ | ✗ | ✗ | ✗ | ✓ |
| celery-10646 | ✓ | ✗ | ✓ | ✓ | ✓ |
| celery-10756 | ✓ | ✗ | ✓ | ½ | ✓ |
| connect-go-985 | ✓ | ✓ | ✓ | ✓ | ✓ |
| django-21254 | ✓ | ✓ | ✓ | ✓ | ✓ |
| django-22039 | ✓ | ✓ | ✓ | ✓ | ✓ |
| grpc-go-9226 | ✓ | ✓ | ✗ | ✓ | ✗ |
| pydantic-13518 | ✓ | ✓ | ✓ | ✓ | ✓ |
| sigstore-2355 | ✓ | ✓ | ✓ | ✓ | ✓ |
| tailscale-21359 | ½ | ½ | ½ | ½ | ✗ |
| tox-4281 | ✓ | ✓ | ✓ | ✓ | ✓ |
| w3lib-291 | ✓ | ✓ | ✓ | ✓ | ✓ |

The frozen rule is an exact two-sided sign test on the discordant pairs, p ≤ 0.10, with no correction for multiple
comparisons (`comparisons`):

| Pair | Only the first found it | Only the second found it | p | Reading |
|---|---|---|---|---|
| Generalist vs Plain | 1 | 2 | 1.0 | we didn't detect a difference on these PRs |
| Specialists vs Plain | 1 | 1 | 1.0 | we didn't detect a difference on these PRs |
| Skill vs Plain | 0 | 1 | 1.0 | we didn't detect a difference on these PRs |
| Skill vs Generalist | 1 | 1 | 1.0 | we didn't detect a difference on these PRs |
| Specialists vs Generalist | 2 | 1 | 1.0 | we didn't detect a difference on these PRs |

**Verdict: we didn't detect a difference on these PRs.** No pair differed on more than three changes. The methods
did not miss the same bugs:
- Plain and the skill missed `black-5610`, which the generalist and the specialists caught.
- The specialists missed `grpc-go-9226`, which the three single-agent methods found.
- Only Codex caught `caddy-8284`.

Equal counts do not mean the same bugs were found.

## Claims and noise
Noise votes cover 2 sampled claims per review on bug cases and every claim on the 4 controls (`noise`):

| Method | Claims per review | Judged | Confirmed | Maintenance | Inconclusive | Refuted | Alarms among the sampled claims, per review | Controls: claims / alarms / confirmed |
|---|---|---|---|---|---|---|---|---|
| Plain | 9.83 | 61 | 22 | 30 | 9 | 0 | 0.50 | 33 / 4 / 10 |
| Generalist | 3.89 | 34 | 20 | 9 | 5 | 0 | 0.28 | 11 / 0 / 6 |
| Specialists | 3.44 | 34 | 17 | 12 | 5 | 0 | 0.28 | 9 / 0 / 6 |
| Ready-made skill | 4.11 | 39 | 14 | 15 | 10 | 0 | 0.56 | 11 / 0 / 5 |
| Codex CLI review | 1.78 | 19 | 13 | 3 | 3 | 0 | 0.17 | 4 / 0 / 3 |

"Alarms" means refuted + inconclusive. **The alarm column counts only the sampled claims** (2 per review on a bug
case, all on a control), divided by the 18 reviews, so it does not follow each method's volume: a review with 9.8 claims
and one with 1.8 are measured on about the same number of claims. `analyze.py` calls the same number
`alarms_per_review` in `review/judge/results.json` and `results.md`; that label is misleading in the same way (the
script is left as it ran). The volume-scaled estimates are below the audit table.
- **Frozen verdict:** no method is noisier. None has twice the alarms and at least 2 more per review. That does not
  show the noise is equal.
- **Volume is the clearest difference:** Plain wrote 9.83 claims per review, 2.5× the generalist's 3.89.

**Vote check** (`review/judge/vote-audit.md`): 12 votes drawn before unblinding, each checked against the code.
- **Detection:** the "yes" votes checked held. One "no" should have been "partial", which does not change the
  primary score.
- **Inconclusive votes:** both sampled ones were real defects the judge could not see. It got a diff cut at 15,000
  characters, and only the code near the first cited location.
- **Plain's 4 control "alarms":** checked against the code after unblinding, none was a false alarm (2 confirmed,
  2 maintenance).

**Post-unblinding audit of the 32 inconclusive votes** (`review/judge/noise-audit.json`, `noise_audit` in
`results.json`):
- **Judge and context:** the same judge and rubric, with expanded context: the whole diff and every cited file, up to
  120,000 characters per file and 300,000 per package. The cap cut 10 of the 32 packages.
- **Outcome:** **18 confirmed, 3 maintenance, 1 refuted, 10 still inconclusive.**
- **Records:** the original votes stay in `noise.json` and in the table above.

| Method | Audited | → confirmed | → maintenance | → refuted | → still inconclusive | Alarms among the sampled claims, per review, after |
|---|---|---|---|---|---|---|
| Plain | 9 | 5 | 2 | 0 | 2 | 0.11 |
| Generalist | 5 | 2 | 0 | 0 | 3 | 0.17 |
| Specialists | 5 | 4 | 1 | 0 | 0 | 0.00 |
| Ready-made skill | 10 | 4 | 0 | 1 | 5 | 0.33 |
| Codex CLI review | 3 | 3 | 0 | 0 | 0 | 0.00 |

**Alarms scaled to each method's volume** (descriptive, added on 05/12/2026 after a review of the public copy; computed
from `key.json`, `claims.json`, `detect.json`, `noise.json` and `noise-audit.json`). Two estimates, before → after the
audit:
- *simple*: the alarm rate among each method's judged claims × its claims per review;
- *per review*: on each review, the alarm rate of its sampled claims × its claims not matched to the known bug (all of
  them on a control, where every claim was judged), averaged over the 18 reviews.

| Method | Sampled, per review | Scaled, simple | Scaled, per review |
|---|---|---|---|
| Plain | 0.50 → 0.11 | 1.45 → 0.32 | 1.56 → 0.50 |
| Generalist | 0.28 → 0.17 | 0.57 → 0.34 | 0.36 → 0.22 |
| Specialists | 0.28 → 0.00 | 0.51 → 0.00 | 0.47 → 0.00 |
| Ready-made skill | 0.56 → 0.33 | 1.05 → 0.63 | 1.00 → 0.53 |
| Codex CLI review | 0.17 → 0.00 | 0.28 → 0.00 | 0.19 → 0.00 |

Scaled by volume, Plain has the most claims the judge could not settle before the audit (about 1.5 per review), and
after the audit the methods are close (0 to about 0.6 per review). The frozen verdict does not change: no method has
twice the alarms and at least 2 more per review, by the frozen measure or by these estimates. Both estimates rest on 2
sampled claims per bug-case review, so they are rough.

What Plain's extra claims were: of its 61 judged claims, 22 confirmed, 30 maintenance (49%), 9 inconclusive and 0
refuted (after the audit: 27 confirmed, 32 maintenance, 2 inconclusive). For the generalist, 9 of 34 were maintenance
(26%).

**The specialists' verification step** (`extra.verified` of the attempt that counts, `paths.review_state`, in the 18
specialist reviews): of the 115 findings the specialists sent to a verifier, 111 were confirmed, 3 refuted and 1 left
uncertain. So the verification stage, part of what made the team cost about 7× Plain, filtered out very little: 4 of
115 findings.

**The controls are not clean.** All four Claude methods flagged the same problem on the Django admin change
`django-ctl-21754`: the PR description promised a safety net that the diff does not add.
- **Claims** (`review/judge/claims.json`; `key.json` maps the blind ids): Plain R35#1, Generalist R14#1,
  Specialists R70#3, Skill R11#1–2.
  - All four name a server error (HTTP 500) as the consequence, with different triggers (`claims.json`, `consequence`
    and `trigger` fields):
    - Plain R35#1: "Still causes a 500." (trigger: "Any ValueError that slips past the validation.");
    - Generalist R14#1: "...leaving a server-error (HTTP 500) crash path open" (trigger: a `GeneratedField` searched
      with "john");
    - Specialists R70#3: "A ValueError from a custom field's lookup in get_search_results would still produce a 500"
      (trigger: reading the description against the diff);
    - Skill R11#2: "The admin shows a 500 page instead of a 'bad filter' IncorrectLookupParameters error" (trigger:
      searching `""` on an `IntegerField(choices=..., blank=True)`, the case we reproduced; R11#1 gives the same path).
  - Correction (05/12/2026): an earlier version of this file said Plain, the generalist and the skill stated the
    consequence and the specialists' claim stopped at the missing code. The specialists' claim does name the 500; only
    the skill named the exact search we reproduced.
- **The judge:** confirmed each of these claims (`noise.json`).
- **Our reproduction:** in a container with no network, searching `""` on an `IntegerField(choices=..., blank=True)`
  raises `ValueError("Field 'status' expected a number but got ''.")` (`review/repro/`). The reproduction calls
  `get_search_results()` directly, not through a full HTTP request: it shows that the search raises the `ValueError`. That
the error becomes a 500 page comes from reading the code (`ChangeList.get_queryset()` calls `get_search_results()`
outside the `try` that turns errors into `IncorrectLookupParameters`).

## Cost and time
Per review, from the ledger (`cost`). Codex ran on a subscription, so no API cost was measured.

| Method | US$ total (18 reviews) | US$ median per review | Median time | Max time | Median tool calls |
|---|---|---|---|---|---|
| Plain | 3.55 | 0.165 | 43 s | 120 s | 6 |
| Generalist | 4.37 | 0.207 | 47 s | 175 s | 7.5 |
| Specialists | 24.90 | 1.249 | 82 s | 280 s | 37.5 (all stages) |
| Ready-made skill | 3.86 | 0.211 | 58 s | 92 s | 7.5 |
| Codex CLI review | — | — | 130 s | 316 s | — |

The specialists cost **7.0×** Plain in total and 7.6× at the median, for the same number of known bugs found (11), but
not the same bugs.

**Experiment spend** (`review/counts.py`, from `review/ledger-calls.jsonl` and `review/ledger.json`):

| Stage | US$ | Calls |
|---|---|---|
| Smoke (celery #9604, outside the sample) | 1.55 | 91 |
| The 72 reviews that count | 36.68 | 1,152 |
| Other review calls: discarded or redone attempts, and the 87 calls refused by the account | 1.74 | 144 |
| Judge (Gemini), audit included | 10.42 | 391 |
| **Booked** | **50.39** of the US$ 60 cap | 1,778 |
| Held, cost unknown: worst case of 8 calls cut off, never settled | 3.56 | 8 |

## Judging totals
`review/counts.py`, from `review/judge/`:
- **Reports:** 90 (72 reviews + 18 Codex), normalized into 415 claims.
- **Detection votes:** 70 (53 yes, 5 partial, 12 no).
- **Noise votes:** 187 (86 confirmed, 69 maintenance, 32 inconclusive, 0 refuted).

## Limits
- **Scope:** one model for the four methods, one review per method per change, 14 bug cases and 4 controls from 12
  projects, two languages, and one ready-made skill standing for its class. On a different codebase, a team might well
  find more.
- **The answer key:** it lists one known bug per case. It is not proof there were no other bugs; new findings were
  judged as claims but never added to the denominator.
- **The detection test:** five comparisons, without correction for multiple tests. With 14 pairs, only a large gap can
  pass p ≤ 0.10. "We didn't detect a difference" is not "they are equal".
- **The judge:** a model, from a third company, blind only in part (wording can reveal style). Its noise votes had
  limited context. The audit that gave more context came after unblinding, and its context was still capped.
- **The noise rule had little power:** the frozen rule (twice the alarms and at least 2 more per review) was measured on
  sampled alarms of 0.17 to 0.56 per review. With 2 sampled claims per bug-case review, "2 more per review" needs almost
  every sampled claim of one method to be an alarm and almost none of the other's, so the rule had little chance to
  fire at these rates. "No method is noisier" is therefore weak evidence about noise.
- **The claim lists:** an LLM (the judge's model) turned each report into the list of claims that every later vote
  rests on. That step was never audited for claims it dropped or added; the vote check covered votes, not the lists.
- **Prompt injection:** PR titles, descriptions and diffs go into the reviewers' and the judge's prompts as data. There
  were no tests with adversarial instructions in them; nothing in these cases suggests they contained any.
- **Codex:** it changes the model too, so its row does not separate workflow from model. Its cost is not comparable.
- **The reviewers' tools:** read-only, with no execution. Real review bots can run tests; Codex tried to and failed on
  the Go version.
- **Recency:** the PRs are recent (merged after 2026-07-01), which reduces the chance a reviewer remembered the bug but
  does not rule it out.
