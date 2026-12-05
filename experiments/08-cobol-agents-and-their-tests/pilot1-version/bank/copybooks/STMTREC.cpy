      *----------------------------------------------------------------*
      * STMTREC - ONE STATEMENT LINE PER POSTED TRANSACTION (70 BYTES) *
      * POSITIONS: ACCOUNT 1-10, ID 11-22, TYPE 23, AMOUNT IN ACCOUNT  *
      * CURRENCY 24-35, CURRENCY 36-38, BALANCE AFTER 39-51,           *
      * DATE 52-59, FILLER 60-70.                                      *
      *----------------------------------------------------------------*
       01  STMT-REC.
           05 STMT-ACCT         PIC 9(10).
           05 STMT-ID           PIC X(12).
           05 STMT-TYPE         PIC X.
           05 STMT-AMOUNT       PIC 9(10)V99.
           05 STMT-CURRENCY     PIC X(3).
           05 STMT-BALANCE      PIC 9(11)V99.
           05 STMT-DATE         PIC 9(8).
           05 FILLER            PIC X(11).
