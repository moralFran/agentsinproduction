      *----------------------------------------------------------------*
      * RPTREC - ONE LINE OF THE CLOSING REPORT (46 BYTES): LABEL 1-20,*
      * COUNT 21-29, VALUE 30-46 (SIGN, 13 DIGITS, POINT, 2 DECIMALS). *
      *----------------------------------------------------------------*
       01  RPT-REC.
           05 RPT-LABEL         PIC X(20).
           05 RPT-COUNT         PIC 9(9).
           05 RPT-VALUE         PIC +9(13).99.
