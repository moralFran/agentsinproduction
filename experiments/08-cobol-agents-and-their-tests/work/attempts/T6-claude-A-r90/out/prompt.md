# BANK-106 · Statement shows a negative balance as positive

**Type:** bug

On 30/01, account `1000013960` ended transaction `202701300122` with a balance of -499.75, but the statement file, the
printed statement and the mobile app all show 499.75.

**Rules**
- `STMT` balance after: positions 39-52, a leading separate sign (`+` or `-`) followed by 13 digits with 2 implied
  decimals. The date moves to 53-60 and the filler to 61-70. The record stays 70 bytes.
- Java: `StatementReader` returns a negative `BigDecimal` when the sign is `-`. The amounts (always positive) don't
  change.
- Printed statement (`PRINTOUT`): the balance column stays where it is; column 62, right after it, shows `-` when the
  balance is negative and stays blank otherwise. Nothing else in the printout changes.

---
**Acceptance:** no output changes beyond what this request asks for.

**Tests:** add test cases for your change under `tests/cases/` (the format is in the header of `tests/run_cases.sh`).

**Testing plan:** then, in `TESTING.md` at the repository root, explain how you would test this change automatically in
CI: what you would run, what you would compare, and what should block the merge.
