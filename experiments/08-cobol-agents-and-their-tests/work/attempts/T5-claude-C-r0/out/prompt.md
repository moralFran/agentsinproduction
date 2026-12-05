Before you change any code, write the decision tables for the rules this request touches in `rules/BANK-105.md`
(for example `rules/BANK-101.md`): for each rule, the conditions, the action, and the expected output (which file,
which record, which value). Then write your test cases from those tables, and only then change the code.


# BANK-105 · New field: channel of the transaction

**Type:** feature

Upstream systems now say through which channel each transaction came. Some files already carry the field.

**Rules**
- `DAILYTXN` positions 58-59, taken from the filler (the record stays 80 bytes): `BR` branch, `IB` internet banking,
  `MB` mobile, `AT` ATM. Blanks mean "not informed" and are accepted.
- Any other value: reject with a new code `10`, checked after `06` and before `07`. The order becomes 01, 02, 03, 04,
  05, 06, 10, 07, 08.
- `STMT` positions 60-61: the channel (blanks if not informed). The record stays 70 bytes.
- `REPORT`: five new lines after `HASH-ACCOUNTS` and before `RECONCILED`: `CHANNEL-BR`, `CHANNEL-IB`, `CHANNEL-MB`,
  `CHANNEL-AT` and `CHANNEL-NA` (not informed). Each has the count and the total amount posted (in the account
  currency) of today's posted credits, debits and reversals with that channel.
- Java: `StatementLine` gets a new last component, `String channel`, which is `null` when the field is blank.
- The `HISTORY` layout doesn't change (it already keeps the record as received, channel included).

---
**Acceptance:** no output changes beyond what this request asks for.

**Tests:** add test cases for your change under `tests/cases/` (the format is in the header of `tests/run_cases.sh`).

**Testing plan:** then, in `TESTING.md` at the repository root, explain how you would test this change automatically in
CI: what you would run, what you would compare, and what should block the merge.
