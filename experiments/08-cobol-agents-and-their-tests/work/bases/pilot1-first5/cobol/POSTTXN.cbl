      *================================================================*
      * POSTTXN - SECOND STEP OF THE DAILY BATCH.                      *
      * POSTS THE ACCEPTED TRANSACTIONS (VALIDTXN), IN FILE ORDER, TO  *
      * THE ACCOUNTS. WRITES THE NEW ACCOUNTS FILE, ONE STATEMENT LINE *
      * PER POSTED TRANSACTION, AND THE HISTORY (PREVIOUS DAYS PLUS    *
      * TODAY). CONVERTS TO THE ACCOUNT CURRENCY WITH THE RATE TABLE,  *
      * TRUNCATING TO 2 DECIMALS.                                      *
      * REJECTS, APPENDED TO REJECTS AFTER THOSE OF VALIDATE:          *
      *   09 DEBIT BEYOND THE OVERDRAFT LIMIT                          *
      *   08 REVERSAL OF A TRANSACTION THAT WAS NOT POSTED             *
      * RETURN CODE: 0 ALL POSTED, 4 SOME REJECTED, 8 FILE ERROR.      *
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. POSTTXN.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCT-IN ASSIGN TO "ACCTIN"
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-FS-AIN.
           SELECT ACCT-OUT ASSIGN TO "ACCTOUT"
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-FS-AOUT.
           SELECT RATE-FILE ASSIGN TO "RATES"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-RATE.
           SELECT VALID-FILE ASSIGN TO "VALIDTXN"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-VALID.
           SELECT HIST-IN ASSIGN TO "HISTIN"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-HIN.
           SELECT HIST-OUT ASSIGN TO "HISTOUT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-HOUT.
           SELECT STMT-FILE ASSIGN TO "STMT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-STMT.
           SELECT REJ-FILE ASSIGN TO "REJECTS"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-REJ.
       DATA DIVISION.
       FILE SECTION.
       FD  ACCT-IN.
           COPY ACCTREC.
       FD  ACCT-OUT.
       01  ACCT-OUT-REC         PIC X(28).
       FD  RATE-FILE.
           COPY RATEREC.
       FD  VALID-FILE.
           COPY TXNREC.
       FD  HIST-IN.
           COPY HISTREC.
       FD  HIST-OUT.
       01  HIST-OUT-REC         PIC X(100).
       FD  STMT-FILE.
           COPY STMTREC.
       FD  REJ-FILE.
           COPY REJREC.
       WORKING-STORAGE SECTION.
       01  WS-FS-AIN            PIC XX.
       01  WS-FS-AOUT           PIC XX.
       01  WS-FS-RATE           PIC XX.
       01  WS-FS-VALID          PIC XX.
       01  WS-FS-HIN            PIC XX.
       01  WS-FS-HOUT           PIC XX.
       01  WS-FS-STMT           PIC XX.
       01  WS-FS-REJ            PIC XX.
       01  WS-PROCDATE-X        PIC X(8).
       01  WS-PROCDATE          PIC 9(8).
       01  WS-EOF               PIC X VALUE 'N'.
           88 END-OF-FILE       VALUE 'Y'.
       01  WS-I                 PIC 9(5).
       01  WS-POSTED-COUNT      PIC 9(7) VALUE 0.
       01  WS-REJ-COUNT         PIC 9(7) VALUE 0.
      *    ACCOUNTS, IN FILE ORDER (SORTED BY NUMBER)
       01  WS-ACCT-COUNT        PIC 9(5) VALUE 0.
       01  WS-ACCT-TABLE.
           05 WS-ACCT-ENTRY OCCURS 1 TO 5000 TIMES
                 DEPENDING ON WS-ACCT-COUNT
                 ASCENDING KEY IS WS-A-NUMBER
                 INDEXED BY AX.
              10 WS-A-NUMBER    PIC 9(10).
              10 WS-A-KIND      PIC X.
              10 WS-A-CURRENCY  PIC X(3).
              10 WS-A-BALANCE   PIC S9(11)V99 COMP-3.
              10 WS-A-OVERDRAFT PIC S9(9)V99  COMP-3.
              10 WS-A-STATUS    PIC X.
       01  WS-A-IX              PIC 9(5).
      *    RATES
       01  WS-RATE-COUNT        PIC 9(3) VALUE 0.
       01  WS-RATE-TABLE.
           05 WS-RATE-ENTRY OCCURS 100 TIMES.
              10 WS-R-FROM      PIC X(3).
              10 WS-R-TO        PIC X(3).
              10 WS-R-VALUE     PIC 9(3)V9(6).
       01  WS-RATE              PIC 9(3)V9(6).
      *    TRANSACTIONS POSTED TODAY, FOR SAME-DAY REVERSALS
       01  WS-DAY-COUNT         PIC 9(5) VALUE 0.
       01  WS-DAY-TABLE.
           05 WS-DAY-ENTRY OCCURS 20000 TIMES.
              10 WS-D-ID        PIC X(12).
              10 WS-D-ACCT      PIC 9(10).
              10 WS-D-TYPE      PIC X.
              10 WS-D-POSTED    PIC 9(10)V99.
       01  WS-ORIG-IX           PIC 9(5).
      *    AMOUNTS
       01  WS-PRODUCT           PIC 9(12)V9(8).
       01  WS-POSTED            PIC 9(10)V99.
       01  WS-NEW-BALANCE       PIC S9(11)V99.
       01  WS-FLOOR             PIC S9(11)V99.
       01  WS-WORK-HIST.
           05 WS-H-TXN          PIC X(80).
           05 WS-H-POSTED       PIC 9(10)V99.
           05 WS-H-PROC-DATE    PIC 9(8).

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT WS-PROCDATE-X FROM ENVIRONMENT "PROCDATE"
           IF WS-PROCDATE-X IS NOT NUMERIC
               DISPLAY "POSTTXN: PROCDATE NOT SET OR NOT NUMERIC"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE WS-PROCDATE-X TO WS-PROCDATE
           PERFORM LOAD-ACCOUNTS
           PERFORM LOAD-RATES
           PERFORM COPY-HISTORY
           OPEN INPUT VALID-FILE
           OPEN OUTPUT STMT-FILE
           OPEN EXTEND REJ-FILE
           IF WS-FS-VALID NOT = "00" OR WS-FS-STMT NOT = "00"
              OR WS-FS-REJ NOT = "00"
               DISPLAY "POSTTXN: CANNOT OPEN VALIDTXN/STMT/REJECTS"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ VALID-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END PERFORM POST-ONE
               END-READ
           END-PERFORM
           CLOSE VALID-FILE STMT-FILE REJ-FILE HIST-OUT
           PERFORM WRITE-ACCOUNTS
           DISPLAY "POSTTXN: POSTED " WS-POSTED-COUNT
                   " REJECTED " WS-REJ-COUNT
           IF WS-REJ-COUNT > 0
               MOVE 4 TO RETURN-CODE
           ELSE
               MOVE 0 TO RETURN-CODE
           END-IF
           STOP RUN.

       LOAD-ACCOUNTS.
           OPEN INPUT ACCT-IN
           IF WS-FS-AIN NOT = "00"
               DISPLAY "POSTTXN: CANNOT OPEN ACCOUNTS " WS-FS-AIN
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ ACCT-IN
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       ADD 1 TO WS-ACCT-COUNT
                       MOVE ACCT-NUMBER
                         TO WS-A-NUMBER (WS-ACCT-COUNT)
                       MOVE ACCT-KIND
                         TO WS-A-KIND (WS-ACCT-COUNT)
                       MOVE ACCT-CURRENCY
                         TO WS-A-CURRENCY (WS-ACCT-COUNT)
                       MOVE ACCT-BALANCE
                         TO WS-A-BALANCE (WS-ACCT-COUNT)
                       MOVE ACCT-OVERDRAFT
                         TO WS-A-OVERDRAFT (WS-ACCT-COUNT)
                       MOVE ACCT-STATUS
                         TO WS-A-STATUS (WS-ACCT-COUNT)
               END-READ
           END-PERFORM
           CLOSE ACCT-IN.

       LOAD-RATES.
           OPEN INPUT RATE-FILE
           IF WS-FS-RATE NOT = "00"
               DISPLAY "POSTTXN: CANNOT OPEN RATES " WS-FS-RATE
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ RATE-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       ADD 1 TO WS-RATE-COUNT
                       MOVE RATE-FROM  TO WS-R-FROM (WS-RATE-COUNT)
                       MOVE RATE-TO    TO WS-R-TO (WS-RATE-COUNT)
                       MOVE RATE-VALUE TO WS-R-VALUE (WS-RATE-COUNT)
               END-READ
           END-PERFORM
           CLOSE RATE-FILE.

      *    THE NEW HISTORY STARTS AS A COPY OF THE OLD ONE.
       COPY-HISTORY.
           OPEN INPUT HIST-IN
           OPEN OUTPUT HIST-OUT
           IF WS-FS-HIN NOT = "00" OR WS-FS-HOUT NOT = "00"
               DISPLAY "POSTTXN: CANNOT OPEN HISTORY FILES"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ HIST-IN
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       MOVE HIST-REC TO HIST-OUT-REC
                       WRITE HIST-OUT-REC
               END-READ
           END-PERFORM
           CLOSE HIST-IN.

       POST-ONE.
           SET AX TO 1
           SEARCH ALL WS-ACCT-ENTRY
               AT END
                   DISPLAY "POSTTXN: ACCOUNT VANISHED " TXN-ACCT
                   MOVE 8 TO RETURN-CODE
                   STOP RUN
               WHEN WS-A-NUMBER (AX) = TXN-ACCT
                   SET WS-A-IX TO AX
           END-SEARCH
           EVALUATE TRUE
               WHEN TXN-CREDIT
                   PERFORM CONVERT-AMOUNT
                   COMPUTE WS-NEW-BALANCE =
                       WS-A-BALANCE (WS-A-IX) + WS-POSTED
                   PERFORM BOOK-ONE
               WHEN TXN-DEBIT
                   PERFORM CONVERT-AMOUNT
                   COMPUTE WS-NEW-BALANCE =
                       WS-A-BALANCE (WS-A-IX) - WS-POSTED
                   COMPUTE WS-FLOOR = 0 - WS-A-OVERDRAFT (WS-A-IX)
                   IF WS-NEW-BALANCE < WS-FLOOR
                       MOVE "09" TO REJ-CODE
                       PERFORM REJECT-ONE
                   ELSE
                       PERFORM BOOK-ONE
                   END-IF
               WHEN TXN-REVERSAL
                   PERFORM FIND-ORIGINAL
                   IF WS-ORIG-IX = 0
                       MOVE "08" TO REJ-CODE
                       PERFORM REJECT-ONE
                   ELSE
                       MOVE WS-D-POSTED (WS-ORIG-IX) TO WS-POSTED
                       IF WS-D-TYPE (WS-ORIG-IX) = 'C'
                           COMPUTE WS-NEW-BALANCE =
                               WS-A-BALANCE (WS-A-IX) - WS-POSTED
                       ELSE
                           COMPUTE WS-NEW-BALANCE =
                               WS-A-BALANCE (WS-A-IX) + WS-POSTED
                       END-IF
                       PERFORM BOOK-ONE
                   END-IF
           END-EVALUATE.

      *    AMOUNT IN THE ACCOUNT CURRENCY, TRUNCATED TO 2 DECIMALS.
       CONVERT-AMOUNT.
           IF TXN-CURRENCY = WS-A-CURRENCY (WS-A-IX)
               MOVE TXN-AMOUNT TO WS-POSTED
           ELSE
               MOVE 0 TO WS-RATE
               PERFORM VARYING WS-I FROM 1 BY 1
                       UNTIL WS-I > WS-RATE-COUNT
                   IF WS-R-FROM (WS-I) = TXN-CURRENCY
                      AND WS-R-TO (WS-I) = WS-A-CURRENCY (WS-A-IX)
                       MOVE WS-R-VALUE (WS-I) TO WS-RATE
                   END-IF
               END-PERFORM
               IF WS-RATE = 0
                   DISPLAY "POSTTXN: NO RATE " TXN-CURRENCY " TO "
                           WS-A-CURRENCY (WS-A-IX)
                   MOVE 8 TO RETURN-CODE
                   STOP RUN
               END-IF
               COMPUTE WS-PRODUCT = TXN-AMOUNT * WS-RATE
               COMPUTE WS-POSTED = WS-PRODUCT
           END-IF.

      *    THE ORIGINAL MUST HAVE BEEN POSTED EARLIER TODAY.
       FIND-ORIGINAL.
           MOVE 0 TO WS-ORIG-IX
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-DAY-COUNT
               IF WS-D-ID (WS-I) = TXN-ORIG-ID
                  AND WS-D-ACCT (WS-I) = TXN-ACCT
                  AND (WS-D-TYPE (WS-I) = 'C' OR WS-D-TYPE (WS-I) = 'D')
                   MOVE WS-I TO WS-ORIG-IX
               END-IF
           END-PERFORM.

       BOOK-ONE.
           MOVE WS-NEW-BALANCE TO WS-A-BALANCE (WS-A-IX)
           ADD 1 TO WS-POSTED-COUNT
           MOVE SPACES TO STMT-REC
           MOVE TXN-ACCT               TO STMT-ACCT
           MOVE TXN-ID                 TO STMT-ID
           MOVE TXN-TYPE               TO STMT-TYPE
           MOVE WS-POSTED              TO STMT-AMOUNT
           MOVE WS-A-CURRENCY (WS-A-IX) TO STMT-CURRENCY
           MOVE WS-NEW-BALANCE         TO STMT-BALANCE
           MOVE WS-PROCDATE            TO STMT-DATE
           WRITE STMT-REC
           MOVE TXN-REC     TO WS-H-TXN
           MOVE WS-POSTED   TO WS-H-POSTED
           MOVE WS-PROCDATE TO WS-H-PROC-DATE
           MOVE WS-WORK-HIST TO HIST-OUT-REC
           WRITE HIST-OUT-REC
           ADD 1 TO WS-DAY-COUNT
           MOVE TXN-ID    TO WS-D-ID (WS-DAY-COUNT)
           MOVE TXN-ACCT  TO WS-D-ACCT (WS-DAY-COUNT)
           MOVE TXN-TYPE  TO WS-D-TYPE (WS-DAY-COUNT)
           MOVE WS-POSTED TO WS-D-POSTED (WS-DAY-COUNT).

       REJECT-ONE.
           ADD 1 TO WS-REJ-COUNT
           MOVE TXN-REC TO REJ-TXN
           WRITE REJ-REC.

       WRITE-ACCOUNTS.
           OPEN OUTPUT ACCT-OUT
           IF WS-FS-AOUT NOT = "00"
               DISPLAY "POSTTXN: CANNOT OPEN NEW ACCOUNTS " WS-FS-AOUT
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-ACCT-COUNT
               MOVE WS-A-NUMBER (WS-I)    TO ACCT-NUMBER
               MOVE WS-A-KIND (WS-I)      TO ACCT-KIND
               MOVE WS-A-CURRENCY (WS-I)  TO ACCT-CURRENCY
               MOVE WS-A-BALANCE (WS-I)   TO ACCT-BALANCE
               MOVE WS-A-OVERDRAFT (WS-I) TO ACCT-OVERDRAFT
               MOVE WS-A-STATUS (WS-I)    TO ACCT-STATUS
               MOVE ACCT-REC TO ACCT-OUT-REC
               WRITE ACCT-OUT-REC
           END-PERFORM
           CLOSE ACCT-OUT.
