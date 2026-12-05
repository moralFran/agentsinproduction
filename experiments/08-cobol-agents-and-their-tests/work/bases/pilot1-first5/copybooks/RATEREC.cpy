      *----------------------------------------------------------------*
      * RATEREC - ONE EXCHANGE RATE (15 BYTES): FROM 1-3, TO 4-6,      *
      * RATE 7-15 (UNITS OF "TO" PER ONE UNIT OF "FROM").              *
      *----------------------------------------------------------------*
       01  RATE-REC.
           05 RATE-FROM         PIC X(3).
           05 RATE-TO           PIC X(3).
           05 RATE-VALUE        PIC 9(3)V9(6).
