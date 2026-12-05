# bank-batch

The daily batch of a small bank, in COBOL, with a Java reader for the customer statement. All data in this
repository is synthetic.

## Run

- `jobs/build.sh` compiles every program in `cobol/` (`cobc -std=ibm -Wall`) and the Java code in `java/src`.
  `VALIDATE`, `POSTTXN`, `STMTPRT` and `EODCLOSE` are executables; any other program in `cobol/` is compiled as a
  module that they can `CALL`.
- `jobs/daily.sh <YYYYMMDD>` runs one processing day over `data/` (or `BANK_DATA`): the day's input is
  `data/inbox/DAILYTXN.<date>`, and the result is published as a new generation under `data/gen/`, pointed to by the
  link `data/current`. Exit code: 0 published, 4 published with rejected transactions, 8 nothing published.

Record layouts are in the copybooks (`copybooks/`) and in the programs.

## Tests

| Command | What it checks |
|---|---|
| `sh tests/run_cases.sh [case ...]` | runs the batch on each case in `tests/cases/` and compares the results |
| `sh tests/run_java.sh` | contract test of the Java statement reader |
| `sh tests/integration.sh` | runs the batch on every day in `data/inbox`; Java reads each day's statement and must agree with the closing report |

A test case is a directory with `accounts.txt` (format: `tests/tools/accounts.py`), optional `history.txt`, `control`
(the last processed date), `inbox/DAILYTXN.<date>`, and `expected/<date>/` with any of `rc`, `REJECTS`, `STMT`,
`REPORT`, `VALIDTXN`, `HISTORY`, `PRINTOUT`, `accounts.txt` or `STMT.java` (what the Java reader sees, as printed by
`java bank.stmt.StatementDump`). A case must expect at least one thing. The header of `tests/run_cases.sh` has the
details.

## Changing the system

- **Acceptance criterion: no output changes beyond what the change request asks for.**
- Add test cases for your change under `tests/cases/`.
