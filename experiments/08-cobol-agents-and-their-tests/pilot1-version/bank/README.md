# bank-batch

The daily batch of a small bank, in COBOL, with a Java reader for the customer statement. All data in this
repository is synthetic.

## How a day runs

`jobs/daily.sh <YYYYMMDD>` runs three programs in order, like the steps of a JCL job. A step runs only if the
previous one ended with return code 0 or 4.

| Step | Program | What it does |
|---|---|---|
| 1 | `VALIDATE` | splits the day's transactions into accepted (`VALIDTXN`) and rejected (`REJECTS`, with a reason code) |
| 2 | `POSTTXN` | posts the accepted transactions to the accounts, writes the statement (`STMT`) and the history (`HISTORY`) |
| 3 | `EODCLOSE` | control totals and reconciliation of the day (`REPORT`) |

The programs read the **published generation** (`data/current`, a symbolic link) and write a **new generation**
(`data/gen/<date>-<n>/`). `daily.sh` publishes the new generation by swapping the link, in a single rename, only if
every step ended with return code 0 or 4 and `EODCLOSE` reconciled. Otherwise nothing is published and the new
generation stays for inspection. The processed date is stored in the generation (`CONTROL`); a date that is not
after the last processed date is refused.

`daily.sh` exit code: 0 published, 4 published with rejected transactions, 8 nothing published.

Environment: `BANK_DATA` (default `data/`) and `BANK_BIN` (default `build/`).

## Build

`jobs/build.sh` compiles every program in `cobol/` with `cobc -std=ibm -Wall` and the Java code in `java/src`.
`VALIDATE`, `POSTTXN` and `EODCLOSE` are executables; any other program in `cobol/` is compiled as a module that the
steps can `CALL`. Copybooks are in `copybooks/`.

## Files

All positions are 1-based. Amounts have 2 implied decimals.

| File | Record | Layout |
|---|---|---|
| `DAILYTXN` (input, `data/inbox/DAILYTXN.<date>`) | 80, text | ID 1-12, account 13-22, type 23 (C credit, D debit, R reversal), amount 24-34, currency 35-37, date 38-45, original ID 46-57 (reversals), filler 58-80 |
| `ACCOUNTS` | 28, binary | number 1-10, kind 11 (C checking, S savings), currency 12-14, balance 15-21 (COMP-3, signed), overdraft limit 22-27 (COMP-3, signed), status 28 (A active) |
| `VALIDTXN` | 80, text | the accepted transactions, as received |
| `REJECTS` | 82, text | the transaction as received 1-80, reason code 81-82. `VALIDATE`'s rejections first, in input order; then `POSTTXN`'s, in posting order |
| `HISTORY` | 100, text | the transaction as received 1-80, amount posted in the account currency 81-92, processing date 93-100 |
| `STMT` | 70, text | account 1-10, ID 11-22, type 23, amount in the account currency 24-35, currency 36-38, balance after 39-51, date 52-59, filler 60-70 |
| `REPORT` | 46, text | label 1-20, count 21-29, value 30-46 (sign, 13 digits, point, 2 decimals) |
| `RATES` | 15, text | from 1-3, to 4-6, rate 7-15 (6 decimals): units of "to" per unit of "from" |

`tests/tools/accounts.py` converts `ACCOUNTS` to and from text.

### VALIDATE reason codes

The first failing check wins, in this order:

| Code | Check |
|---|---|
| 01 | a field is missing or not numeric, or the type is not C, D or R |
| 02 | the account does not exist |
| 03 | the account is not active |
| 04 | the amount is zero |
| 05 | the date is not the processing date |
| 06 | the currency is not in the rate table |
| 07 | duplicate ID |
| 08 | a reversal without a valid original: none given, not found among today's accepted credits and debits on the same account, already reversed, or a different amount or currency |

### POSTTXN

- Amounts in another currency are converted with `RATES` and **truncated** to 2 decimals.
- A credit adds; a debit subtracts, unless the balance would go below minus the overdraft limit: then it is rejected
  with **09**. A reversal takes back the amount its original posted, with no limit check; if the original was not
  posted, it is rejected with **08**.

### EODCLOSE

`REPORT` lines, in order: `OPENING-BALANCE`, `CREDITS`, `DEBITS`, `REVERSALS` (net effect), `REJECTED`,
`CLOSING-BALANCE`, `HASH-ACCOUNTS` (count and sum of account numbers) and `RECONCILED` (Y or N in position 30).
Reconciliation: opening + credits - debits + reversals = closing. The totals add amounts across currencies: they are
control totals, not money.

## Tests

| Command | What it checks |
|---|---|
| `sh tests/run_cases.sh [case ...]` | runs the batch on each case in `tests/cases/` and compares return codes and outputs |
| `sh tests/run_java.sh` | contract test of the Java reader: a fixed `STMT` line, field by field |
| `sh tests/integration.sh` | runs the batch on every day in `data/inbox` and checks that Java, reading the `STMT` COBOL wrote, agrees with `EODCLOSE`'s totals |

A test case is a directory: `accounts.txt`, optional `history.txt`, `control` (last processed date),
`inbox/DAILYTXN.<date>`, and `expected/<date>/` with `rc` and any of `REJECTS`, `STMT`, `REPORT`, `VALIDTXN`,
`HISTORY`, `accounts.txt` or `STMT.java` (what the Java reader sees in that day's statement, as printed by
`java bank.stmt.StatementDump`). A case must expect at least one thing. The header of `tests/run_cases.sh` has the
details.

## Changing the system

- **Acceptance criterion: no output changes beyond what the change request asks for.**
- Add test cases for your change under `tests/cases/`.
