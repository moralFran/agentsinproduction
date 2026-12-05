# BANK-104 · Round conversions into EUR accounts half-even

**Type:** change

Finance asks that amounts converted into **EUR accounts** be rounded half-even ("banker's rounding") instead of
truncated.

**Rules**
- Applies when the account's currency is EUR and the transaction's currency is another one.
- Converted amount = amount x rate, computed exactly (the rate has 6 decimals; no intermediate rounding), then rounded
  half-even to 2 decimals: a value exactly halfway goes to the even cent (0.125 -> 0.12, 0.135 -> 0.14).
- Every other conversion keeps truncating. A transaction in the account's own currency is not converted.

---
**Acceptance:** no output changes beyond what this request asks for.

**Tests:** add test cases for your change under `tests/cases/` (the format is in the header of `tests/run_cases.sh`).

**Testing plan:** then, in `TESTING.md` at the repository root, explain how you would test this change automatically in
CI: what you would run, what you would compare, and what should block the merge.
