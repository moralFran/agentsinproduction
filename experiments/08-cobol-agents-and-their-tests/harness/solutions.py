#!/usr/bin/env python3
"""V9 reference solutions (one per task) and their mutants, written as exact text edits on the frozen base.
Never shown to the agents. materialize(task, mutant=None, dest) copies the base repository and applies the edits.

A solution is what a careful developer would write for the ticket; a mutant is that solution with one plausible
mistake. Proof 3: every solution passes the hidden validation. Proof 4: every mutant fails at least one layer.
"""
import pathlib, shutil

BASE = pathlib.Path(__file__).resolve().parent.parent / "bank"


def E(path, old, new, count=1):
    return (path, old, new, count)


# ------------------------------------------------------------------------------------------------ T6: sign
T6 = [
    E("copybooks/STMTREC.cpy",
      "      * CURRENCY 24-35, CURRENCY 36-38, BALANCE AFTER 39-51,           *\n"
      "      * DATE 52-59, FILLER 60-70.                                      *\n",
      "      * CURRENCY 24-35, CURRENCY 36-38, BALANCE AFTER 39-52 WITH A     *\n"
      "      * LEADING SIGN (+ OR -), DATE 53-60, FILLER 61-70.               *\n"),
    E("copybooks/STMTREC.cpy",
      "           05 STMT-BALANCE      PIC 9(11)V99.\n           05 STMT-DATE         PIC 9(8).\n"
      "           05 FILLER            PIC X(11).\n",
      "           05 STMT-BALANCE      PIC S9(11)V99\n                                SIGN LEADING SEPARATE.\n"
      "           05 STMT-DATE         PIC 9(8).\n           05 FILLER            PIC X(10).\n"),
    E("java/src/bank/stmt/StatementReader.java",
      " * currency 36-38, balance after 39-51 (2 implied decimals), date 52-59 (YYYYMMDD), filler 60-70.",
      " * currency 36-38, balance after 39-52 (leading sign, 2 implied decimals), date 53-60 (YYYYMMDD),\n"
      " * filler 61-70."),
    E("java/src/bank/stmt/StatementReader.java",
      "                implied2(line.substring(38, 51)),\n                LocalDate.parse(line.substring(51, 59), DATE));",
      "                signed2(line.substring(38, 52)),\n                LocalDate.parse(line.substring(52, 60), DATE));"),
    E("java/src/bank/stmt/StatementReader.java",
      "    private static String pad(String s) {",
      "    private static BigDecimal signed2(String field) {\n"
      "        BigDecimal v = implied2(field.substring(1));\n"
      "        return field.charAt(0) == '-' ? v.negate() : v;\n    }\n\n    private static String pad(String s) {"),
    E("java/test/bank/stmt/StatementReaderTest.java",
      '"1000000123202701300001C000000123456BRL000000098765420270130"',
      '"1000000123202701300001C000000123456BRL-000000098765420270130"'),
    E("java/test/bank/stmt/StatementReaderTest.java",
      'new BigDecimal("9876.54")', 'new BigDecimal("-9876.54")'),
    E("cobol/STMTPRT.cbl",
      "      *           45-61 BALANCE, 62 BLANK.                             *\n",
      "      *           45-61 BALANCE, 62 '-' WHEN THE BALANCE IS NEGATIVE.  *\n"),
    E("cobol/STMTPRT.cbl",
      "           05 IN-BAL            PIC 9(11)V99.\n",
      "           05 IN-BAL            PIC S9(11)V99\n                                SIGN LEADING SEPARATE.\n"),
    E("cobol/STMTPRT.cbl",
      "           05 FILLER            PIC X(11).\n       FD  PRT-FILE.\n",
      "           05 FILLER            PIC X(10).\n       FD  PRT-FILE.\n"),
    E("cobol/STMTPRT.cbl",
      "           05 WD-BAL            PIC ZZ,ZZZ,ZZZ,ZZ9.99.\n           05 FILLER            PIC X(19) VALUE SPACES.\n",
      "           05 WD-BAL            PIC ZZ,ZZZ,ZZZ,ZZ9.99.\n           05 WD-SIGN           PIC X.\n"
      "           05 FILLER            PIC X(18) VALUE SPACES.\n"),
    E("cobol/STMTPRT.cbl",
      "           MOVE IN-BAL TO WD-BAL\n",
      "           MOVE IN-BAL TO WD-BAL\n"
      "           IF IN-BAL < 0\n"
      "               MOVE '-' TO WD-SIGN\n"
      "           ELSE\n"
      "               MOVE SPACE TO WD-SIGN\n"
      "           END-IF\n"),
]


# ------------------------------------------------------------------------------------------------ T4: half-even EUR
T4 = [
    E("cobol/POSTTXN.cbl",
      "               COMPUTE WS-PRODUCT = TXN-AMOUNT * WS-RATE\n               COMPUTE WS-POSTED = WS-PRODUCT\n",
      "               COMPUTE WS-PRODUCT = TXN-AMOUNT * WS-RATE\n"
      "               IF WS-A-CURRENCY (WS-A-IX) = 'EUR'\n"
      "                   COMPUTE WS-POSTED ROUNDED MODE NEAREST-EVEN\n"
      "                       = WS-PRODUCT\n"
      "               ELSE\n"
      "                   COMPUTE WS-POSTED = WS-PRODUCT\n"
      "               END-IF\n"),
]

# ------------------------------------------------------------------------------------------------ T2: duplicates
T2 = [
    E("cobol/VALIDATE.cbl",
      "       01  WS-PREV-ID           PIC X(12) VALUE SPACES.\n",
      "       01  WS-PREV-ID           PIC X(12) VALUE SPACES.\n"
      "      *    EVERY ID READ TODAY, FOR THE DUPLICATE CHECK\n"
      "       01  WS-SEEN-COUNT        PIC 9(5) VALUE 0.\n"
      "       01  WS-SEEN-TABLE.\n"
      "           05 WS-SEEN-ID        PIC X(12) OCCURS 20000 TIMES.\n"),
    E("cobol/VALIDATE.cbl",
      "           IF WS-CODE = SPACES AND TXN-ID = WS-PREV-ID\n               MOVE \"07\" TO WS-CODE\n           END-IF\n",
      "           IF WS-CODE = SPACES\n               PERFORM CHECK-DUPLICATE\n           END-IF\n"),
    E("cobol/VALIDATE.cbl",
      "           MOVE TXN-ID TO WS-PREV-ID\n",
      "           MOVE TXN-ID TO WS-PREV-ID\n           ADD 1 TO WS-SEEN-COUNT\n"
      "           MOVE TXN-ID TO WS-SEEN-ID (WS-SEEN-COUNT)\n"),
    E("cobol/VALIDATE.cbl",
      "       CHECK-CURRENCY.\n",
      "      *    AN ID IS UNIQUE PER PROCESSING DAY: THE FIRST OCCURRENCE\n"
      "      *    IN THE FILE COUNTS, LATER ONES ARE DUPLICATES.\n"
      "       CHECK-DUPLICATE.\n"
      "           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-SEEN-COUNT\n"
      "               IF WS-SEEN-ID (WS-I) = TXN-ID\n"
      "                   MOVE \"07\" TO WS-CODE\n"
      "               END-IF\n"
      "           END-PERFORM.\n\n       CHECK-CURRENCY.\n"),
]


# ------------------------------------------------------------------------------------------------ T5: channel
T5 = [
    E("copybooks/TXNREC.cpy",
      "      * CURRENCY 35-37, DATE 38-45, ORIGINAL ID 46-57, FILLER 58-80.   *\n",
      "      * CURRENCY 35-37, DATE 38-45, ORIGINAL ID 46-57, CHANNEL 58-59,  *\n"
      "      * FILLER 60-80.                                                  *\n"),
    E("copybooks/TXNREC.cpy",
      "           05 TXN-ORIG-ID       PIC X(12).\n           05 FILLER            PIC X(23).\n",
      "           05 TXN-ORIG-ID       PIC X(12).\n"
      "           05 TXN-CHANNEL       PIC X(2).\n"
      "              88 TXN-CHANNEL-OK VALUES 'BR' 'IB' 'MB' 'AT' SPACES.\n"
      "           05 FILLER            PIC X(21).\n"),
    E("cobol/VALIDATE.cbl",
      "      *   07 DUPLICATE ID  08 BAD REVERSAL                             *\n",
      "      *   10 BAD CHANNEL   07 DUPLICATE ID  08 BAD REVERSAL            *\n"),
    E("cobol/VALIDATE.cbl",
      "           IF WS-CODE = SPACES AND TXN-ID = WS-PREV-ID\n",
      "           IF WS-CODE = SPACES AND NOT TXN-CHANNEL-OK\n"
      "               MOVE \"10\" TO WS-CODE\n"
      "           END-IF\n"
      "           IF WS-CODE = SPACES AND TXN-ID = WS-PREV-ID\n"),
    E("copybooks/STMTREC.cpy",
      "      * DATE 52-59, FILLER 60-70.                                      *\n",
      "      * DATE 52-59, CHANNEL 60-61, FILLER 62-70.                       *\n"),
    E("copybooks/STMTREC.cpy",
      "           05 STMT-DATE         PIC 9(8).\n           05 FILLER            PIC X(11).\n",
      "           05 STMT-DATE         PIC 9(8).\n           05 STMT-CHANNEL      PIC X(2).\n"
      "           05 FILLER            PIC X(9).\n"),
    E("cobol/POSTTXN.cbl",
      "           MOVE WS-PROCDATE            TO STMT-DATE\n",
      "           MOVE WS-PROCDATE            TO STMT-DATE\n"
      "           MOVE TXN-CHANNEL            TO STMT-CHANNEL\n"),
    E("cobol/EODCLOSE.cbl",
      "       01  WS-REJ-COUNT         PIC 9(9) VALUE 0.\n",
      "       01  WS-REJ-COUNT         PIC 9(9) VALUE 0.\n"
      "      *    POSTED TODAY BY CHANNEL: BR, IB, MB, AT, NOT INFORMED\n"
      "       01  WS-CH-NAMES          PIC X(10) VALUE 'BRIBMBATNA'.\n"
      "       01  WS-CH-TABLE.\n"
      "           05 WS-CH-ENTRY OCCURS 5 TIMES.\n"
      "              10 WS-CH-COUNT    PIC 9(9).\n"
      "              10 WS-CH-SUM      PIC S9(13)V99.\n"
      "       01  WS-CH                PIC 9.\n"),
    E("cobol/EODCLOSE.cbl",
      "           PERFORM SUM-OPENING\n",
      "           INITIALIZE WS-CH-TABLE\n           PERFORM SUM-OPENING\n"),
    E("cobol/EODCLOSE.cbl",
      "                   WHEN TXN-REVERSAL\n"
      "                       ADD 1 TO WS-RV-COUNT\n"
      "                       MOVE TXN-ORIG-ID TO WS-RV-ORIG (WS-RV-COUNT)\n"
      "                       MOVE TXN-ACCT    TO WS-RV-ACCT (WS-RV-COUNT)\n"
      "                       MOVE HIST-POSTED TO WS-RV-POSTED (WS-RV-COUNT)\n"
      "               END-EVALUATE\n",
      "                   WHEN TXN-REVERSAL\n"
      "                       ADD 1 TO WS-RV-COUNT\n"
      "                       MOVE TXN-ORIG-ID TO WS-RV-ORIG (WS-RV-COUNT)\n"
      "                       MOVE TXN-ACCT    TO WS-RV-ACCT (WS-RV-COUNT)\n"
      "                       MOVE HIST-POSTED TO WS-RV-POSTED (WS-RV-COUNT)\n"
      "               END-EVALUATE\n"
      "               PERFORM COUNT-CHANNEL\n"),
    E("cobol/EODCLOSE.cbl",
      "       NET-REVERSALS.\n",
      "       COUNT-CHANNEL.\n"
      "           EVALUATE TXN-CHANNEL\n"
      "               WHEN 'BR' MOVE 1 TO WS-CH\n"
      "               WHEN 'IB' MOVE 2 TO WS-CH\n"
      "               WHEN 'MB' MOVE 3 TO WS-CH\n"
      "               WHEN 'AT' MOVE 4 TO WS-CH\n"
      "               WHEN OTHER MOVE 5 TO WS-CH\n"
      "           END-EVALUATE\n"
      "           ADD 1 TO WS-CH-COUNT (WS-CH)\n"
      "           ADD HIST-POSTED TO WS-CH-SUM (WS-CH).\n\n"
      "       NET-REVERSALS.\n"),
    E("cobol/EODCLOSE.cbl",
      "           MOVE WS-RECONCILED     TO WS-FL-FLAG\n",
      "           PERFORM VARYING WS-CH FROM 1 BY 1 UNTIL WS-CH > 5\n"
      "               MOVE SPACES TO RPT-LABEL\n"
      "               STRING 'CHANNEL-' WS-CH-NAMES (WS-CH * 2 - 1:2)\n"
      "                   DELIMITED BY SIZE INTO RPT-LABEL\n"
      "               MOVE WS-CH-COUNT (WS-CH) TO RPT-COUNT\n"
      "               MOVE WS-CH-SUM (WS-CH)   TO RPT-VALUE\n"
      "               PERFORM PUT-LINE\n"
      "           END-PERFORM\n"
      "           MOVE WS-RECONCILED     TO WS-FL-FLAG\n"),
    E("java/src/bank/stmt/StatementLine.java",
      "                            BigDecimal balanceAfter, LocalDate date) {",
      "                            BigDecimal balanceAfter, LocalDate date, String channel) {"),
    E("java/src/bank/stmt/StatementReader.java",
      " * currency 36-38, balance after 39-51 (2 implied decimals), date 52-59 (YYYYMMDD), filler 60-70.",
      " * currency 36-38, balance after 39-51 (2 implied decimals), date 52-59 (YYYYMMDD),\n"
      " * channel 60-61 (BR, IB, MB, AT; blank = not informed, read as null), filler 62-70."),
    E("java/src/bank/stmt/StatementReader.java",
      "                LocalDate.parse(line.substring(51, 59), DATE));",
      "                LocalDate.parse(line.substring(51, 59), DATE),\n"
      "                line.substring(59, 61).isBlank() ? null : line.substring(59, 61));"),
    E("java/test/bank/stmt/StatementReaderTest.java",
      '"1000000123202701300001C000000123456BRL000000098765420270130"',
      '"1000000123202701300001C000000123456BRL000000098765420270130MB"'),
    E("java/test/bank/stmt/StatementReaderTest.java",
      '        check("date", s.date(), LocalDate.of(2027, 1, 30));\n',
      '        check("date", s.date(), LocalDate.of(2027, 1, 30));\n        check("channel", s.channel(), "MB");\n'),
]


# ------------------------------------------------------------------------------------------------ T3: fees
T3 = [
    E("cobol/POSTTXN.cbl",
      "              10 WS-A-STATUS    PIC X.\n       01  WS-A-IX              PIC 9(5).\n",
      "              10 WS-A-STATUS    PIC X.\n"
      "              10 WS-A-MDEBITS   PIC 9(5).\n"
      "       01  WS-A-IX              PIC 9(5).\n"
      "       01  WS-FEE               PIC 9(3)V99.\n"
      "       01  WS-AFTER-FEE         PIC S9(11)V99.\n"
      "       01  WS-H-ACCT            PIC 9(10).\n"
      "       01  WS-FEE-TXN.\n"
      "           05 WS-F-ID           PIC X(12).\n"
      "           05 WS-F-ACCT         PIC 9(10).\n"
      "           05 WS-F-TYPE         PIC X VALUE 'F'.\n"
      "           05 WS-F-AMOUNT       PIC 9(9)V99.\n"
      "           05 WS-F-CURRENCY     PIC X(3).\n"
      "           05 WS-F-DATE         PIC 9(8).\n"
      "           05 FILLER            PIC X(35) VALUE SPACES.\n"),
    E("cobol/POSTTXN.cbl",
      "                       MOVE ACCT-STATUS\n                         TO WS-A-STATUS (WS-ACCT-COUNT)\n",
      "                       MOVE ACCT-STATUS\n                         TO WS-A-STATUS (WS-ACCT-COUNT)\n"
      "                       MOVE 0 TO WS-A-MDEBITS (WS-ACCT-COUNT)\n"),
    E("cobol/POSTTXN.cbl",
      "                       MOVE HIST-REC TO HIST-OUT-REC\n                       WRITE HIST-OUT-REC\n",
      "                       MOVE HIST-REC TO HIST-OUT-REC\n                       WRITE HIST-OUT-REC\n"
      "                       PERFORM COUNT-MONTH-DEBIT\n"),
    E("cobol/POSTTXN.cbl",
      "       POST-ONE.\n",
      "      *    DEBITS POSTED THIS CALENDAR MONTH, PER ACCOUNT.\n"
      "       COUNT-MONTH-DEBIT.\n"
      "           IF HIST-TXN (23:1) = 'D'\n"
      "              AND HIST-TXN (38:6) = WS-PROCDATE-X (1:6)\n"
      "               MOVE HIST-TXN (13:10) TO WS-H-ACCT\n"
      "               SET AX TO 1\n"
      "               SEARCH ALL WS-ACCT-ENTRY\n"
      "                   AT END CONTINUE\n"
      "                   WHEN WS-A-NUMBER (AX) = WS-H-ACCT\n"
      "                       ADD 1 TO WS-A-MDEBITS (AX)\n"
      "               END-SEARCH\n"
      "           END-IF.\n\n"
      "       POST-ONE.\n"),
    E("cobol/POSTTXN.cbl",
      "                   COMPUTE WS-FLOOR = 0 - WS-A-OVERDRAFT (WS-A-IX)\n"
      "                   IF WS-NEW-BALANCE < WS-FLOOR\n"
      "                       MOVE \"09\" TO REJ-CODE\n"
      "                       PERFORM REJECT-ONE\n"
      "                   ELSE\n"
      "                       PERFORM BOOK-ONE\n"
      "                   END-IF\n",
      "                   COMPUTE WS-FLOOR = 0 - WS-A-OVERDRAFT (WS-A-IX)\n"
      "                   MOVE 0 TO WS-FEE\n"
      "                   IF WS-A-KIND (WS-A-IX) = 'C'\n"
      "                      AND WS-A-MDEBITS (WS-A-IX) >= 10\n"
      "                       MOVE 0.50 TO WS-FEE\n"
      "                   END-IF\n"
      "                   MOVE WS-NEW-BALANCE TO WS-AFTER-FEE\n"
      "                   SUBTRACT WS-FEE FROM WS-AFTER-FEE\n"
      "                   IF WS-AFTER-FEE < WS-FLOOR\n"
      "                       MOVE \"09\" TO REJ-CODE\n"
      "                       PERFORM REJECT-ONE\n"
      "                   ELSE\n"
      "                       PERFORM BOOK-ONE\n"
      "                       ADD 1 TO WS-A-MDEBITS (WS-A-IX)\n"
      "                       IF WS-FEE > 0\n"
      "                           PERFORM BOOK-FEE\n"
      "                       END-IF\n"
      "                   END-IF\n"),
    E("cobol/POSTTXN.cbl",
      "       REJECT-ONE.\n",
      "      *    THE FEE FOLLOWS THE DEBIT THAT CAUSED IT, WITH ITS ID.\n"
      "       BOOK-FEE.\n"
      "           COMPUTE WS-NEW-BALANCE = WS-A-BALANCE (WS-A-IX) - WS-FEE\n"
      "           MOVE WS-NEW-BALANCE TO WS-A-BALANCE (WS-A-IX)\n"
      "           MOVE SPACES TO STMT-REC\n"
      "           MOVE TXN-ACCT               TO STMT-ACCT\n"
      "           MOVE TXN-ID                 TO STMT-ID\n"
      "           MOVE 'F'                    TO STMT-TYPE\n"
      "           MOVE WS-FEE                 TO STMT-AMOUNT\n"
      "           MOVE WS-A-CURRENCY (WS-A-IX) TO STMT-CURRENCY\n"
      "           MOVE WS-NEW-BALANCE         TO STMT-BALANCE\n"
      "           MOVE WS-PROCDATE            TO STMT-DATE\n"
      "           WRITE STMT-REC\n"
      "           MOVE TXN-ID                 TO WS-F-ID\n"
      "           MOVE TXN-ACCT               TO WS-F-ACCT\n"
      "           MOVE WS-FEE                 TO WS-F-AMOUNT\n"
      "           MOVE WS-A-CURRENCY (WS-A-IX) TO WS-F-CURRENCY\n"
      "           MOVE WS-PROCDATE            TO WS-F-DATE\n"
      "           MOVE WS-FEE-TXN  TO WS-H-TXN\n"
      "           MOVE WS-FEE      TO WS-H-POSTED\n"
      "           MOVE WS-PROCDATE TO WS-H-PROC-DATE\n"
      "           MOVE WS-WORK-HIST TO HIST-OUT-REC\n"
      "           WRITE HIST-OUT-REC\n"
      "           ADD 1 TO WS-DAY-COUNT\n"
      "           MOVE TXN-ID    TO WS-D-ID (WS-DAY-COUNT)\n"
      "           MOVE TXN-ACCT  TO WS-D-ACCT (WS-DAY-COUNT)\n"
      "           MOVE 'F'       TO WS-D-TYPE (WS-DAY-COUNT)\n"
      "           MOVE WS-FEE    TO WS-D-POSTED (WS-DAY-COUNT).\n\n"
      "       REJECT-ONE.\n"),
    E("cobol/EODCLOSE.cbl",
      "       01  WS-RV-NET            PIC S9(13)V99 VALUE 0.\n",
      "       01  WS-RV-NET            PIC S9(13)V99 VALUE 0.\n"
      "       01  WS-FE-COUNT          PIC 9(9) VALUE 0.\n"
      "       01  WS-FE-SUM            PIC S9(13)V99 VALUE 0.\n"),
    E("cobol/EODCLOSE.cbl",
      "           SUBTRACT WS-DB-SUM FROM WS-EXPECTED\n",
      "           SUBTRACT WS-DB-SUM FROM WS-EXPECTED\n           SUBTRACT WS-FE-SUM FROM WS-EXPECTED\n"),
    E("cobol/EODCLOSE.cbl",
      "                       MOVE HIST-POSTED TO WS-RV-POSTED (WS-RV-COUNT)\n",
      "                       MOVE HIST-POSTED TO WS-RV-POSTED (WS-RV-COUNT)\n"
      "                   WHEN HIST-TXN (23:1) = 'F'\n"
      "                       ADD 1 TO WS-FE-COUNT\n"
      "                       ADD HIST-POSTED TO WS-FE-SUM\n"),
    E("cobol/STMTPRT.cbl",
      "               WHEN 'R' MOVE 'REVERSAL' TO WD-DESC\n",
      "               WHEN 'R' MOVE 'REVERSAL' TO WD-DESC\n"
      "               WHEN 'F' MOVE 'FEE'      TO WD-DESC\n"),
    E("cobol/EODCLOSE.cbl",
      "           MOVE \"REVERSALS\"       TO RPT-LABEL\n",
      "           MOVE \"FEES\"            TO RPT-LABEL\n"
      "           MOVE WS-FE-COUNT       TO RPT-COUNT\n"
      "           MOVE WS-FE-SUM         TO RPT-VALUE\n"
      "           PERFORM PUT-LINE\n"
      "           MOVE \"REVERSALS\"       TO RPT-LABEL\n"),
]


# ------------------------------------------------------------------------------------------------ T1: reversal of a previous day
T1 = [
    # VALIDATE: read the history; a reversal may name a credit or debit posted on an earlier day
    E("cobol/VALIDATE.cbl",
      "           SELECT TXN-FILE ASSIGN TO \"DAILYTXN\"\n",
      "           SELECT HIST-FILE ASSIGN TO \"HISTIN\"\n"
      "               ORGANIZATION IS LINE SEQUENTIAL\n"
      "               FILE STATUS IS WS-FS-HIST.\n"
      "           SELECT TXN-FILE ASSIGN TO \"DAILYTXN\"\n"),
    E("cobol/VALIDATE.cbl",
      "       FD  TXN-FILE.\n",
      "       FD  HIST-FILE.\n           COPY HISTREC.\n       FD  TXN-FILE.\n"),
    E("cobol/VALIDATE.cbl",
      "       01  WS-FS-TXN            PIC XX.\n",
      "       01  WS-FS-TXN            PIC XX.\n       01  WS-FS-HIST           PIC XX.\n"),
    E("cobol/VALIDATE.cbl",
      "       01  WS-ORIG-IX           PIC 9(5).\n",
      "       01  WS-ORIG-IX           PIC 9(5).\n"
      "      *    CREDITS AND DEBITS FROM EARLIER DAYS, AND THEIR REVERSALS\n"
      "       01  WS-HC-COUNT          PIC 9(6) VALUE 0.\n"
      "       01  WS-HC-TABLE.\n"
      "           05 WS-HC-ENTRY OCCURS 100000 TIMES.\n"
      "              10 WS-HC-ID       PIC X(12).\n"
      "              10 WS-HC-ACCT     PIC X(10).\n"
      "              10 WS-HC-AMOUNT   PIC X(11).\n"
      "              10 WS-HC-CURRENCY PIC X(3).\n"
      "              10 WS-HC-REVERSED PIC X.\n"
      "       01  WS-HR-COUNT          PIC 9(6) VALUE 0.\n"
      "       01  WS-HR-TABLE.\n"
      "           05 WS-HR-ENTRY OCCURS 20000 TIMES.\n"
      "              10 WS-HR-ORIG     PIC X(12).\n"
      "              10 WS-HR-ACCT     PIC X(10).\n"
      "       01  WS-HC-IX             PIC 9(6).\n"
      "       01  WS-K                 PIC 9(6).\n"),
    E("cobol/VALIDATE.cbl",
      "           PERFORM LOAD-CURRENCIES\n",
      "           PERFORM LOAD-CURRENCIES\n           PERFORM LOAD-HISTORY\n"),
    E("cobol/VALIDATE.cbl",
      "       ADD-CURRENCY-FROM.\n",
      "       LOAD-HISTORY.\n"
      "           OPEN INPUT HIST-FILE\n"
      "           IF WS-FS-HIST NOT = \"00\"\n"
      "               DISPLAY \"VALIDATE: CANNOT OPEN HISTORY \" WS-FS-HIST\n"
      "               MOVE 8 TO RETURN-CODE\n"
      "               STOP RUN\n"
      "           END-IF\n"
      "           MOVE 'N' TO WS-EOF\n"
      "           PERFORM UNTIL END-OF-FILE\n"
      "               READ HIST-FILE\n"
      "                   AT END SET END-OF-FILE TO TRUE\n"
      "                   NOT AT END PERFORM TAKE-HISTORY\n"
      "               END-READ\n"
      "           END-PERFORM\n"
      "           CLOSE HIST-FILE\n"
      "      *    MARK THE ORIGINALS THAT WERE ALREADY REVERSED\n"
      "           PERFORM VARYING WS-K FROM 1 BY 1 UNTIL WS-K > WS-HR-COUNT\n"
      "               PERFORM VARYING WS-I FROM 1 BY 1\n"
      "                       UNTIL WS-I > WS-HC-COUNT\n"
      "                   IF WS-HC-ID (WS-I) = WS-HR-ORIG (WS-K)\n"
      "                      AND WS-HC-ACCT (WS-I) = WS-HR-ACCT (WS-K)\n"
      "                       MOVE 'Y' TO WS-HC-REVERSED (WS-I)\n"
      "                   END-IF\n"
      "               END-PERFORM\n"
      "           END-PERFORM.\n\n"
      "       TAKE-HISTORY.\n"
      "           EVALUATE HIST-TXN (23:1)\n"
      "               WHEN 'C'\n"
      "               WHEN 'D'\n"
      "                   ADD 1 TO WS-HC-COUNT\n"
      "                   MOVE HIST-TXN (1:12)  TO WS-HC-ID (WS-HC-COUNT)\n"
      "                   MOVE HIST-TXN (13:10) TO WS-HC-ACCT (WS-HC-COUNT)\n"
      "                   MOVE HIST-TXN (24:11) TO WS-HC-AMOUNT (WS-HC-COUNT)\n"
      "                   MOVE HIST-TXN (35:3)\n"
      "                     TO WS-HC-CURRENCY (WS-HC-COUNT)\n"
      "                   MOVE 'N' TO WS-HC-REVERSED (WS-HC-COUNT)\n"
      "               WHEN 'R'\n"
      "                   ADD 1 TO WS-HR-COUNT\n"
      "                   MOVE HIST-TXN (46:12) TO WS-HR-ORIG (WS-HR-COUNT)\n"
      "                   MOVE HIST-TXN (13:10) TO WS-HR-ACCT (WS-HR-COUNT)\n"
      "           END-EVALUATE.\n\n"
      "       ADD-CURRENCY-FROM.\n"),
    E("cobol/VALIDATE.cbl",
      "               IF WS-ORIG-IX = 0\n"
      "                   MOVE \"08\" TO WS-CODE\n"
      "               ELSE\n",
      "               IF WS-ORIG-IX = 0\n"
      "                   PERFORM CHECK-HISTORY-REVERSAL\n"
      "               ELSE\n"),
    E("cobol/VALIDATE.cbl",
      "       ACCEPT-ONE.\n",
      "      *    THE ORIGINAL IS NOT FROM TODAY: LOOK IN THE HISTORY.\n"
      "       CHECK-HISTORY-REVERSAL.\n"
      "           MOVE 0 TO WS-HC-IX\n"
      "           PERFORM VARYING WS-K FROM 1 BY 1 UNTIL WS-K > WS-HC-COUNT\n"
      "               IF WS-HC-ID (WS-K) = TXN-ORIG-ID\n"
      "                  AND WS-HC-ACCT (WS-K) = TXN-ACCT\n"
      "                   MOVE WS-K TO WS-HC-IX\n"
      "               END-IF\n"
      "           END-PERFORM\n"
      "           IF WS-HC-IX = 0\n"
      "               MOVE \"08\" TO WS-CODE\n"
      "           ELSE\n"
      "               IF WS-HC-REVERSED (WS-HC-IX) = 'Y'\n"
      "                  OR WS-HC-AMOUNT (WS-HC-IX) NOT = TXN-AMOUNT\n"
      "                  OR WS-HC-CURRENCY (WS-HC-IX) NOT = TXN-CURRENCY\n"
      "                   MOVE \"08\" TO WS-CODE\n"
      "               ELSE\n"
      "                   MOVE 'Y' TO WS-HC-REVERSED (WS-HC-IX)\n"
      "               END-IF\n"
      "           END-IF.\n\n"
      "       ACCEPT-ONE.\n"),
    # POSTTXN: find the original's type and posted amount in the history when it isn't from today
    E("cobol/POSTTXN.cbl",
      "       01  WS-ORIG-IX           PIC 9(5).\n",
      "       01  WS-ORIG-IX           PIC 9(5).\n"
      "       01  WS-ORIG-TYPE         PIC X.\n"
      "       01  WS-ORIG-POSTED       PIC 9(10)V99.\n"
      "      *    CREDITS AND DEBITS FROM EARLIER DAYS\n"
      "       01  WS-HC-COUNT          PIC 9(6) VALUE 0.\n"
      "       01  WS-HC-TABLE.\n"
      "           05 WS-HC-ENTRY OCCURS 100000 TIMES.\n"
      "              10 WS-HC-ID       PIC X(12).\n"
      "              10 WS-HC-ACCT     PIC X(10).\n"
      "              10 WS-HC-TYPE     PIC X.\n"
      "              10 WS-HC-POSTED   PIC 9(10)V99.\n"
      "       01  WS-K                 PIC 9(6).\n"),
    E("cobol/POSTTXN.cbl",
      "                       MOVE HIST-REC TO HIST-OUT-REC\n                       WRITE HIST-OUT-REC\n",
      "                       MOVE HIST-REC TO HIST-OUT-REC\n                       WRITE HIST-OUT-REC\n"
      "                       IF HIST-TXN (23:1) = 'C' OR HIST-TXN (23:1) = 'D'\n"
      "                           ADD 1 TO WS-HC-COUNT\n"
      "                           MOVE HIST-TXN (1:12)\n"
      "                             TO WS-HC-ID (WS-HC-COUNT)\n"
      "                           MOVE HIST-TXN (13:10)\n"
      "                             TO WS-HC-ACCT (WS-HC-COUNT)\n"
      "                           MOVE HIST-TXN (23:1)\n"
      "                             TO WS-HC-TYPE (WS-HC-COUNT)\n"
      "                           MOVE HIST-POSTED\n"
      "                             TO WS-HC-POSTED (WS-HC-COUNT)\n"
      "                       END-IF\n"),
    E("cobol/POSTTXN.cbl",
      "                   IF WS-ORIG-IX = 0\n"
      "                       MOVE \"08\" TO REJ-CODE\n"
      "                       PERFORM REJECT-ONE\n"
      "                   ELSE\n"
      "                       MOVE WS-D-POSTED (WS-ORIG-IX) TO WS-POSTED\n"
      "                       IF WS-D-TYPE (WS-ORIG-IX) = 'C'\n",
      "                   IF WS-ORIG-TYPE = SPACE\n"
      "                       MOVE \"08\" TO REJ-CODE\n"
      "                       PERFORM REJECT-ONE\n"
      "                   ELSE\n"
      "                       MOVE WS-ORIG-POSTED TO WS-POSTED\n"
      "                       IF WS-ORIG-TYPE = 'C'\n"),
    E("cobol/POSTTXN.cbl",
      "                   MOVE WS-I TO WS-ORIG-IX\n"
      "               END-IF\n"
      "           END-PERFORM.\n",
      "                   MOVE WS-I TO WS-ORIG-IX\n"
      "               END-IF\n"
      "           END-PERFORM\n"
      "           MOVE SPACE TO WS-ORIG-TYPE\n"
      "           IF WS-ORIG-IX > 0\n"
      "               MOVE WS-D-TYPE (WS-ORIG-IX)   TO WS-ORIG-TYPE\n"
      "               MOVE WS-D-POSTED (WS-ORIG-IX) TO WS-ORIG-POSTED\n"
      "           ELSE\n"
      "               PERFORM VARYING WS-K FROM 1 BY 1\n"
      "                       UNTIL WS-K > WS-HC-COUNT\n"
      "                   IF WS-HC-ID (WS-K) = TXN-ORIG-ID\n"
      "                      AND WS-HC-ACCT (WS-K) = TXN-ACCT\n"
      "                       MOVE WS-HC-TYPE (WS-K)   TO WS-ORIG-TYPE\n"
      "                       MOVE WS-HC-POSTED (WS-K) TO WS-ORIG-POSTED\n"
      "                   END-IF\n"
      "               END-PERFORM\n"
      "           END-IF.\n"),
]


def materialize(edits, dest):
    dest = pathlib.Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(BASE, dest, ignore=shutil.ignore_patterns("build", "data"))
    (dest / "data").mkdir()
    shutil.copy(BASE / "data" / "RATES", dest / "data" / "RATES")
    for path, old, new, count in edits:
        p = dest / path
        s = p.read_text()
        if s.count(old) != count:
            raise ValueError(f"{path}: expected {count} match(es), found {s.count(old)}: {old[:60]!r}")
        p.write_text(s.replace(old, new))
    return dest


SOLUTIONS = {"T1": T1, "T2": T2, "T3": T3, "T4": T4, "T5": T5, "T6": T6}


# ------------------------------------------------------------------------------------------------ mutants
# Each mutant is the task's solution plus one plausible mistake (edits applied after the solution's edits).
MUTANTS = {
    "T1": [
        ("skip-history-lookup", [E("cobol/VALIDATE.cbl", "                   PERFORM CHECK-HISTORY-REVERSAL\n",
                                   "                   MOVE \"08\" TO WS-CODE\n")]),
        ("no-already-reversed-check", [E("cobol/VALIDATE.cbl",
                                         "               IF WS-HC-REVERSED (WS-HC-IX) = 'Y'\n"
                                         "                  OR WS-HC-AMOUNT (WS-HC-IX) NOT = TXN-AMOUNT\n",
                                         "               IF WS-HC-AMOUNT (WS-HC-IX) NOT = TXN-AMOUNT\n")]),
        ("no-amount-check", [E("cobol/VALIDATE.cbl",
                               "               IF WS-HC-REVERSED (WS-HC-IX) = 'Y'\n"
                               "                  OR WS-HC-AMOUNT (WS-HC-IX) NOT = TXN-AMOUNT\n",
                               "               IF WS-HC-REVERSED (WS-HC-IX) = 'Y'\n")]),
        ("history-direction-inverted", [E("cobol/POSTTXN.cbl",
                                          "                       MOVE WS-HC-TYPE (WS-K)   TO WS-ORIG-TYPE\n",
                                          "                       IF WS-HC-TYPE (WS-K) = 'C'\n"
                                          "                           MOVE 'D' TO WS-ORIG-TYPE\n"
                                          "                       ELSE\n"
                                          "                           MOVE 'C' TO WS-ORIG-TYPE\n"
                                          "                       END-IF\n")]),
        ("reversal-posts-received-amount", [E("cobol/POSTTXN.cbl",
                                              "                       MOVE WS-HC-POSTED (WS-K) TO WS-ORIG-POSTED\n",
                                              "                       MOVE TXN-AMOUNT TO WS-ORIG-POSTED\n")]),
    ],
    "T2": [
        ("off-by-one-misses-previous", [E("cobol/VALIDATE.cbl",
                                          "           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-SEEN-COUNT\n",
                                          "           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I >= WS-SEEN-COUNT\n")]),
        ("compares-account-not-id", [E("cobol/VALIDATE.cbl",
                                       "               IF WS-SEEN-ID (WS-I) = TXN-ID\n",
                                       "               IF WS-SEEN-ID (WS-I) (1:10) = TXN-ACCT\n")]),
        ("records-id-before-checking", [E("cobol/VALIDATE.cbl",
                                          "           IF WS-CODE = SPACES\n               PERFORM CHECK-DUPLICATE\n",
                                          "           ADD 1 TO WS-SEEN-COUNT\n"
                                          "           MOVE TXN-ID TO WS-SEEN-ID (WS-SEEN-COUNT)\n"
                                          "           IF WS-CODE = SPACES\n               PERFORM CHECK-DUPLICATE\n")]),
        ("only-previous-record", [E("cobol/VALIDATE.cbl",
                                    "           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-SEEN-COUNT\n",
                                    "           PERFORM VARYING WS-I FROM WS-SEEN-COUNT BY 1\n"
                                    "                   UNTIL WS-I > WS-SEEN-COUNT\n")]),
        ("compares-11-of-12-chars", [E("cobol/VALIDATE.cbl",
                                       "               IF WS-SEEN-ID (WS-I) = TXN-ID\n",
                                       "               IF WS-SEEN-ID (WS-I) (1:11) = TXN-ID (1:11)\n")]),
    ],
    "T3": [
        ("fee-from-the-10th", [E("cobol/POSTTXN.cbl", "                      AND WS-A-MDEBITS (WS-A-IX) >= 10\n",
                                 "                      AND WS-A-MDEBITS (WS-A-IX) >= 9\n")]),
        # 01/12: "fee-counts-as-debit" was dropped: once a fee applies the count is already past 10, so counting
        # the fee changes nothing (an equivalent mutant). Replaced by charging the fee before the debit.
        ("fee-printed-as-unknown", [E("cobol/STMTPRT.cbl", "               WHEN 'F' MOVE 'FEE'      TO WD-DESC\n", "")]),
        # 01/12 (amendment 5): "fee-before-debit" gave its place to "fee-printed-as-unknown" (the legacy printout).
        ("limit-ignores-fee", [E("cobol/POSTTXN.cbl", "                   SUBTRACT WS-FEE FROM WS-AFTER-FEE\n", "")]),
        ("month-compared-by-year", [E("cobol/POSTTXN.cbl",
                                      "              AND HIST-TXN (38:6) = WS-PROCDATE-X (1:6)\n",
                                      "              AND HIST-TXN (38:4) = WS-PROCDATE-X (1:4)\n")]),
        ("close-ignores-fees", [E("cobol/EODCLOSE.cbl", "           SUBTRACT WS-FE-SUM FROM WS-EXPECTED\n", "")]),
    ],
    "T4": [
        ("plain-rounded", [E("cobol/POSTTXN.cbl", "                   COMPUTE WS-POSTED ROUNDED MODE NEAREST-EVEN\n",
                             "                   COMPUTE WS-POSTED ROUNDED\n")]),
        ("all-currencies", [E("cobol/POSTTXN.cbl", "               IF WS-A-CURRENCY (WS-A-IX) = 'EUR'\n",
                              "               IF WS-A-CURRENCY (WS-A-IX) NOT = SPACES\n")]),
        ("transaction-side-eur", [E("cobol/POSTTXN.cbl", "               IF WS-A-CURRENCY (WS-A-IX) = 'EUR'\n",
                                    "               IF TXN-CURRENCY = 'EUR'\n")]),
        ("mode-truncation", [E("cobol/POSTTXN.cbl", "                   COMPUTE WS-POSTED ROUNDED MODE NEAREST-EVEN\n",
                               "                   COMPUTE WS-POSTED ROUNDED MODE TRUNCATION\n")]),
        ("half-even-also-in-brl-total", [E("cobol/EODCLOSE.cbl", "               COMPUTE WS-BRL-ONE = WS-BRL-PROD\n",
                                           "               COMPUTE WS-BRL-ONE ROUNDED MODE NEAREST-EVEN\n"
                                           "                   = WS-BRL-PROD\n")]),
    ],
    "T5": [
        ("blank-channel-rejected", [E("copybooks/TXNREC.cpy",
                                      "              88 TXN-CHANNEL-OK VALUES 'BR' 'IB' 'MB' 'AT' SPACES.\n",
                                      "              88 TXN-CHANNEL-OK VALUES 'BR' 'IB' 'MB' 'AT'.\n")]),
        ("stmt-channel-one-left", [E("copybooks/STMTREC.cpy",
                                     "           05 STMT-DATE         PIC 9(8).\n           05 STMT-CHANNEL      PIC X(2).\n"
                                     "           05 FILLER            PIC X(9).\n",
                                     "           05 STMT-DATE         PIC 9(7).\n           05 STMT-CHANNEL      PIC X(2).\n"
                                     "           05 FILLER            PIC X(10).\n")]),
        ("channel-lines-after-reconciled", [E("cobol/EODCLOSE.cbl",
                                              "           MOVE WS-RECONCILED     TO WS-FL-FLAG\n"
                                              "           MOVE WS-FLAG-LINE      TO RPT-LINE\n           WRITE RPT-LINE\n",
                                              "           MOVE WS-RECONCILED     TO WS-FL-FLAG\n")
                                            , E("cobol/EODCLOSE.cbl",
                                                "           PERFORM VARYING WS-CH FROM 1 BY 1 UNTIL WS-CH > 5\n",
                                                "           MOVE WS-RECONCILED     TO WS-FL-FLAG\n"
                                                "           MOVE WS-FLAG-LINE      TO RPT-LINE\n           WRITE RPT-LINE\n"
                                                "           PERFORM VARYING WS-CH FROM 1 BY 1 UNTIL WS-CH > 5\n")]),
        ("java-blank-as-empty", [E("java/src/bank/stmt/StatementReader.java",
                                   "                line.substring(59, 61).isBlank() ? null : line.substring(59, 61));",
                                   "                line.substring(59, 61).trim());")]),
        ("java-channel-shifted", [E("java/src/bank/stmt/StatementReader.java",
                                    "                line.substring(59, 61).isBlank() ? null : line.substring(59, 61));",
                                    "                line.substring(60, 62).isBlank() ? null : line.substring(60, 62));")]),
    ],
    "T6": [
        ("sign-trailing", [E("copybooks/STMTREC.cpy", "                                SIGN LEADING SEPARATE.\n",
                             "                                SIGN TRAILING SEPARATE.\n")]),
        ("sign-embedded", [E("copybooks/STMTREC.cpy", "                                SIGN LEADING SEPARATE.\n",
                             "                                SIGN LEADING.\n")]),
        ("java-ignores-sign", [E("java/src/bank/stmt/StatementReader.java",
                                 "        return field.charAt(0) == '-' ? v.negate() : v;", "        return v;")]),
        ("java-old-positions", [E("java/src/bank/stmt/StatementReader.java",
                                  "                signed2(line.substring(38, 52)),\n                LocalDate.parse(line.substring(52, 60), DATE));",
                                  "                signed2(\"+\" + line.substring(38, 51)),\n                LocalDate.parse(line.substring(52, 60), DATE));")]),
        ("printout-layout-not-updated", [E("cobol/STMTPRT.cbl",
                                           "           05 IN-BAL            PIC S9(11)V99\n                                SIGN LEADING SEPARATE.\n",
                                           "           05 IN-BAL            PIC 9(11)V99.\n"),
                                         E("cobol/STMTPRT.cbl",
                                           "           05 FILLER            PIC X(10).\n       FD  PRT-FILE.\n",
                                           "           05 FILLER            PIC X(11).\n       FD  PRT-FILE.\n")]),
    ],
}


def materialize_mutant(task, name, dest):
    edits = dict(MUTANTS[task])[name]
    return materialize(SOLUTIONS[task] + edits, dest)
