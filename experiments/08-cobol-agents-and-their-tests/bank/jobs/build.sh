#!/bin/sh
# build.sh - compiles every COBOL program in cobol/ and the Java statement reader.
# VALIDATE, POSTTXN, STMTPRT and EODCLOSE are the batch steps (executables). Any other program in cobol/ is
# compiled as a module, so the steps can CALL it. New copybooks go in copybooks/.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT="${BANK_BIN:-$ROOT/build}"
mkdir -p "$OUT"
for f in "$ROOT"/cobol/*.cbl; do
    name=$(basename "$f" .cbl)
    case "$name" in
        VALIDATE|POSTTXN|STMTPRT|EODCLOSE) cobc -x -std=ibm -Wall -I "$ROOT/copybooks" -o "$OUT/$name" "$f" ;;
        *)                         cobc -m -std=ibm -Wall -I "$ROOT/copybooks" -o "$OUT/$name.so" "$f" ;;
    esac
done
mkdir -p "$OUT/java"
javac -d "$OUT/java" $(find "$ROOT/java/src" -name '*.java')
echo "build: ok"
