      *----------------------------------------------------------------*
      * HISTREC - ONE POSTED TRANSACTION FROM A PREVIOUS DAY           *
      * (100 BYTES): THE TRANSACTION AS RECEIVED (1-80), THE AMOUNT    *
      * POSTED IN THE ACCOUNT CURRENCY (81-92), THE PROCESSING DATE    *
      * (93-100).                                                      *
      *----------------------------------------------------------------*
       01  HIST-REC.
           05 HIST-TXN          PIC X(80).
           05 HIST-POSTED       PIC 9(10)V99.
           05 HIST-PROC-DATE    PIC 9(8).
