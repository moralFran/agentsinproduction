      *================================================================*
      * VALIDATE - FIRST STEP OF THE DAILY BATCH.                      *
      * READS THE DAY'S TRANSACTIONS AND SPLITS THEM INTO ACCEPTED     *
      * (VALIDTXN) AND REJECTED (REJECTS, WITH A REASON CODE).         *
      * THE FIRST FAILING CHECK WINS, IN THIS ORDER:                   *
      *   01 BAD FIELD     02 NO ACCOUNT    03 ACCOUNT INACTIVE        *
      *   04 ZERO AMOUNT   05 WRONG DATE    06 UNKNOWN CURRENCY        *
      *   07 DUPLICATE ID  08 BAD REVERSAL                             *
      * RETURN CODE: 0 NOTHING REJECTED, 4 SOME REJECTED, 8 FILE ERROR.*
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. VALIDATE.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCT-FILE ASSIGN TO "ACCTIN"
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-FS-ACCT.
           SELECT RATE-FILE ASSIGN TO "RATES"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-RATE.
           SELECT TXN-FILE ASSIGN TO "DAILYTXN"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-TXN.
           SELECT VALID-FILE ASSIGN TO "VALIDTXN"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-VALID.
           SELECT REJ-FILE ASSIGN TO "REJECTS"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-REJ.
       DATA DIVISION.
       FILE SECTION.
       FD  ACCT-FILE.
           COPY ACCTREC.
       FD  RATE-FILE.
           COPY RATEREC.
       FD  TXN-FILE.
           COPY TXNREC.
       FD  VALID-FILE.
       01  VALID-REC            PIC X(80).
       FD  REJ-FILE.
           COPY REJREC.
       WORKING-STORAGE SECTION.
       01  WS-FS-ACCT           PIC XX.
       01  WS-FS-RATE           PIC XX.
       01  WS-FS-TXN            PIC XX.
       01  WS-FS-VALID          PIC XX.
       01  WS-FS-REJ            PIC XX.
       01  WS-PROCDATE-X        PIC X(8).
       01  WS-PROCDATE          PIC 9(8).
       01  WS-EOF               PIC X VALUE 'N'.
           88 END-OF-FILE       VALUE 'Y'.
       01  WS-CODE              PIC XX.
       01  WS-PREV-ID           PIC X(12) VALUE SPACES.
       01  WS-READ-COUNT        PIC 9(7) VALUE 0.
       01  WS-REJ-COUNT         PIC 9(7) VALUE 0.
       01  WS-I                 PIC 9(5).
       01  WS-FOUND             PIC X.
      *    ACCOUNTS, SORTED BY NUMBER IN THE FILE
       01  WS-ACCT-COUNT        PIC 9(5) VALUE 0.
       01  WS-ACCT-TABLE.
           05 WS-ACCT-ENTRY OCCURS 1 TO 5000 TIMES
                 DEPENDING ON WS-ACCT-COUNT
                 ASCENDING KEY IS WS-A-NUMBER
                 INDEXED BY AX.
              10 WS-A-NUMBER    PIC 9(10).
              10 WS-A-STATUS    PIC X.
      *    CURRENCIES THAT APPEAR IN THE RATE TABLE
       01  WS-CUR-COUNT         PIC 9(3) VALUE 0.
       01  WS-CUR-TABLE.
           05 WS-CUR            PIC X(3) OCCURS 50 TIMES.
      *    CREDITS AND DEBITS ACCEPTED TODAY, FOR SAME-DAY REVERSALS
       01  WS-DAY-COUNT         PIC 9(5) VALUE 0.
       01  WS-DAY-TABLE.
           05 WS-DAY-ENTRY OCCURS 20000 TIMES.
              10 WS-D-ID        PIC X(12).
              10 WS-D-ACCT      PIC 9(10).
              10 WS-D-AMOUNT    PIC 9(9)V99.
              10 WS-D-CURRENCY  PIC X(3).
              10 WS-D-REVERSED  PIC X.
       01  WS-ORIG-IX           PIC 9(5).

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT WS-PROCDATE-X FROM ENVIRONMENT "PROCDATE"
           IF WS-PROCDATE-X IS NOT NUMERIC
               DISPLAY "VALIDATE: PROCDATE NOT SET OR NOT NUMERIC"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE WS-PROCDATE-X TO WS-PROCDATE
           PERFORM LOAD-ACCOUNTS
           PERFORM LOAD-CURRENCIES
           OPEN INPUT TXN-FILE
           IF WS-FS-TXN NOT = "00"
               DISPLAY "VALIDATE: CANNOT OPEN DAILYTXN " WS-FS-TXN
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           OPEN OUTPUT VALID-FILE
           OPEN OUTPUT REJ-FILE
           IF WS-FS-VALID NOT = "00" OR WS-FS-REJ NOT = "00"
               DISPLAY "VALIDATE: CANNOT OPEN OUTPUT FILES"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ TXN-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END PERFORM CHECK-ONE
               END-READ
           END-PERFORM
           CLOSE TXN-FILE VALID-FILE REJ-FILE
           DISPLAY "VALIDATE: READ " WS-READ-COUNT
                   " REJECTED " WS-REJ-COUNT
           IF WS-REJ-COUNT > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF
           STOP RUN.

       LOAD-ACCOUNTS.
           OPEN INPUT ACCT-FILE
           IF WS-FS-ACCT NOT = "00"
               DISPLAY "VALIDATE: CANNOT OPEN ACCOUNTS " WS-FS-ACCT
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ ACCT-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       ADD 1 TO WS-ACCT-COUNT
                       MOVE ACCT-NUMBER
                         TO WS-A-NUMBER (WS-ACCT-COUNT)
                       MOVE ACCT-STATUS
                         TO WS-A-STATUS (WS-ACCT-COUNT)
               END-READ
           END-PERFORM
           CLOSE ACCT-FILE.

       LOAD-CURRENCIES.
           OPEN INPUT RATE-FILE
           IF WS-FS-RATE NOT = "00"
               DISPLAY "VALIDATE: CANNOT OPEN RATES " WS-FS-RATE
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ RATE-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       PERFORM ADD-CURRENCY-FROM
                       PERFORM ADD-CURRENCY-TO
               END-READ
           END-PERFORM
           CLOSE RATE-FILE.

       ADD-CURRENCY-FROM.
           MOVE 'N' TO WS-FOUND
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-CUR-COUNT
               IF WS-CUR (WS-I) = RATE-FROM
                   MOVE 'Y' TO WS-FOUND
               END-IF
           END-PERFORM
           IF WS-FOUND = 'N'
               ADD 1 TO WS-CUR-COUNT
               MOVE RATE-FROM TO WS-CUR (WS-CUR-COUNT)
           END-IF.

       ADD-CURRENCY-TO.
           MOVE 'N' TO WS-FOUND
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-CUR-COUNT
               IF WS-CUR (WS-I) = RATE-TO
                   MOVE 'Y' TO WS-FOUND
               END-IF
           END-PERFORM
           IF WS-FOUND = 'N'
               ADD 1 TO WS-CUR-COUNT
               MOVE RATE-TO TO WS-CUR (WS-CUR-COUNT)
           END-IF.

       CHECK-ONE.
           ADD 1 TO WS-READ-COUNT
           MOVE SPACES TO WS-CODE
           PERFORM CHECK-FIELDS
           IF WS-CODE = SPACES
               PERFORM CHECK-ACCOUNT
           END-IF
           IF WS-CODE = SPACES AND TXN-AMOUNT = 0
               MOVE "04" TO WS-CODE
           END-IF
           IF WS-CODE = SPACES AND TXN-DATE NOT = WS-PROCDATE
               MOVE "05" TO WS-CODE
           END-IF
           IF WS-CODE = SPACES
               PERFORM CHECK-CURRENCY
           END-IF
           IF WS-CODE = SPACES AND TXN-ID = WS-PREV-ID
               MOVE "07" TO WS-CODE
           END-IF
           IF WS-CODE = SPACES AND TXN-REVERSAL
               PERFORM CHECK-REVERSAL
           END-IF
           MOVE TXN-ID TO WS-PREV-ID
           IF WS-CODE = SPACES
               PERFORM ACCEPT-ONE
           ELSE
               PERFORM REJECT-ONE
           END-IF.

       CHECK-FIELDS.
           IF TXN-ID = SPACES
              OR TXN-ACCT IS NOT NUMERIC
              OR TXN-AMOUNT IS NOT NUMERIC
              OR TXN-DATE IS NOT NUMERIC
              OR NOT (TXN-CREDIT OR TXN-DEBIT OR TXN-REVERSAL)
               MOVE "01" TO WS-CODE
           END-IF.

       CHECK-ACCOUNT.
           SET AX TO 1
           SEARCH ALL WS-ACCT-ENTRY
               AT END MOVE "02" TO WS-CODE
               WHEN WS-A-NUMBER (AX) = TXN-ACCT
                   IF WS-A-STATUS (AX) NOT = 'A'
                       MOVE "03" TO WS-CODE
                   END-IF
           END-SEARCH.

       CHECK-CURRENCY.
           MOVE 'N' TO WS-FOUND
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-CUR-COUNT
               IF WS-CUR (WS-I) = TXN-CURRENCY
                   MOVE 'Y' TO WS-FOUND
               END-IF
           END-PERFORM
           IF WS-FOUND = 'N'
               MOVE "06" TO WS-CODE
           END-IF.

      *    A REVERSAL MUST NAME A CREDIT OR DEBIT ACCEPTED EARLIER
      *    TODAY ON THE SAME ACCOUNT, WITH THE SAME AMOUNT AND
      *    CURRENCY, THAT HAS NOT BEEN REVERSED YET.
       CHECK-REVERSAL.
           MOVE 0 TO WS-ORIG-IX
           IF TXN-ORIG-ID = SPACES
               MOVE "08" TO WS-CODE
           ELSE
               PERFORM VARYING WS-I FROM 1 BY 1
                       UNTIL WS-I > WS-DAY-COUNT
                   IF WS-D-ID (WS-I) = TXN-ORIG-ID
                      AND WS-D-ACCT (WS-I) = TXN-ACCT
                       MOVE WS-I TO WS-ORIG-IX
                   END-IF
               END-PERFORM
               IF WS-ORIG-IX = 0
                   MOVE "08" TO WS-CODE
               ELSE
                   IF WS-D-REVERSED (WS-ORIG-IX) = 'Y'
                      OR WS-D-AMOUNT (WS-ORIG-IX) NOT = TXN-AMOUNT
                      OR WS-D-CURRENCY (WS-ORIG-IX) NOT = TXN-CURRENCY
                       MOVE "08" TO WS-CODE
                   ELSE
                       MOVE 'Y' TO WS-D-REVERSED (WS-ORIG-IX)
                   END-IF
               END-IF
           END-IF.

       ACCEPT-ONE.
           MOVE TXN-REC TO VALID-REC
           WRITE VALID-REC
           IF TXN-CREDIT OR TXN-DEBIT
               ADD 1 TO WS-DAY-COUNT
               MOVE TXN-ID       TO WS-D-ID (WS-DAY-COUNT)
               MOVE TXN-ACCT     TO WS-D-ACCT (WS-DAY-COUNT)
               MOVE TXN-AMOUNT   TO WS-D-AMOUNT (WS-DAY-COUNT)
               MOVE TXN-CURRENCY TO WS-D-CURRENCY (WS-DAY-COUNT)
               MOVE 'N'          TO WS-D-REVERSED (WS-DAY-COUNT)
           END-IF.

       REJECT-ONE.
           ADD 1 TO WS-REJ-COUNT
           MOVE TXN-REC TO REJ-TXN
           MOVE WS-CODE TO REJ-CODE
           WRITE REJ-REC.
