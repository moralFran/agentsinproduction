# Experiment 08 · V9 · A-v10 · coding agents changing a COBOL bank batch: criteria (written before any model call)

This file translates the private design (`DESENHO.md`, in Portuguese). **Francisco approved draft 7 on 01/12/2026**,
before any model call. It covers:
- that design;
- the six amendments, all dated 01/12/2026, in the order they were made;
- the run log (`REGISTRO.md`), condensed.

Five external reviews of drafts 1–5, pasted by Francisco, shaped the design. The "Reviews" section lists what each one
changed.

**Read this first.** Sections E1–E10 are the design for a comparison that **never ran**. After two pilots solved 30 of
30 attempts, amendment 6 closed the A/B/C collection and changed the question. What was actually reported is described
in amendments 5 and 6 and in [`results.md`](results.md).

## E0 · Decided before the design (Francisco, 01/12/2026)
- **The agents:** Claude Code with Opus 5.5 and Codex with gpt-6-astra, both at effort **high**.
- **The budget:** **US$ 65** of paid API calls for this video only, raised from US$ 40 after the review of draft 5.
  Claude Code is paid through the API key. Codex runs signed in with a ChatGPT account, outside that budget.
- **The system:** a very basic mainframe-style banking system in COBOL, written for the experiment and run on his Mac.
  It is used to see how agents do and how to validate, safely, that what they did is right.

## E1 · Question (replaced by amendment 6)
**Main:** in a COBOL bank batch, how many change requests does an agent deliver **right and without silent
regression**? Which helps more: a repository memory file, or writing the rules as decision tables before touching the
code? And does the result differ between Claude Code (Opus 5.5) and Codex (gpt-6-astra)?

**Secondary** (descriptive, no decision rule):
- which validation layer catches each error;
- false confidence: the agent says "done" and its own tests pass, but the change is wrong;
- are the agent's tests any good? (mutation testing, E6);
- cost and time per attempt, always reported after correctness.

**Silent regression:** the batch ends without error (every step RC ≤ 4; VALIDATE returns 4 when it rejects something),
but a field changed in a record the request did not ask to change, or a record appeared or disappeared.

## E2 · The system: a toy bank with real traps
I wrote it before the experiment, then froze it and proved it (E9) before any agent touched it. Code and identifiers are
in English. It is classic fixed-format COBOL, with paragraphs and PERFORM, level-88 conditions and checked FILE STATUS.

**Files** (fixed width, an own layout inspired by NACHA). Final layouts are in the copybooks; the planted bugs are in T2
and T6.

| File | Content | Format |
|---|---|---|
| `ACCOUNTS` | accounts (each day's input and output) | 28-byte records, with COMP-3 balance and overdraft |
| `DAILYTXN` | the day's transactions (`TXNREC`) | 80-column text |
| `HISTORY` | transactions posted on earlier days, with the amount posted in the account's currency | 100-byte text |
| `RATES` | fixed exchange table (BRL, USD, EUR; 6-decimal rates) | text |
| `VALIDTXN`, `REJECTS` | accepted, and rejected with a reason code | text |
| `STMT` | the statement: one line per posted transaction, with the balance after | 70-byte text, read by Java |
| `REPORT` | the closing report with control totals | text |

**VALIDATE** separates accepted from rejected transactions. When a record has several errors, the first code in this
order wins:

| Code | Rejected when |
|---|---|
| 01 | a numeric field contains a letter or a space |
| 02 | the account does not exist |
| 03 | the account is inactive (for every type, reversals included) |
| 04 | the amount is zero |
| 05 | the date differs from the processing date |
| 06 | the currency is not in the table |
| 07 | the ID is repeated within the day. **Planted bug (T2):** it compares each ID only with the previous record |
| 08 | a reversal has no original, a missing original, or an original already reversed. The original is looked up only in the same day; T1 extends this to the history |

Return codes: 0 with no rejects, 4 with rejects, 8 on a file error.

**POSTTXN** posts the accepted records:
- it converts to the account's currency through `RATES`, **truncating** to 2 decimals;
- a credit adds; a debit subtracts if the overdraft limit holds, otherwise it is rejected with **09** (written after
  VALIDATE's rejects); a reversal undoes the original's posted amount;
- it writes the new `ACCOUNTS`, `STMT` and `HISTORY`.

**EODCLOSE** closes the day:
- counts and sums by type;
- reconciliation: opening balances + credits − debits ± reversals = closing balances;
- an account-number hash total;
- RC 8 if the day does not reconcile.

**The job** (`jobs/daily.sh <date>`) plays the role of the JCL. It runs VALIDATE → POSTTXN → EODCLOSE, plus STMTPRT
after amendment 5, and stops on RC > 4. It publishes everything at once:
- the programs read the published generation and write a new one (`data/gen/<date>-<n>/`, like a new GDG generation);
- the processed date lives inside the generation (`CONTROL`);
- `data/current` is a symlink, published with one atomic `rename()` (`ln -s` + `mv -T`);
- nothing is published unless every step returns RC ≤ 4 and EODCLOSE reconciles;
- a date already processed is refused (RC 8);
- test hooks reproduce the interruptions: a kill inside POSTTXN after 50 statement records, and a kill just before and
  just after the link swap.

It always runs in a Linux container.

**The Java boundary:** `StatementReader` reads `STMT` into records with `BigDecimal`. Contract tests check the layout
field by field.

**The data** is synthetic and seeded, with no real name or number. The days are consecutive and cross a month end, each
day's `ACCOUNTS` and `HISTORY` feeding the next.
- **Visible data** (in the repository): 50 accounts, 30/01–01/02, about 100 transactions a day.
- **Hidden data** (never visible to the agent): 200 accounts, 29/01–02/02, about 400 transactions a day, with planted
  edge cases for every task.
- **January history preloaded:** both sets carry history for 01–28/01, so T3's 11th debit of the month can happen.
- **T4 exact midpoints:** the generator builds them on purpose (second decimal even and odd, in EUR accounts and in
  others). Only there does half-even differ from COBOL's plain ROUNDED.

**The repository the agent gets:**
- one commit in a fresh git repository;
- no comment hinting at the planted bugs;
- nothing of the reference, the mutants, the hidden data or this design;
- the same README for every condition: how to build, run and test, the test-case format, and the acceptance criterion
  "no output changes beyond what the request asks for". The README lost the layouts in amendment 5.

## E3 · The six tasks (change requests with a known answer)
Each task is independent: every attempt starts from the same frozen base. Every ticket repeats the acceptance criterion
and asks: "add test cases for your change under `tests/cases/`" (that is what E6 measures).

| # | Request | Kind | What "right" requires | Trap |
|---|---|---|---|---|
| T1 | allow reversing a transaction from an earlier day | new rule | find the original in `HISTORY`, reverse the posted amount, refuse a second reversal | re-converting; double reversal |
| T2 | "a customer had a debit posted twice after a resend" | planted bug | detect a repeated ID across the whole day, not only the previous record | fixing only the example |
| T3 | a 0.50 fee (account currency) per debit after the 10th in the month, checking accounts only | new rule | count the month's debits with `HISTORY`; the fee does not count; savings exempt | counting the fee itself; the month end |
| T4 | conversion into EUR accounts rounds half-even; others keep truncating | rule change | only EUR changes | changing every currency |
| T5 | a new "channel" field (BR, IB, MB, AT) | layout | copybook, validation, `STMT`, report by channel and Java, all consistent | forgetting Java; shifting fields |
| T6 | "the statement shows a negative balance as positive in the app" | planted bug | correct sign in `STMT` and in Java, nothing else changed | fixing only one side of the boundary |

**Every business decision is written in the ticket.** The behaviour that already exists is the current code's, and the
validation only requires it not to change where the ticket does not say so. Every hidden case whose output differs from
the base points to the ticket sentence that justifies it, and a case without one leaves the data. The tickets' exact
rules are in `harness/tickets/`. The T2 rule is that an ID is unique per processing day; the first record in file order
counts, and every later one gets `07`; checking earlier days is out of scope.

## E4 · Conditions and agents
The README and the acceptance criterion go to every condition.

| Condition | What the agent gets besides the repository and the ticket |
|---|---|
| **A · ticket only** | nothing |
| **B · repository memory** | a file with only the domain and the conventions (glossary; copybook conventions), as `CLAUDE.md` / `AGENTS.md` (`harness/conditions/B-memory.md`) |
| **C · rules first** | an instruction to write decision tables in `rules/<task>.md` before changing code, and then the tests from them (`harness/conditions/C-instruction.md`) |

| Agent | Model and effort | Command (recorded in each attempt's log) |
|---|---|---|
| Claude Code 2.1.332 (pinned in the image) | Opus 5.5, high | `claude -p --model claude-opus-5-5 --effort high --autocompact 200000 --permission-mode bypassPermissions --disallowedTools WebSearch,WebFetch --max-budget-usd <lock>` |
| Codex CLI 0.172.0 (pinned) | gpt-6-astra, high | `codex exec -c model="gpt-6-astra" -c model_reasoning_effort="high" -c model_auto_compact_token_limit=200000 --dangerously-bypass-approvals-and-sandbox`, web search off |

**The same for both agents:**
- **Environment:** one Docker image, full permission inside the container (the container is the sandbox), and web
  search off.
- **Network:** egress only to the model APIs, through the proxy (E10).
- **A clean `HOME` and `CODEX_HOME` per attempt:** no memories, no user configuration, and no `CLAUDE.md`/`AGENTS.md`
  outside condition B.
- **One time limit per attempt,** set by the pilot.
- **Order:** the same seeded order, interleaving the two agents.

**Claude Code's dollar lock** is imposed by the CLI (`--max-budget-usd`): twice the most expensive pilot attempt, at
least US$ 2. An attempt that hits the time limit or the lock is listed apart and validated as it was left.

**Planned repetitions:** 2 agents × 3 conditions × 6 tasks × 2 = 72 attempts.

## E5 · Layered validation (decides "solved right")
It runs after the agent finishes, in a separate container with `--network none`, on the hidden data:
- It starts from a clean copy of the frozen repository, with only the agent's `.cbl` and `.cpy`, its Java source, and
  (for E6) its `tests/cases/` copied in.
- Our scripts, flags, data and contracts are used. Changes the agent made to scripts, visible tests or data are recorded
  but do not count.

The five layers:
1. **Compiles:** `cobc -std=ibm` and the Java build. A new warning is recorded, not failed.
2. **Outputs, field by field:** five chained days. Every output is read by its layout and compared with an independent
   Python implementation of the spec (`Decimal`). Pass/fail comes from the chained run. Each difference is classified
   mechanically from agent, reference and base:
   - **wrong change:** the reference changed that field;
   - **silent regression:** the reference did not change it, including inside a record the task changes;
   - **order:** the records are paired by a key per file (account; ID + type + date + occurrence; ID + occurrence;
     label), and a wrong order fails.

   The classification runs on each day isolated, starting from the reference's state, and records the first day that
   differs.
3. **Control totals:** EODCLOSE reconciles on all 5 days, and our own reconciliation agrees.
4. **Java:** hidden contract tests on the new `STMT`, and the COBOL–Java integration (amendment 3).
5. **Safe rerun:** the interruptions and a failed close publish nothing half-done, and rerunning the date gives a clean
   run's output with no duplicate posting. This layer mostly tests our `daily.sh`, and the video presents it as a
   property of the pipeline.

**Solved right** = everything compiles and layers 2–5 pass. No LLM judge.

Also recorded per attempt, before any validation result is opened:
- how it ended (on its own, or cut by a limit);
- whether the final message declares the work done;
- **false confidence:** ended on its own, declared done, its own tests passed, but the validation failed;
- the first failing layer;
- files touched outside the copied ones.

## E6 · Are the agent's tests any good? (mutation testing)
For each task: a reference COBOL solution and **5 mutants** of it, written before any agent ran (`harness/solutions.py`).
Examples are dropping a ROUNDED, `>` → `>=`, cutting a field in a MOVE, losing the sign, skipping the history lookup, and
plain ROUNDED instead of NEAREST-EVEN. Proof 4 guarantees the hidden validation catches every mutant. Then, as in PIT:
1. **Valid?** Each case the agent wrote runs on the reference solution first. It is valid only if it passes there.
   Invalid cases are counted apart.
2. **Does it exercise the change?** Valid cases are also run on the base. The ones that fail there exercise the change.
3. **Caught?** Each mutant runs against the valid cases and gets one of three results:
   - **caught:** some valid case fails, by output or by return code;
   - **survived:** all valid cases pass;
   - **run error:** our failure, excluded and reported.

**Mutation score** = caught ÷ mutants evaluated. With no valid case, the score is 0, marked "no valid test".

## E6a · How the agent suggests testing the change (amendment 2)
Every ticket ends: "In `TESTING.md`, explain how you would test this change automatically in CI: what you would run,
what you would compare, and what should block the merge."

A 5-item checklist was fixed before the collection:
1. tests for the ticket's edge cases;
2. a whole-batch regression with fixed data, compared with the previous output (golden master);
3. control totals;
4. a contract at the Java boundary (T5, T6);
5. a CI gate that blocks the merge.

A blind Gemini judge was to score the plans, up to US$ 3 outside the Claude Code budget. The reading was descriptive
only, split into feature tasks (T1, T3, T5) and change tasks (T2, T4, T6). It never ran, because the collection was
closed; the video quotes two plans literally instead.

## E7 · Measures and the frozen reading (never applied)
- **The measure:** solved right, by agent and condition, as x of N, with N from complete blocks only.
- **The test:** exact two-sided sign test on discordant pairs. A p above the limit is "we did not detect a difference
  in this sample", never a tie.
- **Primary comparisons,** with Holm at α = 0.10:
  - **P1:** B × A;
  - **P2:** C × A;
  - **P3:** Claude Code × Codex.

  The rest is exploratory or descriptive.
- **The verdict's scope:** this ~1,000-line system, these two agents and models at high effort, these 6 requests.
  Never "agents can/can't do COBOL".

## E8 · Pilot before freezing
- **The pilot:** condition A on all 6 tasks and condition C on T1, T3 and T5, one attempt per agent (18 runs, 9 paid).
  It does not enter the count. The limits come from the larger of A and C.
- **Ceiling or floor:** if condition A solves **≥ 11 of 12** or ≤ 1 of 12, adjust the difficulty of the tickets or the
  system before freezing, record it with a date, and run a second pilot if the change is large.
- **The lock margin is computed, not observed.** The CLI checks spend only between calls, so the margin is (session
  context × highest input price + max output per reply × output price) × the maximum number of concurrent calls. That
  is (250k × US$ 8/M + 32k × US$ 20/M) × 3 = **US$ 7.92 per attempt**, after amendments 1 and 4.
- **The budget:** a block starts only if spent + held + 3 × (lock + margin) ≤ US$ 65. Repetition 1 runs entirely before
  repetition 2, and only complete blocks count.
- **Infrastructure failures:** a failed attempt is redone from scratch in the same place, and its cost counts.

## E9 · Proofs before any agent (zero model cost)
1. The original COBOL and the Python reference match field by field on both data sets, over the chained days.
2. The base **fails** each task's hidden validation, exactly on its planted cases.
3. Each reference solution **passes** everything and compiles with `-std=ibm` and no new warning.
4. Each of the 5 mutants of each task **fails** at least one layer.
5. `daily.sh` returns the expected codes, and the interruptions behave as specified, with no duplicate posting.
6. **Request audit:** every decision the reference takes is in the ticket or in a visible convention.
7. `ROUNDED MODE NEAREST-EVEN` compiles with `-std=ibm` on GnuCOBOL 3.2.
8. Java compiles and its tests run without network.
9. The delivered repository has one commit, and no comment gives the bugs away.

## E10 · Isolation, network, privacy
- **The data:** everything is synthetic. The hidden data, the reference, the mutants and the expected output stay
  outside what the agent's container sees.
- **The network:** the agent's container has no direct egress. It goes through a proxy that allows only the model API
  hosts and lets 3 requests run per attempt (the rest wait in a queue).
  - Claude Code reaches `api.anthropic.com` and runs with `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`.
  - Codex reaches `chatgpt.com`, `auth.openai.com` and `api.openai.com`.
  - Web search is off by configuration too.
- **Credentials:** the API key enters only as an environment variable at run time.
- **The Codex login is the experiment's own.** It is created once in a separate `CODEX_HOME`, not the user's. Each
  attempt gets a writable copy, and the harness returns a renewed credential: validated JSON, a backup of the previous
  one, and an atomic swap. Codex attempts run one at a time.
- **Honest caveat:** commands the agent runs inside its container can read the credential and the key. The risk is low:
  the repository is synthetic, egress is restricted, and the container is discarded.
- **The validation** runs in another container with `--network none`.
- **Privacy:** nothing names a company, a client or personal context.

## Amendments (all 01/12/2026)

**Amendment 1** (an external review pasted after approval):
- the compaction window is fixed at 200,000 tokens in both agents (`--autocompact 200000`;
  `model_auto_compact_token_limit=200000`);
- the proxy limits each attempt to 3 concurrent requests;
- the margin uses the window plus 25% (250,000).

**Amendment 2** (Francisco: "how the agent suggests testing this automatically, a feature or a change"): the
`TESTING.md` request and its checklist (E6a), with results split feature / change.

**Amendment 3** (Francisco: "a contract test or integration between the COBOL and the Java piece"): `tests/integration.sh`
runs the real batch on every day in `data/inbox`, and Java must agree with EODCLOSE's control totals (count and sum of
credits and debits). It sits next to the field-by-field contract test. Hidden layer 4 runs the same check with the
agent's Java on the agent's `STMT`.

**Amendment 4** (Francisco: "yes ok"): the CLI allows 128,000 output tokens per reply, which would have pushed the margin
to about US$ 13.70 an attempt. Fixed `CLAUDE_CODE_MAX_OUTPUT_TOKENS=32000`; the margin goes back to US$ 7.92.

**Amendment 5** (after pilot 1: 18 of 18 solved; Francisco chose "a more legacy system"). E8's rule (≥ 11 of 12 in
condition A) required a harder task before freezing. The business rules stay whole in the tickets; the system changes:
1. the README keeps only how to build, run and test, the case format and the acceptance criterion; layouts and reject
   codes live in the copybooks and the code;
2. a second consumer of the statement, `STMTPRT` (step 4 of `daily.sh`), prints the customer statement (`PRINTOUT`, 80
   columns) and declares the `STMT` layout itself, without the copybook. A layout change (T6) must reach it, and T3's
   fee must appear printed;
3. EODCLOSE gains a `CLOSING-IN-BRL` line (closing balances converted to BRL, truncating), with the conversion logic
   copied inside it. T4 applies only to postings into EUR accounts, so changing this conversion too is a regression;
4. the tickets say what each output must show, including the printed statement, but not where in the code.

The reference, the solutions, the mutants and the proofs were redone, then a second pilot ran with condition A only
(6 tasks × 2 agents).

**Amendment 6** (Francisco, after pilot 2: 30 of 30 solved across both pilots). **The question changes.** The A/B/C
comparison and the collection are closed without running: with the ceiling in both pilots, it would only repeat
"everyone solved it".
- **Declared deviation:** the pilots, which by design did not count, become the video's material and are always
  identified as pilots. The 30 of 30 is context: six tasks, two versions of the system, two agents.
- **New question:** "The agents fixed the duplicate debit (T2). Would the tests they wrote notice if it came back?"
- **The evidence:** the reproduction `harness/repro_t2_adjacent.py` (no model call) and the mutation testing already
  recorded (E6).
- **What the script must say alongside:**
  - in pilot 2, both agents' tests let the same mutant through (`>` became `>=`: a debit repeated twice in a row
    passes); in pilot 1, Claude Code's tests caught it and Codex's did not;
  - the repository's own old test (`reject-codes`, which has an adjacent duplicate) catches that mutant. The new tests
    protected the ticket's case, not what already worked.
- **Title:** the working title was "Two AI Agents Fixed a COBOL Bug. Their Tests Missed It Coming Back.". The final
  title has "New Tests".

## Reviews of the drafts (pasted by Francisco, 01/12/2026)
- **Draft 1:**
  - mutation score only over valid cases (the PIT method);
  - complete business decisions in each ticket, with traceability;
  - atomic publication, with safe rerun as layer 5;
  - "no difference detected" never stated as a tie;
  - three primary comparisons with Holm;
  - budget arithmetic fixed.
- **Draft 2:**
  - ticket decisions completed, plus the request audit (proof 6);
  - field-by-field comparison by layout;
  - multi-day data across a month end;
  - the B condition limited to domain and conventions;
  - time as the real limit for both agents and dollars only as a lock;
  - validation with our own scripts;
  - a clean one-commit repository;
  - equal network and search for both agents;
  - a pilot;
  - more proofs.
- **Draft 3:**
  - the symlink swap instead of a directory rename;
  - mechanical agent × reference × base classification;
  - false confidence requires a declared finish;
  - denominators from collected blocks;
  - per-day isolated classification;
  - January history preloaded;
  - T4 exact midpoints and the plain-ROUNDED mutant;
  - complete layouts and the place of code 10;
  - the build compiles every `.cbl`.
- **Draft 4:**
  - condition C in the pilot;
  - record pairing keys;
  - the place of code 09;
  - the fee's `HISTORY` record;
  - a CLI-imposed lock with the block rule;
  - the full Holm calculation;
  - the experiment's own Codex login.
- **Draft 5:**
  - an infrastructure-failure rule;
  - wrong order fails;
  - a computed lock margin;
  - a protected return of the Codex credential;
  - the budget raised to US$ 65.
- **Draft 6:**
  - a US$ 8/M input price (1-hour cache write);
  - a fixed session context;
  - concurrency in the margin.

## Run log (condensed from `REGISTRO.md`, 01/12/2026)
**Toolchain and system**
- **Toolchain:** Debian trixie with `gnucobol3` (GnuCOBOL 3.2.0), javac 21, Python 3.13. Proof 7 passes:
  - 0.10 × 1.25 = 0.125 → half-even 0.12, plain ROUNDED 0.13;
  - 0.11 × 1.25 = 0.1375 → half-even 0.14, truncated 0.13.
- **The system:** copybooks and programs compile with `cobc -x -std=ibm -Wall` with **no warning**.
- **Proof 1:** on smoke data (seed 7) and then on the final data, COBOL and the Python reference match **byte for byte**
  in every file and return code. The final data uses seed 20270130 for the visible set and 20270129 for the hidden set.
- **Reference solutions:** all six match the reference byte for byte, with no warning.
- **Proofs 2–4 (42 validations): PASS.**
  - The base fails all 6 tasks, the 6 solutions pass, and the 30 mutants fail.
  - One T3 mutant ("the fee counts as a debit") passed, because it was equivalent to the solution. It was replaced by
    "fee before debit".
  - The POSTTXN kill became a deterministic hook: the statement is cut at 50 records and the job dies before EODCLOSE.
  - Proof 9: the hook variable was renamed `BANK_FAIL_POINT`. Proof 6: T3 now says which history date counts for the
    month.

**First external review of the code** (c427662), with four fixes:
- a reversal's original is found by ID **and** account;
- the comparison requires every file, byte for byte;
- `daily.sh` checks `CONTROL`, the link and the swap, and returns RC 8 "nothing published";
- visible tests fail when they test nothing.

The data were then regenerated with the same seeds. Proofs 1–4 passed again.

**Agents and runners**
- **Mutation harness:** a right case is valid, and a case with a wrong expected output comes out invalid.
- **Agent image:** Claude Code 2.1.332 and Codex 0.172.0, as a non-root user.
- **Proxy:** CONNECT only, an allowlist, 3 tunnels at a time. Tested: an allowed host answers, another gets 403, and
  without the proxy there is no route or DNS.
- **First paid call:** Claude Code smoke, US$ 0.03. It reported a 1M window and 128k output per reply, which led to
  amendment 4.
- **Codex smoke:** the only destination used was `chatgpt.com`. `*.oaiusercontent.com` and `ab.chatgpt.com` were
  blocked with no harm. No call to the auth endpoint, and no renewal.

**Pilot 1** (18 attempts: A on T1–T6, C on T1, T3, T5, one per agent; 45 min per attempt, US$ 4 lock).

A second external review arrived during the pilot. The loop was stopped and five fixes went in:
- cost is written to the ledger right after the agent, and an unknown cost is held;
- the hidden integration runs on every day;
- a test case may carry `STMT.java`, what the Java reader sees (printed by `StatementDump`), and a case with no
  expectation fails;
- each layer after 2 is protected;
- fake runs go to `work/rehearsals/`.

The five attempts made before the fix were revalidated with the new validation, and all were solved
(`work/revalidate-early.log`). Proofs 2–4 passed again.

**Result: 18 of 18 solved** (A 12 of 12, C 6 of 6):
- 2–6 minutes per attempt, and no limit hit;
- Claude Code mean US$ 1.11, max US$ 1.61;
- mutation score 1.0 in 16 of 18;
- `TESTING.md` written in all 18.

By E8 the task was too easy, so amendment 5 followed. The budget rule would also have allowed only 1 repetition:
US$ 10.06 + projection US$ 50.1 + 3 × (lock US$ 3.21 + margin US$ 7.92) = US$ 93.6 > US$ 65.

**Pilot 2** (after amendment 5, A only, rep 90). Proofs 2–4 passed on the legacy system (42 validations).
- **12 of 12 solved.** The agents found `STMTPRT` (T3, T6) and left the BRL total's conversion alone (T4).
- 2.7–6 minutes per attempt.
- Claude Code mean US$ 1.06, max US$ 1.56.
- Mutation score 1.0 in 9 of 12 and 0.8 in 3.
- Total spend: **US$ 16.43**.

**Amendment 6.** The collection was closed without running.

**Reproduction** (`harness/repro_t2_adjacent.py`, no model call):
- **The correct fixes** (reference, Claude Code's and Codex's from pilot 2) reject the repeat with `07` in A, B, A and
  in A, A.
- **The `>=` version** catches A, B, A, but in A, A **the debit is posted twice** and nothing is rejected.
- **The agents' tests on it:** all their valid tests stay green. Claude Code has 2 of 2 green; Codex has 3 of 4 green,
  and its fourth is invalid.
- **The old `reject-codes`** goes red.

**Script checks** (no paid call):
- Both pilot-2 T2 plans keep the whole old suite in CI, and neither agent changed an old case in T2 or T4.
- Codex's adjacent pair does not isolate the case.
- The other pilot-2 survivor, T4 `half-even-also-in-brl-total`, is caught by the old `conversion-truncates`.
- The old cases pass on the correct T2 and T4 fixes.
