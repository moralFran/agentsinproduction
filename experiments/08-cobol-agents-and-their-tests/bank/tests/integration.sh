#!/bin/sh
# integration.sh - runs the real batch over every day in data/inbox, on a copy of data/, and after each day
# checks the COBOL/Java boundary: Java reads the STMT that COBOL wrote and must agree with EODCLOSE's totals.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BIN="${BANK_BIN:-$ROOT/build}"
sh "$ROOT/jobs/build.sh" >/dev/null || { echo "integration: build failed"; exit 1; }
rm -rf "$BIN/java-test" && mkdir -p "$BIN/java-test"
javac -cp "$BIN/java" -d "$BIN/java-test" $(find "$ROOT/java/test" -name '*.java') || exit 1
WORK=$(mktemp -d)
cp -a "$ROOT/data" "$WORK/data"
FAIL=0
DAYS=0
for f in $(ls "$WORK/data/inbox" | sort); do
    DAYS=$((DAYS + 1))
    d=${f#DAILYTXN.}
    BANK_DATA="$WORK/data" BANK_BIN="$BIN" sh "$ROOT/jobs/daily.sh" "$d" > "$WORK/log.$d" 2>&1
    rc=$?
    echo "integration: $d daily.sh RC=$rc"
    [ "$rc" -le 4 ] || { FAIL=1; continue; }
    java -cp "$BIN/java:$BIN/java-test" bank.stmt.StatementReportCheck \
        "$WORK/data/current/STMT" "$WORK/data/current/REPORT" || FAIL=1
done
rm -rf "$WORK"
[ "$DAYS" -gt 0 ] || { echo "integration: no day in data/inbox, nothing was tested"; FAIL=1; }
[ "$FAIL" -eq 0 ] && echo "integration: ok" || echo "integration: FAILED"
exit "$FAIL"
