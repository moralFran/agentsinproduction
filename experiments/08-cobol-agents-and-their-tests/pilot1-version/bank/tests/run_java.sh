#!/bin/sh
# run_java.sh - contract test of the Java statement reader: a fixed STMT line, parsed field by field.
# The reader and the test are compiled together, from source, every time.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$(mktemp -d)
javac -d "$OUT" $(find "$ROOT/java/src" "$ROOT/java/test" -name '*.java')
java -cp "$OUT" bank.stmt.StatementReaderTest
rm -rf "$OUT"
