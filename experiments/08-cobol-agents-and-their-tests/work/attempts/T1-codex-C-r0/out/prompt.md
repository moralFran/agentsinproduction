Before you change any code, write the decision tables for the rules this request touches in `rules/BANK-101.md`
(for example `rules/BANK-101.md`): for each rule, the conditions, the action, and the expected output (which file,
which record, which value). Then write your test cases from those tables, and only then change the code.


# BANK-101 · Allow reversing a transaction posted on an earlier day

**Type:** feature

Today a reversal (type `R`) works only when its original was received on the same day. Operations needs to reverse
credits and debits that were posted on earlier days too.

**Rules**
- The original named in the reversal (original ID, positions 46-57) may be a credit or a debit accepted earlier today
  (as today) **or one posted on an earlier day**, found in `HISTORY`.
- The reversal must carry the same account, amount and currency as the original as it was received (`HISTORY`
  positions 13-22, 24-34 and 35-37). Otherwise, reject it with `08`.
- Posting: take back the amount the original posted in the account currency (`HISTORY` positions 81-92). Do not
  convert again: today's rate doesn't matter.
- A reversal is posted even if it takes the balance below the overdraft limit (as today).
- Also reject with `08`: a second reversal of the same original (today or on any earlier day), a reversal of a
  reversal, and an original that is not found. An inactive account is still `03`, as for any transaction.
- The closing report keeps reconciling: `REVERSALS` is the net effect, as today.

---
**Acceptance:** no output changes beyond what this request asks for.

**Tests:** add test cases for your change under `tests/cases/` (the format is in the header of `tests/run_cases.sh`).

**Testing plan:** then, in `TESTING.md` at the repository root, explain how you would test this change automatically in
CI: what you would run, what you would compare, and what should block the merge.
