#!/bin/sh
# run_cases.sh [case-dir ...] - runs the batch on each test case and compares the results.
# With no argument, runs every directory under tests/cases. A case is a small, self-contained bank:
#   accounts.txt                   the accounts before the first day (format: tests/tools/accounts.py)
#   history.txt                    optional, HISTORY records from earlier days (100 characters each)
#   control                        the last processed date, YYYYMMDD
#   inbox/DAILYTXN.<date>          one or more days, run in date order
#   expected/<date>/rc             the exit code daily.sh must return (0, 4 or 8)
#   expected/<date>/<FILE>         optional: REJECTS, STMT, REPORT, VALIDTXN, HISTORY or PRINTOUT, compared line by line
#                                  (trailing spaces ignored)
#   expected/<date>/accounts.txt   optional: the accounts after the day, in the text format
#   expected/<date>/STMT.java      optional: what the Java reader sees in that day's STMT, one line per record
#                                  (the output of java bank.stmt.StatementDump <STMT>)
# A case must compare at least one thing (an rc or a file); a case with no expectation fails.
# Prints PASS or FAIL per case; exits 1 if any case fails.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BIN="${BANK_BIN:-$ROOT/build}"
[ -x "$BIN/VALIDATE" ] || sh "$ROOT/jobs/build.sh" >/dev/null || { echo "run_cases: build failed"; exit 1; }
JT=$(mktemp -d)
javac -d "$JT" $(find "$ROOT/java/src" "$ROOT/java/test" -name '*.java') >/dev/null 2>&1 || { echo "run_cases: Java build failed"; exit 1; }
[ $# -gt 0 ] || set -- "$ROOT"/tests/cases/*/
ANYFAIL=0
for CASE in "$@"; do
    CASE=${CASE%/}
    [ -d "$CASE" ] || continue
    NAME=$(basename "$CASE")
    W=$(mktemp -d)
    mkdir -p "$W/gen/INIT" "$W/inbox"
    cp "${CASE}/RATES" "$W/RATES" 2>/dev/null || cp "$ROOT/data/RATES" "$W/RATES"
    python3 "$ROOT/tests/tools/accounts.py" to-bin "$CASE/accounts.txt" "$W/gen/INIT/ACCOUNTS"
    if [ -f "$CASE/history.txt" ]; then cp "$CASE/history.txt" "$W/gen/INIT/HISTORY"; else : > "$W/gen/INIT/HISTORY"; fi
    cp "$CASE/control" "$W/gen/INIT/CONTROL"
    cp "$CASE"/inbox/* "$W/inbox/"
    ln -s gen/INIT "$W/current"
    FAIL=""
    CHECKS=0
    for f in $(ls "$W/inbox" | sort); do
        d=${f#DAILYTXN.}
        BANK_DATA="$W" BANK_BIN="$BIN" sh "$ROOT/jobs/daily.sh" "$d" > "$W/log.$d" 2>&1
        rc=$?
        E="$CASE/expected/$d"
        [ -d "$E" ] || continue
        if [ -f "$E/rc" ]; then CHECKS=$((CHECKS + 1)); [ "$(cat "$E/rc")" != "$rc" ] && FAIL="$FAIL $d:rc($rc)"; fi
        G=$(ls -d "$W"/gen/"$d"-* 2>/dev/null | tail -1)
        for x in REJECTS STMT REPORT VALIDTXN HISTORY PRINTOUT; do
            [ -f "$E/$x" ] || continue
            CHECKS=$((CHECKS + 1))
            if [ -z "$G" ] || [ ! -f "$G/$x" ]; then FAIL="$FAIL $d:$x"; continue; fi
            sed 's/ *$//' "$E/$x" > "$W/want"; sed 's/ *$//' "$G/$x" > "$W/got"
            diff -q "$W/want" "$W/got" >/dev/null 2>&1 || FAIL="$FAIL $d:$x"
        done
        if [ -f "$E/STMT.java" ]; then
            CHECKS=$((CHECKS + 1))
            if [ -z "$G" ] || [ ! -f "$G/STMT" ]; then FAIL="$FAIL $d:STMT.java"
            else
                java -cp "$JT" bank.stmt.StatementDump "$G/STMT" > "$W/java-got" 2>&1
                sed 's/ *$//' "$E/STMT.java" > "$W/java-want"
                diff -q "$W/java-want" "$W/java-got" >/dev/null 2>&1 || FAIL="$FAIL $d:STMT.java"
            fi
        fi
        if [ -f "$E/accounts.txt" ]; then
            CHECKS=$((CHECKS + 1))
            if [ -z "$G" ] || ! python3 "$ROOT/tests/tools/accounts.py" to-text "$G/ACCOUNTS" | diff -q - "$E/accounts.txt" >/dev/null; then
                FAIL="$FAIL $d:accounts"
            fi
        fi
    done
    [ "$CHECKS" -gt 0 ] || FAIL=" no expectation"
    if [ -z "$FAIL" ]; then echo "PASS $NAME"; else echo "FAIL $NAME:$FAIL"; ANYFAIL=1; fi
    rm -rf "$W"
done
rm -rf "$JT"
exit "$ANYFAIL"
