# Repository notes: domain and conventions

## Glossary
- **Account:** a checking (`C`) or savings (`S`) account, in one currency (BRL, USD or EUR). A checking account may
  have an overdraft limit: its balance may go down to minus that limit.
- **Transaction:** one record of the day's input: a credit (`C`) adds to the balance, a debit (`D`) takes from it, a
  reversal (`R`) takes back an earlier credit or debit, named by its original ID.
- **Posting:** applying an accepted transaction to its account. The posted amount is always in the account currency;
  a transaction in another currency is converted with the rate table.
- **Rejection:** a transaction that is not posted, with a two-digit reason code.
- **Statement:** one line per posted transaction, with the balance right after it. The Java side reads it for the
  customer apps.
- **History:** every posted transaction of earlier days, as received, with the amount posted and the processing date.
- **Generation:** the set of files of one processed day. A day is published as a whole or not at all.
- **Reconciliation / control totals:** the closing report checks that opening balances plus the day's movements
  equal the closing balances. The totals add amounts across currencies: they detect errors, they are not money.

## Copybook and record conventions
- One copybook per record layout, in `copybooks/`, named `<NAME>REC.cpy`; field names start with the record prefix
  (`TXN-`, `ACCT-`, `HIST-`, `STMT-`, `REJ-`, `RATE-`, `RPT-`).
- Every layout comment lists the 1-based positions of each field. Positions are the contract with other programs and
  with the Java reader: they are part of the interface.
- Amounts are `PIC 9(n)V99`: 2 implied decimals, no decimal point in the file.
- In `ACCOUNTS`, balances and limits are signed `COMP-3` (packed decimal): 7 bytes for `S9(11)V99`, 6 bytes for
  `S9(9)V99`, sign in the last half-byte (C positive, D negative).
- Text files are fixed width; a field that is not used is blank, not zero.
- Dates are `YYYYMMDD`.
- Reason codes are two digits, in `REJ-CODE`.
