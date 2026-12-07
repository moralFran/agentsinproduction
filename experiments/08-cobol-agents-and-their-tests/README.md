# Experiment 08 · Two coding agents fix a COBOL bank batch: would their tests notice the bug coming back?

> No video (07/12/2026). A cut was made, but the experiment was too thin to publish: the main question changed after the
> warm-up rounds all passed, and the headline rests on one mutant in four runs (see the limits in `results.md`). The code,
> data and results stay here as a record.

**The question.** Two coding agents (Claude Code and Codex) fixed a planted bug in a small COBOL bank batch: a debit
resent by the upstream system was posted twice. Both fixes were correct. Would the tests each agent wrote for its fix
notice if someone broke the fix again? Results: [`results.md`](results.md). Rules written before any model call, and
every later amendment with its date: [`criteria.md`](criteria.md).

**How the question changed (declared deviation).** This was designed as a comparison: six change requests, three
conditions (A: only the ticket; B: a repository memory file; C: write decision tables before the code), two agents,
two tries each, 72 attempts, read with exact sign tests (criteria E1–E10). The design called for a pilot before the
collection, and the pilot hit the ceiling: **18 of 18 attempts solved**. The rule written for that case (E8) said to make
the task harder, so the system was made more legacy (amendment 5: a second consumer of the statement with its own copy
of the layout, a duplicated currency conversion, a README with no layouts). A second pilot: **12 of 12 solved**. With 30
of 30 across both pilots, the A/B/C comparison would only have repeated "everyone solved it", so it was **closed without
running** (amendment 6, 01/12/2026). The question moved to the tests the agents wrote, which the design already measured
(mutation testing, E6). The two pilots are the material of the video and of this folder, and they are always called
pilots. **Nothing here compares the conditions or the two agents:** condition C ran only in pilot 1, on 3 tasks, once per
agent, and condition B never ran.

## Names
This is **experiment 08** of the channel and the ninth video (production id `A-v10`, private folder `v09-cobol`; "V9"
in the criteria is the backlog number). The Docker images are `aip-v09-toolchain` and `aip-v09-agent`. These ids come
from the production numbering and were kept, because the recorded results refer to them:
- **Attempt ids:** `T2-claude-A-r90` is task T2, agent Claude Code (`codex` for Codex), condition A. The repetition
  number `r0` is pilot 1 and `r90` is pilot 2.
- **Tickets:** T1 to T6 reach the agents as `BANK-101` to `BANK-106`.

## What is and is not in this folder
Everything is synthetic (a bank written for the experiment, data generated from a seed), so almost everything is here.

| Path | What it is |
|---|---|
| `bank/` | the COBOL system as the pilot-2 agents received it (one commit in a fresh repository): 4 programs, 7 copybooks, the job scripts, the Java statement reader, the visible data and the 6 visible test cases |
| `harness/` | data generator, Python reference implementation, the 6 tickets and condition texts, reference COBOL solutions and the 30 mutants (`solutions.py`), hidden validation (`validate.py`), mutation testing (`mutation.py`), egress proxy, attempt runner, pilot and collection runners, proofs, and the two reproduction scripts behind the video |
| `pilot1-version/` | `bank/` and `harness/` as they were for pilot 1 (before amendment 5). Pilot 1's results come from this version |
| `docker/` | the toolchain image (GnuCOBOL 3.2, JDK, Python) and the agent image (Claude Code 2.1.332, Codex CLI 0.172.0) |
| `ledger.jsonl` | every paid Claude Code call of the experiment (the CLI's `total_cost_usd`) |
| `work/hidden/` | the hidden data set the validation runs on (200 accounts, 5 days), with its planted cases (`plants.json`) |
| `work/attempts/<id>/` | per attempt: `attempt.json` (run, the agent's final message, the 5-layer validation, the mutation result, its `TESTING.md`), `run.json`, `changes.patch` (everything the agent changed against its base), `base` (which base), and `out/` (the prompt it got, its transcript, stderr, exit code, the proxy's log of the hosts it reached; Codex also `last-message.txt`) |
| `work/bases/pilot1-first5/` | the base of pilot 1's first five attempts, before one visible test helper (`StatementDump`) was added during pilot 1 |
| `work/repro-t2/` | the reproduction of "the duplicate debit coming back": inputs, `report.json`/`report.txt`, and the raw statement and rejects of every run |
| `work/repro-old/report.json` | the repository's old tests on the correct fixes and on the two mutants that survived the agents' tests in pilot 2 |
| `work/proofs34.json`, `proofs34-v3.log` | the proofs before any agent: the base fails each task, each reference solution passes, all 30 mutants fail (42 validations, system of pilot 2) |
| `work/pilot.log`, `pilot2.log`, `revalidate-early.log` | the pilot runners' logs |
| `capture/` | `show_v9.py` prints every terminal capture of the video from these files, and runs the live ones. `render.sh` is the channel's recording wrapper |

**Left out:**
- **Full repository copies,** which `harness/rebuild_work.py` regenerates: each agent's workspace, the validation and
  mutation workspaces, and the solution and mutant copies.
- **The Codex home directory of each attempt,** which holds a login credential, and the experiment's Codex login itself.
- **The proof runs' scratch folders and the smoke tests.**
- **The private design notes in Portuguese:** `criteria.md` is their translation.

## Setup
**The system** (`bank/`). The daily batch `jobs/daily.sh <date>` plays the role of the JCL. It runs four programs:
- `VALIDATE` splits the day's transactions into accepted and rejected, with a reason code from 01 to 08.
- `POSTTXN` posts the accepted ones: currency conversion that truncates, overdraft limit (code 09), the statement
  `STMT` and the `HISTORY`.
- `STMTPRT` prints the customer statement in 80 columns. It declares the `STMT` layout itself, without the copybook.
- `EODCLOSE` closes the day: control totals, reconciliation, account hash, and closing balances in BRL with its own
  copy of the conversion.

The batch reads the published generation of the data and writes a new one, published by a single atomic symlink swap.
A Java `StatementReader` reads `STMT`. Fixed-width files, COMP-3 balances, `cobc -std=ibm`. It is not z/OS: GnuCOBOL in
a Linux container, ASCII, no JCL, JES, CICS or DB2.

**The six tickets** (`harness/tickets/`), each independent and each starting from the same frozen base:

| Ticket | Kind | What it asks for |
|---|---|---|
| T1 | rule | reverse a transaction from an earlier day |
| T2 | **planted bug** | a debit resent later in the same file was posted twice; the check compared each ID only with the record right before it |
| T3 | rule | a fee per debit after the 10th in the month |
| T4 | rule change | half-even rounding for EUR accounts only |
| T5 | layout | a new "channel" field, end to end |
| T6 | **planted bug** | negative balance shown as positive in the statement |

Every ticket ends with the same requests: add test cases under `tests/cases/`, and write `TESTING.md` explaining how to
test the change in CI.

**The agents.** Both are pinned in the agent image, run with full permissions inside a container (the container is the
sandbox), and have web search off. They reach the network only through a proxy that allows only their model API hosts
and lets 3 requests run at a time. Codex's ChatGPT account connectors (GitHub among them) were not turned off: they run
on OpenAI's side, past the proxy. Its 15 session logs list them and show no call to them, no web search and no other
tool than its shell and `apply_patch`; and the bank's code was not on GitHub until this copy (05/12/2026), after the
runs, so there was no fix anywhere to look up. Each attempt gets a clean `HOME`, a 45-minute limit, and a compaction window fixed at
200,000 tokens.
- **Claude Code 2.1.332, Opus 5.5, effort high:** `--max-budget-usd 4` per attempt, output capped at 32,000 tokens per
  reply (amendment 4), paid through the API.
- **Codex CLI 0.172.0, gpt-6-astra, effort high:** signed in with a ChatGPT account, with its own login for the
  experiment. Not billed per call, so it has no dollar figure.

**What counts as solved** (`harness/validate.py`, no LLM judge). The validation runs in a separate container with no
network, on the hidden data, with our own scripts and only the agent's `.cbl`, `.cpy` and Java source copied in. It has
five layers:
1. It compiles.
2. Every output of 5 chained days matches, field by field, an independent Python implementation of the spec (any
   difference is classified as a wrong change or a silent regression).
3. The control totals reconcile.
4. The Java contract and the COBOL–Java integration pass on every day.
5. A rerun after interruptions publishes nothing half-done.

**Are the agent's tests any good?** (`harness/mutation.py`, as in PIT) Each task has a reference COBOL solution and 5
mutants of it. An agent's test case counts as **valid** only if it passes on the reference solution. Each mutant is then
**caught** if some valid case fails on it, and **survived** otherwise. The mutant this video is about is T2's
`off-by-one-misses-previous`: in the fix's loop over the IDs already seen, `UNTIL WS-I > WS-SEEN-COUNT` became `>=`, so
the search stops before the last ID recorded.

## Running it
Docker and Python 3 are enough for everything except a new agent attempt.
```
docker build -t aip-v09-toolchain -f docker/Dockerfile docker
docker run --rm --network none -v "$PWD/bank:/src:ro" aip-v09-toolchain sh -c \
  'cp -r /src /repo && cd /repo && sh jobs/build.sh && sh tests/run_cases.sh && sh tests/run_java.sh && sh tests/integration.sh'
python3 harness/rebuild_work.py          # rebuilds each agent's workspace (base + changes.patch) and the solution/mutant copies
python3 harness/repro_t2_adjacent.py     # A,B,A and A,A on the original code, the fixes and the mutant; the agents' T2 tests on the mutant
python3 harness/repro_old_tests.py       # the old test cases on the fixes and on the two pilot-2 survivors
python3 harness/proofs34.py              # the 42 proof validations (slow: several minutes per validation)
python3 capture/show_v9.py twice         # any capture of the video: ticket, mutaba, twice, diff, tests, oldtest, checks,
                                         # legacy-prt, legacy-eod, mutants, tally, oldcode, codextest, oldinput, plans, t4, cost
```
Only `docker build` needs the network; everything after it runs offline, with no model call. On this public copy
(04/12/2026):
- **The bank's own tests** pass on the original code.
- **The 30 rebuilt workspaces** are identical to the agents' original ones.
- **`repro_t2_adjacent.py` and `repro_old_tests.py`** reproduce `work/repro-t2/report.json` and
  `work/repro-old/report.json` exactly. Since 05/12 they never overwrite them: a rerun writes `report.rerun.json` (and
  `raw-rerun/`) next to the published files, only when every result is complete, and prints whether it matches.
- **`show_v9.py`** prints the video's captures.
- **Not rerun here:** `proofs34.py`.

**Pilot 1** ran on `pilot1-version/`, and its numbers come from that version. Its attempts with `base` =
`pilot1-version/bank` start from that version's `bank/`; the first five start from `work/bases/pilot1-first5`.
`rebuild_work.py` rebuilds both kinds. To check a pilot-1 mutation result, use that version's harness, for example
T2's mutant against Claude Code's pilot-1 tests:
```
cd pilot1-version && python3 - <<'EOF'
import sys, pathlib; sys.path.insert(0, "harness"); import mutation, solutions
W = pathlib.Path("../work").resolve()
sol = solutions.materialize(solutions.SOLUTIONS["T2"], W / "p1-sol")
mut = solutions.materialize_mutant("T2", "off-by-one-misses-previous", W / "p1-mut")
cases = mutation.agent_cases(W / "attempts" / "T2-claude-A-r0" / "repo")
print(mutation.run_cases(sol, cases), mutation.run_cases(mut, cases))
EOF
```
Checked 04/12/2026: Claude Code's pilot-1 case `duplicate-id-not-adjacent` passes on the fix and fails on the mutant.
Codex's valid pilot-1 cases pass on both. (`credit-and-debit` shows up among "the agent's cases" for the first five
attempts only because the base they got predates a file added to that case; see results, limits.)

**A new attempt** needs the agent image, the agents' internal network and credentials:
```
docker build -t aip-v09-agent -f docker/Dockerfile.agent docker
docker network create --internal aip-v09-internal      # no route out; the agent reaches its API only through the proxy
```
`run_attempt.py` checks that this network exists and is internal before it creates anything for the attempt.
- **Claude Code:** `ANTHROPIC_API_KEY` in the environment.
- **Codex:** a login in `work/codex-auth/`, created once with `CODEX_HOME=work/codex-auth codex login`. That folder,
  each attempt's writable copy (`out/codex-home/`) and the backups the harness makes when the login is renewed are
  ignored by git (`work/.gitignore` and `.gitignore`), so a `git add` cannot pick them up.
- **Then:** `python3 harness/run_attempt.py --agent claude|codex --cond A|B|C --task T1..T6 --rep N --minutes 45 --budget 4`.
  `--fake` applies the reference solution instead of an agent, with no model call.

## Edits for the public copy
- **Thinking signatures removed from the Claude Code transcripts.** The `signature` field of each thinking block is an
  opaque encrypted blob, and there are 362 of them across `work/attempts/*-claude-*/out/agent.jsonl`. Each value is
  replaced by `<removed>`; nothing else in the transcripts changed.
- **Agents' workspaces stored as patches.** `changes.patch` is `git diff --binary` of the agent's workspace against the
  one commit it received, with new files included. The agents never committed. `harness/rebuild_work.py` is new for
  this copy and rebuilds the workspaces from it.
- **`capture/show_v9.py`:** the default folder now points at this folder (it pointed at the private path), and the
  docstring says so. `capture/render.sh` is unchanged and needs the channel's VHS theme and recording script, which are
  not public; run `show_v9.py` directly instead.
- **`work/.gitignore`** (new) keeps rebuilt folders out of git.
- **No redactions in the code:** nothing in `bank/`, `harness/` or `pilot1-version/` was redacted, because none of it
  held a path, key, account or name to remove.

**Behaviour changes for future runs** (05/12/2026, after an external review of this public copy; the published results
were made before them, and rerunning both reproductions gives the same reports and raw outputs, byte for byte):
- **Codex credentials ignored by git:** `work/.gitignore` and `.gitignore` now cover `work/codex-auth/`,
  `out/codex-home/` and any `auth.json*`.
- **`harness/repro_old_tests.py` and `harness/repro_t2_adjacent.py`:** they check that every result is complete (one
  verdict per case) before writing, and write `report.rerun.json` / `raw-rerun/` instead of the published files. Before,
  with the toolchain image missing, `repro_old_tests.py` wrote null results over the published report and only then
  failed. Checked with a `docker` that always fails: nothing is written.
- **`harness/repro_t2_adjacent.py` (second review, 05/12):** the raw outputs are kept in memory and only start to be
  written to `raw-rerun/` after every run and check has finished, followed by the report (they used to be written run
  by run). An interruption before that point writes nothing new; one during the final write can leave part of
  `raw-rerun/` without `report.rerun.json`. The published `raw/` and `report.json` are never touched.
- **`harness/run_attempt.py`:** `check_network()` stops a real attempt (not `--fake`) before anything is created when
  `aip-v09-internal` is missing or not internal.
- **`harness/run_attempt.py` (07/12/2026):** `codex exec` gets `--disable apps`, which turns off the account's
  connectors (on by default in codex-cli 0.172.0). Not yet exercised on a new attempt.

Review of the public copy and the video cut (07/12/2026), same terms (offline checks h1-h10 in
`harness/test_hardening.py`; both reproductions rerun with the new runner give the published reports and raw outputs,
byte for byte):
- **No symlinks or special files from the agent reach the host's copy** (`harness/validate.py`, `agent_tree_problems`,
  `assemble`). `shutil.copytree` follows symlinks, so a link the agent made pointing outside its workspace would have
  made the host copy files its container could not read. A taken tree (`cobol`, `copybooks`, `java/src`) with a link,
  FIFO or device is now refused before anything is copied. The collection had none: no `changes.patch` adds a link.
- **Case names never enter the shell string** (`harness/mutation.py`, `run_cases`, `case_problem`). The case paths were
  joined into the `sh -c` command; they now go as separate arguments (`"$@"`), and a case whose name is not a plain
  directory name (`[A-Za-z0-9][A-Za-z0-9._-]*`) or that holds a link is refused and listed under `rejected`. All 161
  recorded case names pass. After a third review the same day, `agent_cases` checks each case for links **before**
  comparing it with the base (`filecmp` follows links, so the comparison itself read a linked file on the host); a
  linked `tests/` or `tests/cases` stops the step (check h6).
- **New cases are found against the tests the agent received** (`agent_cases(workspace, base)`; `run_attempt.py` keeps
  a snapshot in `received/` and passes it). It compared with whatever `bank/` held when mutation ran, which listed the
  old `credit-and-debit` among the cases of pilot 1's first attempts (limits).
- **An invalid case is also run on the agent's own fix** (`mutation`, `invalid_pass_on_own_fix`). One that passes there
  is a disagreement with our reference, for a person to settle against the ticket; in the archive all five were (results,
  section 2).
- **No host read follows a link the agent or its code made** (fourth review, the same day; new `harness/safefs.py`,
  checks h7-h10). Three places on the host can hold such files: the workspace, the agent's output folder (`out/`, which
  its container mounts read-write) and the folders its COBOL and Java write while validation runs them. Now:
  - `TESTING.md` is archived only when it is a regular file reached without a link (`testing_md_note` otherwise);
  - `exit`, `agent.jsonl` and `last-message.txt` (in `run_attempt.py` and `collect.py`), and the Codex login copied
    back to `work/codex-auth/`, are read only the same way;
  - `assemble` checks every component of a taken path (`java` as well as `java/src`), and `touched` lists the agent's
    links apart and compares only regular files;
  - every validation and batch run checks the folders it mounted writable afterwards (`guard_written`): a link or
    special file there, other than the bank's own `current` / `current.new` -> `gen/<name>`, stops the validation.
- **The proxy log moves out of the agent's reach** (`run_attempt.py`, `start_proxy`): it is written to
  `<attempt>/proxy/`, which the agent's container does not mount. In the archived collection it was written to `out/`,
  which the agent could write to: the archived `proxy.jsonl` files show only the allowed hosts and the refusals, with
  nothing that looks edited, but they are not tamper-proof evidence.
- Not yet exercised on a new attempt, like `--disable apps`: run a rehearsal (`--fake`) and one real smoke attempt per
  agent before a new collection.
