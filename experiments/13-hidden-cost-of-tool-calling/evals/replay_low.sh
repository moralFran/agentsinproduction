#!/bin/sh
# The forced-answer replay at the low thinking level on Qwen4, three parts, each on a newly loaded model:
#   1. all held-out questions with the loop's 8 steps      -> heldout-forced-replay-$TAG.jsonl
#   2. the order check on the histories saved by part 1    -> heldout-forced-replay-$TAG.order.jsonl
#   3. a stress run with a step limit of 2 (more questions reach the limit; kept apart from part 1)
#                                                          -> heldout-forced-replay-$TAG-steps2.jsonl
# TAG (default low2) names one run: its result files and its folder replay-$TAG/. The run with the tag low
# (2026-12-22 07:12) was disturbed by another model being loaded and is kept as it is.
# Every start of a part writes its own files in the folder (PART.TIME.log, .ollama.log, .logpos), so a rerun
# that skips finished questions cannot overwrite the logs of an earlier attempt. A part during which Ollama
# evicted a model or loaded an MLX model was disturbed: the script stops there and marks the whole run invalid
# (replay-$TAG/INVALID). A run marked invalid is never continued, because its finished questions would be
# skipped and counted as clean: repeat it with a new TAG.
# Ollama begins a new log when it starts. A part during which the log was replaced or got shorter cannot be
# checked that way: the script stops and leaves replay-$TAG/UNVERIFIED, and the run is not continued until
# someone has read Ollama's logs for that time and either marked the run invalid or deleted that file.
cd "$(dirname "$0")" || exit 1
# This unloads every model and may restart Ollama, whoever is using it. ollama.lock covers only this folder.
[ "$OLLAMA_EXCLUSIVE" = yes ] || { echo "This script unloads every model from Ollama. Close other programs that use it, then set OLLAMA_EXCLUSIVE=yes."; exit 1; }
# One script at a time may unload models or restart Ollama: hold ollama.lock (see evallock.py) for the whole run.
[ -n "$EVAL_LOCK" ] || { export EVAL_LOCK=1; exec lockf -k -t 0 ollama.lock "./$(basename "$0")" "$@"; }
M=huihui_ai/Qwen4-abliterated:35b-a3b-UD-Q5_K_M
TAG=${TAG:-low2}
D=${D:-replay-$TAG}
OUT=${OUT:-.}  # where the result files go
PY=${PY:-../.venv/bin/python}  # check_replay_low.sh puts a stand-in here and points D and OUT at a temporary folder
fail() { echo "$(date) FAILED: $1"; exit 1; }
# Stop unless Ollama is this script's alone: no agent container and no eval that it did not start.
alone() {
  names=$(docker ps --format '{{.Names}}') || fail "docker ps failed, cannot tell whether an agent is running"
  others=$(echo "$names" | grep -v -e '^llm-agent-proxy-1$' -e '^llm-agent-recorder-1$' | grep 'agent')
  [ -z "$others" ] || fail "other agent containers are running: $others"
  busy=$(pgrep -fl 'eval_[a-z_]*\.py|bench/bench\.py|ctx_probe\.py|forced_answer_replay\.py|history_replay\.py|history_blocks\.sh|glimmer\.sh|concurrency\.sh|sweep\.sh')
  [ -z "$busy" ] || fail "another eval is using Ollama: $busy"
}
# Unload every model. Never when an agent is running: a model loaded now could be the agent's.
free_models() {
  alone
  loaded=$(ollama ps) || fail "ollama ps failed, cannot tell which models are loaded"
  for name in $(echo "$loaded" | awk 'NR > 1 {print $1}'); do ollama stop "$name" || fail "could not unload $name"; done
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    left=$(ollama ps | awk 'NR > 1 {print $1}' | tr '\n' ' ') || fail "ollama ps failed after the unload"
    [ -n "$left" ] || return 0
    sleep 1
  done
  fail "still loaded after the unload: $left"
}
# part NAME STEPS FILE [order]: one replay command with its own log, log position and slice of Ollama's log
part() {
  free_models
  stamp=$(date +%Y%m%d-%H%M%S)
  log=~/.ollama/logs/server.log
  pos=$(wc -c < $log | tr -d ' ') && ino=$(stat -f %i $log) || fail "cannot read Ollama's log"
  echo "$pos $ino" > $D/$1.$stamp.logpos
  echo "$(date) start $1"
  ( sleep 90; echo "== $1 $(date)"; ollama ps ) >> $D/ollama-ps.txt 2>&1 &
  HELDOUT_REPLAY_RESULTS=$OUT/$3 REPLAY_THINK=low REPLAY_STEPS=$2 $PY -I forced_answer_replay.py $M $4 > $D/$1.$stamp.log 2>&1
  status=$?
  now=$(stat -f %i $log 2>/dev/null); size=$(wc -c < $log 2>/dev/null | tr -d ' ')
  if [ "$now" != "$ino" ] || [ -z "$size" ] || [ "$size" -lt "$pos" ] || ! tail -c +$((pos + 1)) $log > $D/$1.$stamp.ollama.log; then
    echo "$(date) part $1: Ollama's log was replaced, got shorter or could not be read during it (file $ino then ${now:-none}, $pos then ${size:-no} bytes)" > $D/UNVERIFIED
    fail "$1 could not be checked and the run $TAG stops: read Ollama's logs for that time (server-1.log is the log before), then mark the run invalid or delete $D/UNVERIFIED"
  fi
  if grep -q 'evicting\|msg="MLX request scheduler"' $D/$1.$stamp.ollama.log; then
    echo "$(date) part $1: Ollama evicted a model or loaded an MLX model during it, see $D/$1.$stamp.ollama.log" > $D/INVALID
    fail "$1 was disturbed and the run $TAG is marked invalid: repeat it with a new TAG"
  fi
  [ $status -eq 0 ] || fail "see $D/$1.$stamp.log"
}
mkdir -p $D
[ ! -e $D/INVALID ] || fail "the run $TAG is marked invalid and is not continued ($(cat $D/INVALID)): repeat it with a new TAG"
[ ! -e $D/UNVERIFIED ] || fail "the run $TAG has a part that could not be checked ($(cat $D/UNVERIFIED)): read Ollama's logs for that time, then mark the run invalid or delete $D/UNVERIFIED"
{ date; ollama --version; grep -o "OLLAMA_NUM_PARALLEL:[0-9]*\|OLLAMA_CONTEXT_LENGTH:[0-9]*\|OLLAMA_KEEP_ALIVE:[0-9a-z]*" ~/.ollama/logs/server.log | sort -u; } >> $D/run.txt
./mem_sample.sh $D/mem.csv 15 & SAMPLER=$!
trap 'kill $SAMPLER 2>/dev/null' EXIT
part low 8 heldout-forced-replay-$TAG.jsonl
part low-order 8 heldout-forced-replay-$TAG.jsonl order
part low-steps2 2 heldout-forced-replay-$TAG-steps2.jsonl
free_models
echo "$(date) all done"
