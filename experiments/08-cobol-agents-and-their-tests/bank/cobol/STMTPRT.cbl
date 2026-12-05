      *================================================================*
      * STMTPRT - PRINTS THE CUSTOMER STATEMENT FROM THE STMT FILE.    *
      * ONE HEADER LINE PER ACCOUNT, THEN ONE LINE PER TRANSACTION.    *
      * PRINT LINE, 80 COLUMNS:                                        *
      *   HEADER  STATEMENT ACCOUNT <NUMBER>  CURRENCY <CCY>  DATE     *
      *           <DD/MM/YYYY>                                         *
      *   DETAIL  COL 3-14 ID, 17-24 DESCRIPTION, 27-42 AMOUNT,        *
      *           45-61 BALANCE, 62 BLANK.                             *
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. STMTPRT.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "STMT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-IN.
           SELECT PRT-FILE ASSIGN TO "PRINTOUT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS-PRT.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-LINE.
           05 IN-ACCT           PIC 9(10).
           05 IN-ID             PIC X(12).
           05 IN-TYPE           PIC X.
           05 IN-AMT            PIC 9(10)V99.
           05 IN-CUR            PIC X(3).
           05 IN-BAL            PIC 9(11)V99.
           05 IN-DATE.
              10 IN-YYYY        PIC 9(4).
              10 IN-MM          PIC 9(2).
              10 IN-DD          PIC 9(2).
           05 FILLER            PIC X(11).
       FD  PRT-FILE.
       01  PRT-LINE             PIC X(80).
       WORKING-STORAGE SECTION.
       01  WS-FS-IN             PIC XX.
       01  WS-FS-PRT            PIC XX.
       01  WS-EOF               PIC X VALUE 'N'.
           88 END-OF-FILE       VALUE 'Y'.
       01  WS-LAST-ACCT         PIC 9(10) VALUE 0.
       01  WS-HEAD.
           05 FILLER            PIC X(10) VALUE 'STATEMENT '.
           05 FILLER            PIC X(8)  VALUE 'ACCOUNT '.
           05 WH-ACCT           PIC 9(10).
           05 FILLER            PIC X(2)  VALUE SPACES.
           05 FILLER            PIC X(9)  VALUE 'CURRENCY '.
           05 WH-CUR            PIC X(3).
           05 FILLER            PIC X(2)  VALUE SPACES.
           05 FILLER            PIC X(5)  VALUE 'DATE '.
           05 WH-DD             PIC 9(2).
           05 FILLER            PIC X     VALUE '/'.
           05 WH-MM             PIC 9(2).
           05 FILLER            PIC X     VALUE '/'.
           05 WH-YYYY           PIC 9(4).
           05 FILLER            PIC X(21) VALUE SPACES.
       01  WS-DET.
           05 FILLER            PIC X(2)  VALUE SPACES.
           05 WD-ID             PIC X(12).
           05 FILLER            PIC X(2)  VALUE SPACES.
           05 WD-DESC           PIC X(8).
           05 FILLER            PIC X(2)  VALUE SPACES.
           05 WD-AMT            PIC Z,ZZZ,ZZZ,ZZ9.99.
           05 FILLER            PIC X(2)  VALUE SPACES.
           05 WD-BAL            PIC ZZ,ZZZ,ZZZ,ZZ9.99.
           05 FILLER            PIC X(19) VALUE SPACES.

       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT IN-FILE
           OPEN OUTPUT PRT-FILE
           IF WS-FS-IN NOT = "00" OR WS-FS-PRT NOT = "00"
               DISPLAY "STMTPRT: CANNOT OPEN STMT/PRINTOUT"
               MOVE 8 TO RETURN-CODE
               STOP RUN
           END-IF
           PERFORM UNTIL END-OF-FILE
               READ IN-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END PERFORM PRINT-ONE
               END-READ
           END-PERFORM
           CLOSE IN-FILE PRT-FILE
           MOVE 0 TO RETURN-CODE
           STOP RUN.

       PRINT-ONE.
           IF IN-ACCT NOT = WS-LAST-ACCT
               MOVE IN-ACCT TO WH-ACCT WS-LAST-ACCT
               MOVE IN-CUR  TO WH-CUR
               MOVE IN-DD   TO WH-DD
               MOVE IN-MM   TO WH-MM
               MOVE IN-YYYY TO WH-YYYY
               MOVE WS-HEAD TO PRT-LINE
               WRITE PRT-LINE
           END-IF
           MOVE IN-ID TO WD-ID
           EVALUATE IN-TYPE
               WHEN 'C' MOVE 'CREDIT'   TO WD-DESC
               WHEN 'D' MOVE 'DEBIT'    TO WD-DESC
               WHEN 'R' MOVE 'REVERSAL' TO WD-DESC
               WHEN OTHER MOVE '?'      TO WD-DESC
           END-EVALUATE
           MOVE IN-AMT TO WD-AMT
           MOVE IN-BAL TO WD-BAL
           MOVE WS-DET TO PRT-LINE
           WRITE PRT-LINE.
