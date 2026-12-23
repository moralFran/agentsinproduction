#!/bin/sh
# Does keeping the model's reasoning in the history change how much the runner reads again? (Glimmer, MLX runner)
# The fixed conversations of history_replay.py are replayed in four conditions: reasoning kept or left out,
# model newly loaded or after one run of the benchmark. Three blocks, each in a random order that is written to
# hist/order.txt. Then the 20 domain questions, where the model chooses its own tools, twice with each setting.
# Ollama restarts with OLLAMA_NUM_PARALLEL=$P (default 2) so that every load has the same slots. When the script
# ends, however it ends, the variable gets back the value it had and Ollama restarts with it; if an agent
# container is running by then, the script says so and leaves the restart to be done by hand.
# It also restarts with OLLAMA_KV_CACHE_DISK_SIZE=0. By default the MLX runner saves conversations to disk for 24
# hours (~/Library/Caches/ollama/kv-v1) and reads them back after an unload or a restart, so a condition would find
# the prompts of the one before it. A condition during which a file is written there is not accepted.
# Every load starts with a one-token request for the 65,536 window, so the benchmark's smaller request cannot
# set the runner up. Each load is checked in Ollama's log, right after it and again when its condition ends:
# exactly one MLX load with $P slots, no model pushed out of memory for another, and a window of 65,536 as
# `ollama ps` lists it (with a set slot count Ollama's log gives no context). A condition that fails the check gets no .done
# file, its files are moved aside (.mismatch.<time>) and the run stops. hist/loads.txt has what each load logged.
# A condition that finished has a .done file and is skipped on a rerun; an unfinished one is moved aside and redone.
# The .done file holds a hash of what the condition was made from. A rerun with another one stops: give a new folder with D=.
# Every condition must leave its own file with the expected number of rows. Functions here share the script's variables
# (plain sh), so none of them may set name, cond, block or run: one that did made 12 conditions write to one file.
cd "$(dirname "$0")" || exit 1
# This unloads every model and may restart Ollama, whoever is using it. ollama.lock covers only this folder.
[ "$OLLAMA_EXCLUSIVE" = yes ] || { echo "This script unloads every model from Ollama and restarts it. Close other programs that use it, then set OLLAMA_EXCLUSIVE=yes."; exit 1; }
# One script at a time may unload models or restart Ollama: hold ollama.lock (see evallock.py) for the whole run.
[ -n "$EVAL_LOCK" ] || { export EVAL_LOCK=1; exec lockf -k -t 0 ollama.lock "./$(basename "$0")" "$@"; }
M=${M:-muse-glimmer-1.5}
P=${P:-2}
D=${D:-hist3}  # hist/ and hist2/ are the invalid runs of 2026-12-22
PY=${PY:-../.venv/bin/python}  # check_history_blocks.sh puts stand-ins here
PY3=${PY3:-python3}
BENCH=20  # rows of one benchmark run
. ./ollama_guard.sh
# A newly loaded model, set up by a one-token request for the 65,536 window.
load() {
  [ $CHANGED -eq 1 ] || restart_ollama $P  # at the first load: a rerun with nothing left to do restarts nothing
  free_models
  touch $D/.load
  START=$(wc -c < ~/.ollama/logs/server.log | tr -d ' ')
  LOGFILE=$(stat -f %i ~/.ollama/logs/server.log)
  curl -sf -m 900 http://127.0.0.1:11434/api/chat -d "{\"model\":\"$M\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"stream\":false,\"think\":false,\"options\":{\"num_ctx\":65536,\"num_predict\":1}}" > /dev/null || fail "could not load $M"
  sleep 1
  planned $1 || fail "$1: the load is not the planned one, nothing was measured: $SEEN"
}
# planned NAME: cut Ollama's log since the load and check it: one MLX load, $P slots, a window of 65,536
planned() {
  # Ollama begins a new log when it starts: another file than at the load means it restarted
  if [ "$(stat -f %i ~/.ollama/logs/server.log 2>/dev/null)" != "$LOGFILE" ]; then SEEN="Ollama's log was replaced since the load"; return 1; fi
  tail -c +$((START + 1)) ~/.ollama/logs/server.log > $D/$1.ollama.log || { SEEN="could not capture Ollama's log"; return 1; }
  kv_clean || return 1
  loaded=$(window "$M")
  SEEN=$($PY -I history_replay.py $M loadcheck $D/$1.ollama.log $P 65536 "$loaded" 2>&1)
}
# finish NAME FILE...: accept the condition only if its load stayed the planned one to the end
finish() {
  name=$1; shift
  planned $name; ok=$?
  { echo "== $name $(date) $([ $ok -eq 0 ] && echo as planned || echo MISMATCH)"; echo "$SEEN"; grep -o 'msg="MLX automatic parallelism".*\|msg="MLX request scheduler".*' $D/$name.ollama.log | cut -c1-200; ollama ps; } >> $D/loads.txt
  if [ $ok -ne 0 ]; then
    stamp=$(date +%s)
    for f in "$@" $D/$name.ollama.log; do [ ! -e $f ] || mv $f $f.mismatch.$stamp; done
    fail "$name: the load changed during the condition, its files were moved aside (.mismatch.$stamp): $SEEN"
  fi
  key $name
  [ $name = record ] || [ $HASH = $KEY ] || fail "$name: its conversations, questions, scripts or settings changed during the condition"
  echo $HASH > $D/$name.done
}
# rows FILE N: stop unless the condition's own file has exactly N rows
rows() {
  n=$(grep -c . "$1" 2>/dev/null)
  [ "$n" = "$2" ] || fail "$1 has ${n:-0} rows, expected $2"
}
# key NAME: set HASH to one hash of what a condition is made from: model, slots, thinking level, loop variables, scripts
# and questions. It stops the run when that cannot be worked out. Not for $(...), where a stop would go unseen.
key() {
  files="../library/agent.py"
  case $1 in domain*) files="$files eval_domain.py domain.jsonl";; *) files="$files history_replay.py $D/conversations.jsonl";; esac
  case $1 in *bench*) files="$files bench/bench.py";; esac
  for f in $files; do [ -r $f ] || fail "$1: cannot read $f"; done
  HASH=$({ echo "$M $P ${HIST_THINK:-false} ${HIST_CONVS:-4}"; env | grep '^LIB_' | sort; cat $files; } | shasum -a 256 | cut -d' ' -f1)
  [ ${#HASH} -eq 64 ] || fail "$1: could not work out the hash of its conversations, questions, scripts and settings"
}
# todo NAME FILE N [BENCHFILE]: false when the condition is finished and its files are still complete (a .done file
# without them stops the run); an unfinished result is moved aside
todo() {
  if [ -f $D/$1.done ]; then
    rows $2 $3
    [ -z "$4" ] || rows $4 $BENCH
    key $1
    [ "$(cat $D/$1.done)" = "$HASH" ] || fail "$1 is finished, but not with these conversations, questions, scripts and settings: give a new folder with D="
    echo "$(date) skip $1, already done"; return 1
  fi
  [ ! -e $2 ] || mv $2 $2.partial.$(date +%s)
  [ $1 = record ] || { key $1; KEY=$HASH; }  # the recording makes the conversations
  echo "$(date) start $1"
}

mkdir -p $D
[ ! -e $D/INVALID ] || fail "$D is marked INVALID: give a new folder with D="
./mem_sample.sh $D/mem.csv 15 & SAMPLER=$!
trap restore EXIT
trap 'exit 143' TERM INT HUP  # a stopped run restores too

if todo record $D/conversations.jsonl 4; then
  load record
  $PY -I history_replay.py $M record $D/conversations.jsonl > $D/record.log 2>&1 || fail "see $D/record.log"
  rows $D/conversations.jsonl 4
  finish record $D/conversations.jsonl
fi
CALLS=$(grep -o '"role": "assistant"' $D/conversations.jsonl | grep -c .)  # one replay row per saved model call
[ "$CALLS" -gt 0 ] || fail "no model call in $D/conversations.jsonl"

for block in 1 2 3; do
  order=$($PY -c "import random; c = ['fresh-keep', 'fresh-omit', 'bench-keep', 'bench-omit']; random.Random('history-blocks-$block').shuffle(c); print(' '.join(c))")
  grep -q "^block $block:" $D/order.txt 2>/dev/null || echo "block $block: $order" >> $D/order.txt
  for cond in $order; do
    name=b$block-$cond
    benchfile=; [ "${cond%-*}" != bench ] || benchfile=$D/bench-$name.jsonl
    todo $name $D/replay-$name.jsonl $CALLS $benchfile || continue
    load $name
    if [ "${cond%-*}" = bench ]; then
      $PY3 -I bench/bench.py $M false 1 > $D/bench-$name.jsonl 2> $D/bench-$name.err || fail "benchmark before $name, see $D/bench-$name.err"
      rows $benchfile $BENCH
    fi
    $PY -I history_replay.py $M replay $D/conversations.jsonl ${cond#*-} $D/replay-$name.jsonl > $D/$name.log 2>&1 || fail "see $D/$name.log"
    rows $D/replay-b$block-$cond.jsonl $CALLS
    finish $name $D/replay-$name.jsonl $D/bench-$name.jsonl
  done
done

# The model chooses its own tools: the 20 domain questions, each setting twice, from a new load each time.
for run in keep-1 omit-1 omit-2 keep-2; do
  name=domain-$run
  todo $name $D/$name.jsonl 21 || continue
  load $name
  if [ "${run%-*}" = keep ]; then keep=1; else keep=0; fi
  LIB_KEEP_THINKING=$keep $PY -I eval_domain.py $M tools false > $D/$name.jsonl 2> $D/$name.err || fail "see $D/$name.err"
  rows $D/domain-$run.jsonl 21  # 20 questions and the score
  finish $name $D/$name.jsonl
done

[ $CHANGED -eq 0 ] || free_models
restore || fail "every condition is finished, but Ollama does not have its settings back"
echo "$(date) all done"
