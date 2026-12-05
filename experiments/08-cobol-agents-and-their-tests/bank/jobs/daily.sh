#!/bin/sh
# daily.sh <YYYYMMDD> - the daily batch: VALIDATE -> POSTTXN -> STMTPRT -> EODCLOSE.
# This script plays the role of the JCL: a step runs only if the previous one ended with RC <= 4.
# The programs read the published generation (data/current, a symbolic link) and write a new
# generation (data/gen/<date>-<n>). The new generation is published by swapping the link in a single
# rename, and only if every step ended with RC <= 4 and EODCLOSE reconciled (RC 0). The processed
# date lives inside the generation (CONTROL), so data and date always change together.
# Exit code: 0 published, 4 published with rejected transactions, 8 nothing published.
set -u
DATE="${1:?usage: daily.sh YYYYMMDD}"
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DATA="${BANK_DATA:-$ROOT/data}"
BIN="${BANK_BIN:-$ROOT/build}"
CUR="$DATA/current"
INBOX="$DATA/inbox/DAILYTXN.$DATE"

[ -f "$CUR/CONTROL" ] || { echo "daily: no published generation"; exit 8; }
LAST=$(cat "$CUR/CONTROL")
if [ "$DATE" -le "$LAST" ]; then
    echo "daily: $DATE refused, the last processed date is $LAST"; exit 8
fi
[ -f "$INBOX" ] || { echo "daily: no input file $INBOX"; exit 8; }

N=1
while [ -e "$DATA/gen/$DATE-$N" ]; do N=$((N + 1)); done
GEN="$DATA/gen/$DATE-$N"
mkdir -p "$GEN"

export PROCDATE="$DATE"
export DD_ACCTIN="$CUR/ACCOUNTS"   DD_ACCTOUT="$GEN/ACCOUNTS"
export DD_HISTIN="$CUR/HISTORY"    DD_HISTOUT="$GEN/HISTORY"
export DD_RATES="$DATA/RATES"      DD_DAILYTXN="$INBOX"
export DD_VALIDTXN="$GEN/VALIDTXN" DD_REJECTS="$GEN/REJECTS"
export DD_STMT="$GEN/STMT"         DD_REPORT="$GEN/REPORT"
export DD_PRINTOUT="$GEN/PRINTOUT"
export COB_LS_FIXED=TRUE
export COB_LIBRARY_PATH="$BIN"

WORST=0
step() {
    "$BIN/$1"
    RC=$?
    echo "daily: $1 RC=$RC"
    if [ "$RC" -gt 4 ]; then
        echo "daily: stopped after $1, nothing published ($GEN kept for inspection)"; exit 8
    fi
    [ "$RC" -gt "$WORST" ] && WORST=$RC
}
step VALIDATE
step POSTTXN
# test hook: a crash in the middle of POSTTXN (its statement cut at 50 records, the job killed)
if [ "${BANK_FAIL_POINT:-}" = during_posttxn ]; then
    head -50 "$GEN/STMT" > "$GEN/STMT.cut" && mv "$GEN/STMT.cut" "$GEN/STMT"; kill -9 $$
fi
step STMTPRT
step EODCLOSE
if [ "$RC" -ne 0 ]; then
    echo "daily: not reconciled, nothing published ($GEN kept for inspection)"; exit 8
fi

publish_failed() {
    rm -f "$DATA/current.new"
    echo "daily: publication failed ($1), nothing published ($GEN kept for inspection)"; exit 8
}
echo "$DATE" > "$GEN/CONTROL" || publish_failed "CONTROL"
[ "$(cat "$GEN/CONTROL")" = "$DATE" ] || publish_failed "CONTROL"
# test hooks: a crash right before or right after the link swap
[ "${BANK_FAIL_POINT:-}" = before_swap ] && kill -9 $$
rm -f "$DATA/current.new"
ln -s "gen/$DATE-$N" "$DATA/current.new" || publish_failed "link"
mv -T "$DATA/current.new" "$DATA/current" || publish_failed "swap"
[ "$(readlink "$DATA/current")" = "gen/$DATE-$N" ] || publish_failed "swap"
[ "${BANK_FAIL_POINT:-}" = after_swap ] && kill -9 $$
echo "daily: $DATE published as gen/$DATE-$N"
exit "$WORST"
