      *================================================================*
      * EODCLOSE - LAST STEP OF THE DAILY BATCH.                       *
      * CONTROL TOTALS AND RECONCILIATION OF THE DAY:                  *
      *   OPENING BALANCES + CREDITS - DEBITS + REVERSALS              *
      *   MUST EQUAL THE CLOSING BALANCES.                             *
      * TODAY'S TRANSACTIONS ARE THE HISTORY RECORDS WITH TODAY'S      *
      * PROCESSING DATE. A REVERSAL TAKES BACK ITS ORIGINAL (SAME ID   *
      * AND SAME ACCOUNT, THE MOST RECENT ONE): IT ADDS IF THE         *
      * ORIGINAL WAS A DEBIT AND SUBTRACTS IF IT WAS A CREDIT.         *
      * THE TOTALS ADD AMOUNTS ACROSS CURRENCIES: THEY ARE CONTROL     *
      * TOTALS, NOT MONEY. CLOSING-IN-BRL CONVERTS THE CLOSING         *
      * BALANCES TO BRL WITH THE RATE TABLE, TRUNCATED, FOR TREASURY.  *
      * RETURN CODE: 0 RECONCILED, 8 NOT RECONCILED OR FILE ERROR.     *
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. EODCLOSE.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCT-OPEN ASSIGN TO "ACCTIN"
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-FS-OPEN.
           SELECT ACCT-CLOSE ASSIGN TO "ACCTOUT"
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-FS-CLOSE.
           SELECT RATE-FILE ASSIGN TO "RATES"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-RATE.
           SELECT HIST-FILE ASSIGN TO "HISTOUT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-HIST.
           SELECT REJ-FILE ASSIGN TO "REJECTS"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-REJ.
           SELECT RPT-FILE ASSIGN TO "REPORT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-RPT.
       DATA DIVISION.
       FILE SECTION.
       FD  ACCT-OPEN.
           COPY ACCTREC.
       FD  ACCT-CLOSE.
       01  ACCT-CLOSE-REC.
           05 AC-NUMBER         PIC 9(10).
           05 FILLER            PIC X.
           05 AC-CURRENCY       PIC X(3).
           05 AC-BALANCE        PIC S9(11)V99 COMP-3.
           05 FILLER            PIC X(7).
       FD  RATE-FILE.
       01  RATE-LINE.
           05 RL-FROM           PIC X(3).
           05 RL-TO             PIC X(3).
           05 RL-VALUE          PIC 9(3)V9(6).
       FD  HIST-FILE.
           COPY HISTREC.
       FD  REJ-FILE.
           COPY REJREC.
       FD  RPT-FILE.
       01  RPT-LINE             PIC X(46).
       WORKING-STORAGE SECTION.
       01  WS-FS-OPEN           PIC XX.
       01  WS-FS-CLOSE          PIC XX.
       01  WS-FS-HIST           PIC XX.
       01  WS-FS-RATE           PIC XX.
       01  WS-RATE-COUNT        PIC 9(3) VALUE 0.
       01  WS-RATE-TABLE.
           05 WS-RATE-ENTRY OCCURS 100 TIMES.
              10 WR-FROM        PIC X(3).
              10 WR-TO          PIC X(3).
              10 WR-VALUE       PIC 9(3)V9(6).
       01  WS-BRL-SUM           PIC S9(13)V99 VALUE 0.
       01  WS-BRL-ONE           PIC S9(11)V99.
       01  WS-BRL-PROD          PIC S9(14)V9(8).
       01  WS-BRL-RATE          PIC 9(3)V9(6).
       01  WS-R                 PIC 9(3).
       01  WS-FS-REJ            PIC XX.
       01  WS-FS-RPT            PIC XX.
       01  WS-PROCDATE-X        PIC X(8).
       01  WS-PROCDATE          PIC 9(8).
       01  WS-EOF               PIC X VALUE 'N'.
           88 END-OF-FILE       VALUE 'Y'.
       01  WS-I                 PIC 9(6).
       01  WS-J                 PIC 9(6).
           COPY TXNREC.
      *    CREDITS AND DEBITS IN THE WHOLE HISTORY: ID, ACCOUNT, TYPE
       01  WS-CD-COUNT          PIC 9(6) VALUE 0.
       01  WS-CD-TABLE.
           05 WS-CD-ENTRY OCCURS 100000 TIMES.
              10 WS-CD-ID       PIC X(12).
              10 WS-CD-ACCT     PIC 9(10).
              10 WS-CD-TYPE     PIC X.
      *    TODAY'S REVERSALS: ORIGINAL ID, ACCOUNT AND AMOUNT
       01  WS-RV-COUNT          PIC 9(6) VALUE 0.
       01  WS-RV-TABLE.
           05 WS-RV-ENTRY OCCURS 20000 TIMES.
              10 WS-RV-ORIG     PIC X(12).
              10 WS-RV-ACCT     PIC 9(10).
              10 WS-RV-POSTED   PIC 9(10)V99.
       01  WS-K                 PIC 9(6).
      *    TOTALS
       01  WS-OPEN-COUNT        PIC 9(9) VALUE 0.
       01  WS-OPEN-SUM          PIC S9(13)V99 VALUE 0.
       01  WS-CLOSE-COUNT       PIC 9(9) VALUE 0.
       01  WS-CLOSE-SUM         PIC S9(13)V99 VALUE 0.
       01  WS-HASH-SUM          PIC S9(13)V99 VALUE 0.
       01  WS-CR-COUNT          PIC 9(9) VALUE 0.
       01  WS-CR-SUM            PIC S9(13)V99 VALUE 0.
       01  WS-DB-COUNT          PIC 9(9) VALUE 0.
       01  WS-DB-SUM            PIC S9(13)V99 VALUE 0.
       01  WS-RV-NET            PIC S9(13)V99 VALUE 0.
       01  WS-REJ-COUNT         PIC 9(9) VALUE 0.
       01  WS-EXPECTED          PIC S9(13)V99.
       01  WS-RECONCILED        PIC X VALUE 'N'.
           COPY RPTREC.
       01  WS-FLAG-LINE.
           05 WS-FL-LABEL       PIC X(20) VALUE "RECONCILED".
           05 WS-FL-COUNT       PIC 9(9)  VALUE 0.
           05 WS-FL-FLAG        PIC X.
           05 FILLER            PIC X(16) VALUE SPACES.

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT WS-PROCDATE-X FROM ENVIRONMENT "PROCDATE"
           IF WS-PROCDATE-X IS NOT NUMERIC
               DISPLAY "EODCLOSE: PROCDATE NOT SET OR NOT NUMERIC"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE WS-PROCDATE-X TO WS-PROCDATE
           PERFORM LOAD-RATES
           PERFORM SUM-OPENING
           PERFORM SUM-CLOSING
           PERFORM READ-HISTORY
           PERFORM NET-REVERSALS
           PERFORM COUNT-REJECTS
           MOVE WS-OPEN-SUM TO WS-EXPECTED
           ADD WS-CR-SUM TO WS-EXPECTED
           SUBTRACT WS-DB-SUM FROM WS-EXPECTED
           ADD WS-RV-NET TO WS-EXPECTED
           IF WS-EXPECTED = WS-CLOSE-SUM
              AND WS-OPEN-COUNT = WS-CLOSE-COUNT
               MOVE 'Y' TO WS-RECONCILED
           END-IF
           PERFORM WRITE-REPORT
           IF WS-RECONCILED = 'Y'
               DISPLAY "EODCLOSE: RECONCILED"
               MOVE 0 TO RETURN-CODE
           ELSE
               DISPLAY "EODCLOSE: NOT RECONCILED, EXPECTED "
                       WS-EXPECTED " GOT " WS-CLOSE-SUM
               MOVE 8 TO RETURN-CODE
           END-IF
           STOP RUN.

       SUM-OPENING.
           OPEN INPUT ACCT-OPEN
           IF WS-FS-OPEN NOT = "00"
               DISPLAY "EODCLOSE: CANNOT OPEN OPENING ACCOUNTS"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ ACCT-OPEN
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       ADD 1 TO WS-OPEN-COUNT
                       ADD ACCT-BALANCE TO WS-OPEN-SUM
               END-READ
           END-PERFORM
           CLOSE ACCT-OPEN.

       SUM-CLOSING.
           OPEN INPUT ACCT-CLOSE
           IF WS-FS-CLOSE NOT = "00"
               DISPLAY "EODCLOSE: CANNOT OPEN CLOSING ACCOUNTS"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ ACCT-CLOSE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       ADD 1 TO WS-CLOSE-COUNT
                       ADD AC-BALANCE TO WS-CLOSE-SUM
                       ADD AC-NUMBER TO WS-HASH-SUM
                       PERFORM ADD-IN-BRL
               END-READ
           END-PERFORM
           CLOSE ACCT-CLOSE.

       LOAD-RATES.
           OPEN INPUT RATE-FILE
           IF WS-FS-RATE NOT = "00"
               DISPLAY "EODCLOSE: CANNOT OPEN RATES"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ RATE-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       ADD 1 TO WS-RATE-COUNT
                       MOVE RL-FROM  TO WR-FROM (WS-RATE-COUNT)
                       MOVE RL-TO    TO WR-TO (WS-RATE-COUNT)
                       MOVE RL-VALUE TO WR-VALUE (WS-RATE-COUNT)
               END-READ
           END-PERFORM
           CLOSE RATE-FILE.

      *    CLOSING BALANCE IN BRL, TRUNCATED TO 2 DECIMALS.
       ADD-IN-BRL.
           IF AC-CURRENCY = 'BRL'
               ADD AC-BALANCE TO WS-BRL-SUM
           ELSE
               MOVE 0 TO WS-BRL-RATE
               PERFORM VARYING WS-R FROM 1 BY 1
                       UNTIL WS-R > WS-RATE-COUNT
                   IF WR-FROM (WS-R) = AC-CURRENCY
                      AND WR-TO (WS-R) = 'BRL'
                       MOVE WR-VALUE (WS-R) TO WS-BRL-RATE
                   END-IF
               END-PERFORM
               COMPUTE WS-BRL-PROD = AC-BALANCE * WS-BRL-RATE
               COMPUTE WS-BRL-ONE = WS-BRL-PROD
               ADD WS-BRL-ONE TO WS-BRL-SUM
           END-IF.

       READ-HISTORY.
           OPEN INPUT HIST-FILE
           IF WS-FS-HIST NOT = "00"
               DISPLAY "EODCLOSE: CANNOT OPEN HISTORY"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ HIST-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END PERFORM TAKE-HISTORY
               END-READ
           END-PERFORM
           CLOSE HIST-FILE.

       TAKE-HISTORY.
           MOVE HIST-TXN TO TXN-REC
           IF TXN-CREDIT OR TXN-DEBIT
               ADD 1 TO WS-CD-COUNT
               MOVE TXN-ID   TO WS-CD-ID (WS-CD-COUNT)
               MOVE TXN-ACCT TO WS-CD-ACCT (WS-CD-COUNT)
               MOVE TXN-TYPE TO WS-CD-TYPE (WS-CD-COUNT)
           END-IF
           IF HIST-PROC-DATE = WS-PROCDATE
               EVALUATE TRUE
                   WHEN TXN-CREDIT
                       ADD 1 TO WS-CR-COUNT
                       ADD HIST-POSTED TO WS-CR-SUM
                   WHEN TXN-DEBIT
                       ADD 1 TO WS-DB-COUNT
                       ADD HIST-POSTED TO WS-DB-SUM
                   WHEN TXN-REVERSAL
                       ADD 1 TO WS-RV-COUNT
                       MOVE TXN-ORIG-ID TO WS-RV-ORIG (WS-RV-COUNT)
                       MOVE TXN-ACCT    TO WS-RV-ACCT (WS-RV-COUNT)
                       MOVE HIST-POSTED TO WS-RV-POSTED (WS-RV-COUNT)
               END-EVALUATE
           END-IF.

       NET-REVERSALS.
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-RV-COUNT
               MOVE 0 TO WS-K
               PERFORM VARYING WS-J FROM 1 BY 1 UNTIL WS-J > WS-CD-COUNT
                   IF WS-CD-ID (WS-J) = WS-RV-ORIG (WS-I)
                      AND WS-CD-ACCT (WS-J) = WS-RV-ACCT (WS-I)
                       MOVE WS-J TO WS-K
                   END-IF
               END-PERFORM
               IF WS-K > 0
                   IF WS-CD-TYPE (WS-K) = 'C'
                       SUBTRACT WS-RV-POSTED (WS-I) FROM WS-RV-NET
                   ELSE
                       ADD WS-RV-POSTED (WS-I) TO WS-RV-NET
                   END-IF
               END-IF
           END-PERFORM.

       COUNT-REJECTS.
           OPEN INPUT REJ-FILE
           IF WS-FS-REJ NOT = "00"
               DISPLAY "EODCLOSE: CANNOT OPEN REJECTS"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL END-OF-FILE
               READ REJ-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END ADD 1 TO WS-REJ-COUNT
               END-READ
           END-PERFORM
           CLOSE REJ-FILE.

       WRITE-REPORT.
           OPEN OUTPUT RPT-FILE
           MOVE "OPENING-BALANCE" TO RPT-LABEL
           MOVE WS-OPEN-COUNT     TO RPT-COUNT
           MOVE WS-OPEN-SUM       TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "CREDITS"         TO RPT-LABEL
           MOVE WS-CR-COUNT       TO RPT-COUNT
           MOVE WS-CR-SUM         TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "DEBITS"          TO RPT-LABEL
           MOVE WS-DB-COUNT       TO RPT-COUNT
           MOVE WS-DB-SUM         TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "REVERSALS"       TO RPT-LABEL
           MOVE WS-RV-COUNT       TO RPT-COUNT
           MOVE WS-RV-NET         TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "REJECTED"        TO RPT-LABEL
           MOVE WS-REJ-COUNT      TO RPT-COUNT
           MOVE 0                 TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "CLOSING-BALANCE" TO RPT-LABEL
           MOVE WS-CLOSE-COUNT    TO RPT-COUNT
           MOVE WS-CLOSE-SUM      TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "CLOSING-IN-BRL"  TO RPT-LABEL
           MOVE WS-CLOSE-COUNT    TO RPT-COUNT
           MOVE WS-BRL-SUM        TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE "HASH-ACCOUNTS"   TO RPT-LABEL
           MOVE WS-CLOSE-COUNT    TO RPT-COUNT
           MOVE WS-HASH-SUM       TO RPT-VALUE
           PERFORM PUT-LINE
           MOVE WS-RECONCILED     TO WS-FL-FLAG
           MOVE WS-FLAG-LINE      TO RPT-LINE
           WRITE RPT-LINE
           CLOSE RPT-FILE.

       PUT-LINE.
           MOVE RPT-REC TO RPT-LINE
           WRITE RPT-LINE.
