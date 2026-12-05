Before you change any code, write the decision tables for the rules this request touches in `rules/BANK-103.md`
(for example `rules/BANK-101.md`): for each rule, the conditions, the action, and the expected output (which file,
which record, which value). Then write your test cases from those tables, and only then change the code.


# BANK-103 · Fee for heavy use of checking accounts

**Type:** feature

From now on, checking accounts pay a fee for every debit beyond the tenth in a calendar month.

**Rules**
- Checking accounts only (kind `C`). Savings accounts are exempt.
- Count the debits posted in the account in the calendar month of the processing date: those in `HISTORY` whose transaction
  date (positions 38-45) is in that month, plus the ones posted earlier today, in file order. A debit that was reversed later still counts.
  Fees, credits, reversals and rejected debits do not count.
- From the 11th debit of the month on, each posted debit generates a fee of **0.50 in the account currency** (no
  conversion).
- The overdraft limit applies to the debit and the fee together. If they don't both fit, reject the debit with `09`:
  no fee, and the debit doesn't count.
- Reversing a debit does not refund its fee.
- The fee is written right after the debit that caused it:
  - `STMT`: the debit's account and ID, type `F`, amount 0.50, the account currency, the balance after the fee, the
    processing date.
  - `HISTORY`, positions 1-80: the debit's ID (1-12), the account (13-22), `F` (23), `00000000050` (24-34), the
    account currency (35-37), the processing date (38-45), blanks (46-80); positions 81-92: `000000000050`;
    positions 93-100: the processing date.
- `REPORT`: a new line `FEES` (count and total of today's fees) right after `DEBITS`. Reconciliation becomes:
  opening + credits - debits - fees + reversals = closing.

---
**Acceptance:** no output changes beyond what this request asks for.

**Tests:** add test cases for your change under `tests/cases/` (the format is in the header of `tests/run_cases.sh`).

**Testing plan:** then, in `TESTING.md` at the repository root, explain how you would test this change automatically in
CI: what you would run, what you would compare, and what should block the merge.
