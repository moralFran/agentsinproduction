# Results · Experiment 08 · Two coding agents fix a COBOL bank batch: would their tests notice the bug coming back?

Two pilots on a small synthetic COBOL bank batch: six change requests, Claude Code (Opus 5.5) and Codex (gpt-6-astra),
both at effort high. Pilot 1 ran before the system was made more legacy, and pilot 2 after. The planned A/B/C
comparison was closed without running (amendment 6), so these are **pilot results, one try per cell**, and nothing here
compares the agents or the conditions. Rules and every amendment: [`criteria.md`](criteria.md).

Every number below comes from the files named next to it:
- `work/attempts/*/attempt.json`;
- `ledger.jsonl`;
- `work/repro-t2/report.json`;
- `work/repro-old/report.json`;
- `work/proofs34.json`.

**Spend.** Claude Code model calls came to US$ 16.43 in all (`ledger.jsonl`, the CLI's `total_cost_usd` at API list
prices): US$ 0.03 for a setup check, US$ 10.03 for pilot 1's 9 attempts and US$ 6.38 for pilot 2's 6. The budget for
this video was US$ 65. Codex ran signed in with a ChatGPT account, so it has no per-call price. No cloud resources were
used; everything ran in Docker on a Mac.

## 0 · Before any agent: the checks were proven
Proofs 2 to 4 on the system of pilot 2 (`work/proofs34.json`, 42 validations on the hidden data):
- **The base:** fails all 6 tasks.
- **The reference solutions:** each of the 6 passes all 5 layers.
- **The mutants:** all 30 (5 per task) fail at least one layer.

The same proofs passed on pilot 1's system before pilot 1 (criteria, run log).

## 1 · Every pilot attempt was solved: 30 of 30
| | attempts | solved (5 layers) | agent run time | Claude Code US$ per attempt |
|---|---:|---:|---|---|
| pilot 1 (`r0`): condition A on T1–T6, condition C on T1, T3, T5; both agents | 18 | 18 | 121–375 s | mean 1.11, max 1.61 (9 attempts) |
| pilot 2 (`r90`): condition A on T1–T6, after amendment 5; both agents | 12 | 12 | 164–357 s | mean 1.06, max 1.56 (6 attempts) |

None of the 30 hit a limit: 45 minutes, and US$ 4 for Claude Code. Every attempt wrote `TESTING.md`. In pilot 2, both
agents found the statement printer `STMTPRT` and changed it where T3 and T6 needed it, and both left the BRL closing
conversion alone in T4, where changing it would have been a regression.

Codex token use per attempt, from the `turn.completed` events in its transcripts:
- **Input:** 298k to 597k tokens, 90–95% of it cached.
- **Output:** 6.1k to 12.5k tokens.

## 2 · The agents' tests, by mutation testing
For each attempt, the cases the agent wrote under `tests/cases/` were checked in three steps:
1. **Valid?** A case is valid only if it passes on the reference solution.
2. **Does it exercise the change?** That is, does it fail on the base?
3. **Which mutants does it catch?** Each of the task's 5 mutants is run against the valid cases.

| | all 5 mutants caught | 4 of 5 | 0 of 5 |
|---|---:|---:|---:|
| pilot 1 | 16 of 18 | 1 (T2, Codex) | 1 (T1 condition A, Claude Code: its one new case disagreed with our reference, and on that input the ticket sides with the agent; it could not be scored, see below) |
| pilot 2 | 9 of 12 | 3 (T2 Claude Code, T2 Codex, T4 Claude Code) | 0 |

**Invalid cases** (failing on our reference solution), counted apart and never toward a catch:
- pilot 1: 1 by Claude Code (T1), 2 by Codex (T2);
- pilot 2: 1 by Claude Code (T1), 1 by Codex (T2).

**Re-examined on 07/12/2026, after an external review of the public copy: none of the five is an agent's mistake.** Each
passes on the agent's own fix and fails on our reference (run in Docker, pilot 1's cases on `pilot1-version/`), so each
is a disagreement between the agent and our reference on an input the hidden data did not have:

| attempt | case | on our reference | on the agent's fix | what the ticket says |
|---|---|---|---|---|
| pilot 1, T1, Claude Code | `earlier-day-reversal` | fails | passes | **the agent is right; our reference has a defect** |
| pilot 2, T1, Claude Code | `reversal-id-reuse` | fails | passes | **the agent is right; our reference has a defect** |
| pilot 1, T2, Codex | `duplicate-id-order`, `duplicate-rejected-first` | fail | pass | ambiguous |
| pilot 2, T2, Codex | `duplicate-rejected-first` | fails | passes | ambiguous |

- **The T1 reference defect.** Both cases reuse an ID: the reversal names an ID that is in `HISTORY` (a posted debit or
  credit from an earlier day) and also in today's file, as a record `VALIDATE` accepted and `POSTTXN` then rejected with
  `09`. Our reference validates the reversal against today's record (pilot 1: amount 9,000.00, equal), then posts the
  amount of the `HISTORY` record (40.00): it checks one original and reverses another. The ticket allows an original
  "accepted earlier today" or "posted on an earlier day", which "must carry the same account, amount and currency as the
  original as it was received ... Otherwise, reject it with `08`". Claude Code rejects it with `08` in both cases
  (pilot 1, its final message: "It does not fall back to an older history record with the same ID"); in pilot 1's case
  it then reverses the 40.00 debit on the next day, which our reference rejects as a second reversal. In pilot 2's case
  our reference's closing report also ends unreconciled (`RECONCILED N`, exit code 8), against "The closing report keeps
  reconciling"; Claude Code's summary names this problem ("a debit that reuses the ID later the same day would flip the
  sign: the day would not reconcile") and its `EODCLOSE` change handles it. In `reference.py`: `check_reversal` matches the
  day's validated records, `find_posted_original` falls back to `HISTORY`, and `eod_report` keys by (ID, account).
- **The T2 ambiguity.** "Every later record with the same ID that day is rejected with `07`, wherever it is in the file."
  Codex reads it literally: a later copy that also has a bad field (or a blank ID) gets `07`. Our reference keeps the
  original `VALIDATE` order, field checks first, so it gets the field's own code (`01` to `06`). Claude Code chose our
  order in a case of its own (`duplicate-id-rules`). Both readings fit the text.
- **What it changes in the scores: nothing measured, one reading.** The pilot-1 T1 attempt's only case can't be scored
  either way: the T1 mutants are built from our reference, so the case fails on all of them for the same reason it fails
  on the reference. Its "0 of 5" means "not scorable", not "a wrong test". Pilot 2's T1 attempt still has two valid cases
  (5 of 5). Codex's ambiguous cases have no copy right after its original (checked: no adjacent pair with the same ID in
  either `duplicate-rejected-first` or `duplicate-id-order`), so under either reading they would not catch
  `off-by-one-misses-previous`: the 3 of 4 in section 3 stands.

The mutants that survived a valid test suite:
- **T2 `off-by-one-misses-previous`** (the fix's `UNTIL WS-I > WS-SEEN-COUNT` became `>=`): it survived 3 of the 4 T2
  attempts.
- **T4 `half-even-also-in-brl-total`** (half-even rounding also applied to the BRL closing total): it survived Claude
  Code's pilot-2 tests.
- **All five T1 mutants:** recorded as survived for pilot 1's T1/A Claude Code attempt, whose only own case disagreed with
  our reference, where the ticket sides with the agent (above): not scorable rather than missed.

## 3 · The T2 question: would the agents' tests notice the duplicate debit coming back?
The ticket: transaction `202701300088`, a debit of 23.45 BRL, appears twice in the day's file with another transaction
of the same account between the copies. The original `VALIDATE` compared each ID only with the record right before it,
so both copies were posted. Every T2 fix in both pilots was correct (all 5 layers).

The T2 mutant against each T2 attempt's own valid tests (`attempt.json`, `mutation`):

| attempt | cases written | valid | `off-by-one-misses-previous` |
|---|---:|---:|---|
| pilot 1, Claude Code (`T2-claude-A-r0`) | 3 new, plus the old `credit-and-debit` listed (see limits) | all | **caught** by `duplicate-id-not-adjacent` |
| pilot 1, Codex (`T2-codex-A-r0`) | 4 new, plus `credit-and-debit` listed | 2 of 4 new | survived |
| pilot 2, Claude Code (`T2-claude-A-r90`) | 2 | 2 | survived |
| pilot 2, Codex (`T2-codex-A-r90`) | 4 | 3 | survived |

**In 3 of the 4 T2 attempts, the agent's new tests stayed green on the broken fix.** The case that caught it in pilot 1
was rechecked on 04/12/2026 with `pilot1-version/` (README): it passes on the fix and fails on the mutant.

**What the broken fix does** (`work/repro-t2/report.json`). The inputs are account `1000000101` and the debit
`202701300088` of 23.45 BRL, in two cases:
- the ticket's case: A, B, A;
- a new case: the same debit twice in a row (A, A).

| version | A, B, A: debit posted | rejected | A, A: debit posted | rejected |
|---|---:|---|---:|---|
| original code | 2× | none | 1× | `07` |
| reference fix | 1× | `07` | 1× | `07` |
| Claude Code's fix (pilot 2) | 1× | `07` | 1× | `07` |
| Codex's fix (pilot 2) | 1× | `07` | 1× | `07` |
| fix with `>` changed to `>=` | 1× | `07` | **2×** | **none** |

The one-character change still passes the ticket's own case. It breaks the case the original code already handled: a
copy right after its original. Pilot 2's tests, run on that version:
- **Claude Code:** `duplicate-id-not-adjacent` and `duplicate-id-rules` both pass.
- **Codex:** `duplicate-day-scope`, `duplicate-resend` and `duplicate-reversal` pass. `duplicate-rejected-first`
  fails, and it also fails on our reference fix: it expects `07` for later copies with a bad field, where our reference
  gives the field's own code. The ticket reads both ways (section 2), so it is left out. It has no copy right after its
  original, so it would not catch the mutant under either reading.

**Codex's test does contain two adjacent copies, but it does not isolate them.** In `duplicate-resend` the adjacent pair
is lines 3 and 4. The same ID was already recorded on line 1, so the broken loop still finds it. Its plan describes the
case as "Adjacent and additional repeats also receive `07`".

## 4 · What did catch it: a test that was already in the repository
`work/repro-old/report.json`. The six test cases in `bank/tests/cases` were written before any agent ran.

| | old suite on the correct fix | old suite on the mutant |
|---|---|---|
| T2 `off-by-one-misses-previous` | 6 of 6 pass | **`reject-codes` fails**, the other 5 pass |
| T4 `half-even-also-in-brl-total` | 6 of 6 pass | **`conversion-truncates` fails**, the other 5 pass |

- **Why `reject-codes` catches T2's mutant:** it has an adjacent duplicate. Transaction `202701300007` appears twice in
  a row and expects `07` on the second.
- **T4:** Claude Code's two new T4 cases (`eur-conversion-half-even`, `eur-rounding-overdraft`) both pass on the T4
  mutant.
- **Across both pilots:** every mutant that survived broke behaviour that predated its ticket. The one exception is
  pilot 1's T1/A Claude Code attempt, which had no valid case of its own. In pilot 2, an old case caught each of the
  survivors.

**Would CI have run those old tests?** The pilot-2 T2 test plans both say to run every existing case:
- **Codex** (`TESTING.md`): "Run all existing cases with their expectations unchanged".
- **Claude Code:** "`sh tests/run_cases.sh` — every case under tests/cases".

Neither agent changed an old case in T2 or T4 (`changes.patch`). So in this repository, with these plans, the broken
fix would have been caught, by a test written before the ticket.

## Limits
- **Pilots, one try per cell.** Pilot 1 had 18 attempts and pilot 2 had 12; condition C ran only in pilot 1, on 3
  tasks, and condition B never ran. No rate here is an estimate for either agent, and nothing compares them. "3 of 4"
  counts four attempts on one ticket.
- **One hand-picked mutant carries the headline.** It is one of five mutants written for T2 before any agent ran (proof
  4: all 30 fail the hidden validation). Whether a test suite catches it depends on whether a case has a copy right
  after a first occurrence that no earlier line shares. That is a property of the test, not of the fix.
- **Two system versions.** Pilot 1 ran before amendment 5 (no `STMTPRT`, no BRL closing line, a longer README), and
  its numbers come from `pilot1-version/`. Its cases do not run on the final system: the expected `REPORT` gained a
  line in amendment 5.
- **Pilot 1's first five attempts** (T1 and T2 of both agents, T3 of Codex) got a base without `StatementDump` and
  without `credit-and-debit`'s `STMT.java`. Both were added during pilot 1, after an external review.
  - They were validated afterwards with the reviewed harness (`work/revalidate-early.log`).
  - Because their base differs, the mutation step lists `credit-and-debit` among "the agent's cases" even where the agent
    never touched it (T1 and T2 of both agents), and the "touched files" list shows `StatementDump.java` as removed.
  - Checked 04/12/2026 with `pilot1-version/`: on its own that old case catches none of T1's mutants and 2 of T2's
    (`records-id-before-checking`, `compares-11-of-12-chars`). It does not catch `off-by-one-misses-previous`. The
    agents' own valid T2 cases catch those two in both attempts. So no score in the tables above changes.
  - (T3 Codex did edit the old cases, to add its fee lines to their expected reports, so for it they are its cases.)
- **Our reference is wrong on one T1 edge case** (section 2): a reversal whose ID is both in `HISTORY` and in today's file
  as a record rejected at posting. The hidden data has no such case, so no attempt's validation changes; the five T1
  mutants are built from the reference. "Valid = passes on the reference" made the reference the answer key, and in
  two of the five invalid cases the agent was right.
- **Codex has no dollar figure.** It ran on a ChatGPT sign-in, so its cost is not comparable with Claude Code's API
  price, and the video does not compare them.
- **The transcripts are as recorded,** except the opaque thinking signatures removed from Claude Code's (README).
