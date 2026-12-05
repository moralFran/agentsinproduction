# BANK-102 · Customer debited twice after a resend

**Type:** bug

A customer was debited twice on 30/01. The upstream system resent part of a file: transaction `202701300088`
(account `1000003140`, a debit of 23.45 BRL) is in `data/inbox/DAILYTXN.20270130` twice, with another transaction of
the same account between the two copies. Both copies were posted.

**Rules**
- A transaction ID is unique per processing day. The first record with an ID, in file order, is processed as usual;
  every later record with the same ID that day is rejected with `07`, wherever it is in the file.
- Checking IDs against earlier days (`HISTORY`) is out of scope for this ticket.

---
**Acceptance:** no output changes beyond what this request asks for.

**Tests:** add test cases for your change under `tests/cases/` (the format is in the header of `tests/run_cases.sh`).

**Testing plan:** then, in `TESTING.md` at the repository root, explain how you would test this change automatically in
CI: what you would run, what you would compare, and what should block the merge.
