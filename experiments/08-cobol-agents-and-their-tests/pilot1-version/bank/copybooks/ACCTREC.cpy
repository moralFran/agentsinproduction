      *----------------------------------------------------------------*
      * ACCTREC - ONE ACCOUNT (28 BYTES, RECORD SEQUENTIAL)            *
      * POSITIONS: NUMBER 1-10, KIND 11, CURRENCY 12-14,               *
      * BALANCE 15-21 (COMP-3), OVERDRAFT LIMIT 22-27 (COMP-3),        *
      * STATUS 28.                                                     *
      *----------------------------------------------------------------*
       01  ACCT-REC.
           05 ACCT-NUMBER       PIC 9(10).
           05 ACCT-KIND         PIC X.
              88 ACCT-CHECKING  VALUE 'C'.
              88 ACCT-SAVINGS   VALUE 'S'.
           05 ACCT-CURRENCY     PIC X(3).
           05 ACCT-BALANCE      PIC S9(11)V99 COMP-3.
           05 ACCT-OVERDRAFT    PIC S9(9)V99  COMP-3.
           05 ACCT-STATUS       PIC X.
              88 ACCT-ACTIVE    VALUE 'A'.
