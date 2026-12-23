#!/bin/sh
# Self-check for replay_tools.sh: Ollama, Docker, launchctl and the replay are stand-ins in a temporary folder, so
# nothing real is loaded or restarted. Prints ok. Same guards as check_history_blocks.sh.
cd "$(dirname "$0")" || exit 1
[ "$(grep -c 'venv/bin/python\|python3' replay_tools.sh ollama_guard.sh | tr '\n' ' ')" = "replay_tools.sh:1 ollama_guard.sh:0 " ] || { echo "a script calls Python directly: the stand-in would be bypassed"; exit 1; }
busy=$(pgrep -fl 'forced_answer_replay|history_replay\.py|eval_[a-z_]*\.py|bench/bench\.py|ctx_probe\.py')
[ -z "$busy" ] || { echo "an eval is running, run this check when Ollama is idle: $busy"; exit 1; }
export T=$(mktemp -d) REAL_PY=$PWD/../.venv/bin/python
mkdir -p $T/bin $T/home/.ollama/logs
a='{"role": "assistant"}'; export TRACE="[$a, $a, $a]"  # every question's history: three model calls
sha() { $REAL_PY -c 'import json, sys, replay_summary; print(replay_summary.history_sha(json.loads(sys.argv[1])))' "$1"; }
export SHA=$(sha "$TRACE") CUT_SHA=$(sha "[$a, $a]")
stub() { { echo '#!/bin/sh'; cat; } > $T/bin/$1; chmod +x $T/bin/$1; }
stub launchctl <<'S'
case $1 in getenv) cat $T/env.$2 2>/dev/null;; setenv) printf %s "$3" > $T/env.$2;; unsetenv) rm -f $T/env.$2;; esac
S
stub pkill <<'S'
echo pkill >> $T/calls; rm -f $T/running
S
stub pgrep <<'S'
case "$*" in *-x*) [ -e $T/running ];; *) exit 1;; esac
S
stub open <<'S'
[ "$(cat $T/mode)" != norestore ] || [ -e $T/env.OLLAMA_NUM_PARALLEL ] || exit 0
touch $T/running
v() { cat $T/env.$1 2>/dev/null; }
n=$(v OLLAMA_NUM_PARALLEL)
echo "time=$(date +%Y-%m-%dT%H:%M:%S).000-03:00 msg=\"server config\" OLLAMA_NUM_PARALLEL:${n:-0} OLLAMA_CONTEXT_LENGTH:131072 OLLAMA_KV_CACHE_DISK_SIZE:$(v OLLAMA_KV_CACHE_DISK_SIZE) x" > $HOME/.ollama/logs/server.log
S
stub curl <<'S'
[ -e $T/running ]
S
stub docker <<'S'
cat $T/containers
S
stub ollama <<'S'
case $1 in ps) echo "NAME ID SIZE PROCESSOR CONTEXT RUNNER UNTIL"; cat $T/loaded 2>/dev/null; true;; stop) rm -f $T/loaded;; show) echo "FROM /blobs/$2"; echo "FROM /blobs/projector";; esac
S
stub sleep <<'S'
[ "$1" -gt 3 ] || exec /bin/sleep 0.05
exec /bin/sleep "$1" > /dev/null 2>&1
S
stub py <<'S'
case $2 in replay_summary.py) exec $REAL_PY "$@";; esac
echo "py $3 ${4:-main} think=$REPLAY_THINK q=$REPLAY_QUESTIONS cut=$REPLAY_CUT control=$REPLAY_CONTROL keep=$LIB_KEEP_THINKING par=$(cat $T/env.OLLAMA_NUM_PARALLEL 2>/dev/null) disk=$(cat $T/env.OLLAMA_KV_CACHE_DISK_SIZE 2>/dev/null)" >> $T/calls
log=$HOME/.ollama/logs/server.log mode=$(cat $T/mode) window=65536
main=${HELDOUT_REPLAY_RESULTS%.jsonl}
row() { echo "{\"model\": \"m\", \"chunk\": $1, \"first\": \"$2\", \"history_sha256\": \"$CUT_SHA\", \"trace_sha256\": \"$SHA\", \"settings\": {\"steps\": ${3:-2}}, \"pass_kept\": true}"; }
if [ $mode = nothing ] || [ $mode = resumed ]; then [ $mode = resumed ] || rm -f $main.jsonl $main.cut*; echo "chat requests 0"; exit 0; fi
if [ "$4" = cut ]; then
  n=$REPLAY_CUT o=$REPLAY_CONTROL; [ $mode != fewcuts ] || n=1; [ $mode != noorders ] || o=0
  for i in $(seq $n); do row $i; done > $main.cut.jsonl
  [ $mode != strangeorder ] || CUT_SHA=other
  [ $o -eq 0 ] || for i in $(seq $o); do row $i kept; row $i dropped; done > $main.cut.order.jsonl
else
  n=$REPLAY_QUESTIONS; [ $n -gt 0 ] || n=$(grep -c . heldout-questions.jsonl); [ $mode != fewrows ] || n=$((n - 1))
  for i in $(seq $n); do row $i '' 8; done > $main.jsonl
  for i in $(seq $n); do echo "{\"model\": \"m\", \"chunk\": $i, \"history\": $TRACE}"; done > $main.traces.jsonl
fi
[ $mode = uncounted ] || echo "chat requests 1"
case $3 in *glimmer*) echo "msg=\"starting mlx runner subprocess\" model=$3:latest port=1" >> $log;; *) echo "msg=\"loading model via llama-server\" model=/blobs/$3" >> $log;; esac
echo 'msg="loading model via llama-server" model=/blobs/embeddinggemma' >> $log
[ $mode != secondmodel ] || echo 'msg="loading model via llama-server" model=/blobs/unplanned' >> $log
[ $mode != secondchat ] || echo 'POST     "/api/chat"' >> $log
[ "$mode $4" != "toofew cut" ] || echo "only 1 of the 2 histories wanted"
echo 'POST "/api/chat"' >> $log
[ $mode != window ] || window=16384
case $3 in *glimmer*) slots=2; [ $mode != slots ] || slots=4; echo "msg=\"MLX request scheduler\" parallel=$slots drafting=x" >> $log;; esac
echo "$3:latest id 19 GB 100% GPU $window x 4 minutes from now" > $T/loaded
case "$mode $3" in
  evict*) echo "predicted to exceed available memory, evicting" >> $log;;
  "mlx "*Qwen*) echo 'msg="MLX request scheduler" parallel=2 x' >> $log;;
  "disk "*glimmer*) sleep 2; mkdir -p $HOME/Library/Caches/ollama/kv-v1; touch $HOME/Library/Caches/ollama/kv-v1/1.kv;;
  rotate*) mv $log $log.1; : > $log;;
  error*) exit 1;;
  "toofew "*) [ "$4" != cut ] || exit 3;;
esac
S
# scene NAME STAGE MODE [CONTAINER]: one run in a clean folder
scene() {
  [ -n "$KEEP" ] || rm -rf $T/d
  rm -rf $T/env.* $T/loaded $T/home/Library; : > $T/calls; touch $T/running
  echo "lines of an earlier day" > $T/home/.ollama/logs/server.log
  printf 'llm-agent-proxy-1\n%s\n' "$4" > $T/containers; echo "$3" > $T/mode; NAME=$1
  OUT=$(HOME=$T/home PATH=$T/bin:$PATH OLLAMA_EXCLUSIVE=${ALLOWED-yes} EVAL_LOCK=1 LIB_KEEP_THINKING=1 TRIES=2 D=$T/d PY=$T/bin/py \
        OLLAMA_URL=http://127.0.0.1:9 OLLAMA_HOST=127.0.0.1:9 ./replay_tools.sh $2 2>&1); CODE=$?
}
no() { echo "FAILED in '$NAME': $1"; echo "$OUT" | tail -5; cat $T/calls; exit 1; }
calls() { grep -c "$1" $T/calls; }
stopped() { [ $CODE -ne 0 ] && [ -s $T/d/$1 ] && ! echo "$OUT" | grep -q "$2 done" || no "the run must stop and be marked $1"; }

ALLOWED=; scene "no permission" probe clean; unset ALLOWED
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "set OLLAMA_EXCLUSIVE=yes" && [ ! -s $T/calls ] || no "nothing may start without permission"
scene "no stage is named" "" clean
[ $CODE -ne 0 ] && [ ! -s $T/calls ] || no "nothing may start"
scene "an agent is running" pilot clean llm-agent-run-7
[ $CODE -ne 0 ] && [ ! -s $T/calls ] || no "nothing may start or restart under an agent"
scene "the probe" probe clean
[ $CODE -eq 0 ] && [ "$(calls '^py ')" = 3 ] && [ "$(calls 'q=10 ')" = 3 ] && [ "$(calls 'think=false')" = 2 ] && [ "$(calls pkill)" = 0 ] || no "three parts, no restart"
[ "$(calls 'keep= ')" = 3 ] || no "a loop variable set outside must not reach the replay"
scene "the pilot" pilot clean
[ $CODE -eq 0 ] && [ "$(calls '^py ')" = 4 ] && [ "$(calls 'main think=low q=10 cut=2 control=1')" = 2 ] && [ "$(calls 'cut think=low')" = 2 ] || no "two models, a main and a cut part each"
[ "$(calls 'Qwen3.8.*par= disk=$')" = 2 ] && [ "$(calls 'glimmer.*par=2 disk=0$')" = 2 ] || no "only Glimmer runs with the changed settings"
[ "$(calls pkill)" = 2 ] && [ ! -e $T/env.OLLAMA_NUM_PARALLEL ] && [ ! -e $T/env.OLLAMA_KV_CACHE_DISK_SIZE ] && echo "$OUT" | grep -q "ollama restored" || no "Ollama gets its settings back"
KEEP=1; scene "the middle stage after the pilot" mid clean
[ $CODE -eq 0 ] && [ "$(calls 'main think=low q=30 cut=10 control=2')" = 2 ] && [ "$(calls pkill)" = 2 ] && echo "$OUT" | grep -q "mid done" || no "30 questions, ten cuts, two controls"
scene "the full run after it" full clean; KEEP=
[ $CODE -eq 0 ] && [ "$(calls 'main think=low q=0 cut=10 control=2')" = 2 ] || no "all questions, ten cuts, two controls"
scene "the pilot, to be started again" pilot clean
[ "$(stat -f %Lp $T/d) $(stat -f %Lp $T/d/huihui-low.jsonl)" = "700 600" ] || no "the files hold private text"
KEEP=1; scene "everything was already done" pilot resumed; KEEP=
[ $CODE -eq 0 ] || no "a part without a model call needs only its rows"
scene "nothing was made" pilot nothing
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "rows are missing.*0 finished, expected 10" || no "a stage without results is not done"
scene "a question is missing" probe fewrows
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "9 finished, expected 10" || no "every question must be there"
scene "a cut history is missing" pilot fewcuts
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "1 finished, expected 2" || no "both cuts must be there"
scene "the order check is missing" pilot noorders
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "0 order checks, expected 1" || no "the control must be there"
scene "the order check is of another history" pilot strangeorder
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "2 order rows do not belong" || no "a control must belong to the run"
scene "too few histories can be cut" pilot toofew
[ $CODE -ne 0 ] && [ "$(calls '^py ')" = 4 ] && echo "$OUT" | grep -q "pilot is incomplete" && ! echo "$OUT" | grep -q "pilot done" || no "the other model still runs, and the pilot is called incomplete"
scene "another model is loaded" probe secondmodel; stopped INVALID probe
scene "somebody else sends a chat request" probe secondchat; stopped INVALID probe
scene "the replay does not say how many requests it made" probe uncounted; stopped INVALID probe
scene "a model is evicted" pilot evict; stopped INVALID pilot
KEEP=1; scene "that run started again" pilot clean; KEEP=
[ $CODE -ne 0 ] && [ "$(calls '^py ')" = 0 ] || no "a run marked invalid must not be continued"
scene "an MLX model is loaded during a llama.cpp part" probe mlx; stopped INVALID probe
scene "another window" probe window; stopped INVALID probe
scene "Glimmer loads with other slots" pilot slots; stopped INVALID pilot
[ "$(calls pkill)" = 2 ] && [ ! -e $T/env.OLLAMA_NUM_PARALLEL ] || no "a stopped run restores Ollama too"
scene "Glimmer writes to the disk cache" pilot disk; stopped INVALID pilot
scene "Ollama's log is replaced" probe rotate; stopped UNVERIFIED probe
scene "the replay ends with an error" probe error
[ $CODE -ne 0 ] && [ "$(calls '^py ')" = 1 ] && [ ! -e $T/d/INVALID ] || no "it stops, and can be continued"
scene "Ollama is not restored" pilot norestore
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "NOT RESTORED" && ! echo "$OUT" | grep -q "pilot done" || no "a failed restore must not end as a success"
rm -rf $T
echo ok
