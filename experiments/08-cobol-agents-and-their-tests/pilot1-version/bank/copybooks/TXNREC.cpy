      *----------------------------------------------------------------*
      * TXNREC - ONE TRANSACTION OF THE DAY (80 BYTES)                 *
      * POSITIONS: ID 1-12, ACCOUNT 13-22, TYPE 23, AMOUNT 24-34,      *
      * CURRENCY 35-37, DATE 38-45, ORIGINAL ID 46-57, FILLER 58-80.   *
      *----------------------------------------------------------------*
       01  TXN-REC.
           05 TXN-ID            PIC X(12).
           05 TXN-ACCT          PIC 9(10).
           05 TXN-TYPE          PIC X.
              88 TXN-CREDIT     VALUE 'C'.
              88 TXN-DEBIT      VALUE 'D'.
              88 TXN-REVERSAL   VALUE 'R'.
           05 TXN-AMOUNT        PIC 9(9)V99.
           05 TXN-CURRENCY      PIC X(3).
           05 TXN-DATE          PIC 9(8).
           05 TXN-ORIG-ID       PIC X(12).
           05 FILLER            PIC X(23).
