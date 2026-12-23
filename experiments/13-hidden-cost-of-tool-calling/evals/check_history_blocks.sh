#!/bin/sh
# Self-check for history_blocks.sh: launchctl, Ollama, Docker and the model calls are stand-ins in a temporary
# folder, so nothing real is restarted or loaded. Prints ok. Under a minute: the script's short waits are cut.
# Three guards, added after a run of this check loaded a model in the middle of a measurement (2026-12-22): it
# refuses when the script calls Python other than through $PY and $PY3, it refuses while an eval is running, and
# the script gets an Ollama address nothing listens on.
cd "$(dirname "$0")" || exit 1
[ "$(grep -c 'venv/bin/python\|python3' history_blocks.sh)" = 2 ] || { echo "history_blocks.sh calls Python directly: the stand-ins would be bypassed"; exit 1; }
busy=$(pgrep -fl 'forced_answer_replay|history_replay\.py|eval_[a-z_]*\.py|bench/bench\.py|ctx_probe\.py')
[ -z "$busy" ] || { echo "an eval is running, run this check when Ollama is idle: $busy"; exit 1; }
export STUB_T=$(mktemp -d) REAL_PY=$PWD/../.venv/bin/python
mkdir -p $STUB_T/bin $STUB_T/home/.ollama/logs
stub() { cat > $STUB_T/bin/$1; chmod +x $STUB_T/bin/$1; }
stub launchctl <<'S'
#!/bin/sh
echo "launchctl $*" >> $STUB_T/calls
f=$STUB_T/env; [ "$2" != OLLAMA_KV_CACHE_DISK_SIZE ] || f=$STUB_T/envdisk; [ "$2" != OLLAMA_KV_CACHE_DIR ] || f=$STUB_T/envdir
case $1 in getenv) cat $f 2>/dev/null;; setenv) printf %s "$3" > $f;; unsetenv) rm -f $f;; esac
S
stub pkill <<'S'
#!/bin/sh
echo "pkill $*" >> $STUB_T/calls; rm -f $STUB_T/running
S
stub pgrep <<'S'
#!/bin/sh
case "$*" in *-x*) [ -e $STUB_T/running ];; *) exit 1;; esac
S
stub open <<'S'
#!/bin/sh
echo "open $*" >> $STUB_T/calls
[ ! -e $STUB_T/openfail ] || exit 0
[ ! -e $STUB_T/restorefail ] || [ -e $STUB_T/env ] || exit 0  # only the start with the earlier settings fails
touch $STUB_T/running
# like Ollama: a new log at each start, its settings in one stamped line
echo "time=$(date +%Y-%m-%dT%H:%M:%S).000-03:00 level=INFO msg=\"server config\" OLLAMA_NUM_PARALLEL:$(cat $STUB_T/env 2>/dev/null || echo 0) OLLAMA_CONTEXT_LENGTH:131072 OLLAMA_KV_CACHE_DISK_SIZE:$([ -e $STUB_T/diskignored ] || cat $STUB_T/envdisk 2>/dev/null) OLLAMA_KV_CACHE_DISK_TTL:" > $HOME/.ollama/logs/server.log
S
stub find <<'S'
#!/bin/sh
# the real find; with $STUB_T/findfail it lists nothing and ends with an error
[ ! -e $STUB_T/findfail ] || exit 1
exec /usr/bin/find "$@"
S
stub shasum <<'S'
#!/bin/sh
# the real shasum; with $STUB_T/shafail it prints nothing and ends with an error
[ ! -e $STUB_T/shafail ] || exit 1
exec /usr/bin/shasum "$@"
S
stub docker <<'S'
#!/bin/sh
[ ! -e $STUB_T/dockerfail ] || exit 1
cat $STUB_T/containers
S
stub ollama <<'S'
#!/bin/sh
echo "ollama $*" >> $STUB_T/calls
[ "$1" != ps ] || { echo "NAME ID SIZE PROCESSOR CONTEXT RUNNER UNTIL"; cat $STUB_T/loaded 2>/dev/null; }
[ "$1" != stop ] || rm -f $STUB_T/loaded
S
stub curl <<'S'
#!/bin/sh
echo "curl $*" | cut -c1-80 >> $STUB_T/calls
case "$*" in *api/version*) [ -e $STUB_T/running ]; exit $?;; esac
case $(cat $STUB_T/chat) in
  fail) exit 22;;
  agent) printf 'llm-agent-proxy-1\nllm-agent-run-7\n' > $STUB_T/containers; exit 22;;
  dockerdown) touch $STUB_T/dockerfail; exit 22;;
esac
cat $STUB_T/loadlines >> $HOME/.ollama/logs/server.log
window=65536; [ "$(cat $STUB_T/chat)" != smallwindow ] || window=16384
echo "muse-glimmer-1.5:latest 48d59e0e5f2d 19 GB 100% GPU $window mlx 4 minutes from now" >> $STUB_T/loaded
S
stub sleep <<'S'
#!/bin/sh
# short waits are cut; the memory sampler's stays, away from the output that a scene waits for
[ "$1" -gt 3 ] || exec /bin/sleep 0.05
exec /bin/sleep "$1" > /dev/null 2>&1
S
stub tail <<'S'
#!/bin/sh
# the real tail; with $STUB_T/tailfail a capture (-c) still delivers its lines but ends with an error
/usr/bin/tail "$@" || exit 1
case "$1" in -c) [ ! -e $STUB_T/tailfail ];; esac
S
stub py <<'S'
#!/bin/sh
case "$*" in *loadcheck*|-c*) exec $REAL_PY "$@";; esac
case "$*" in
  *record*) for last; do :; done; for i in 1 2 3 4; do echo '{"messages": [{"role": "assistant"}, {"role": "tool"}, {"role": "assistant"}]}'; done > $last
    case $(cat $STUB_T/record) in
      reload) cat $STUB_T/loadlines >> $HOME/.ollama/logs/server.log;;
      diskwrite) sleep 2; mkdir -p $HOME/Library/Caches/ollama/kv-v1/x; touch $HOME/Library/Caches/ollama/kv-v1/x/1.kv;;
      dirwrite) sleep 2; mkdir -p "$(cat $STUB_T/envdir)/x"; touch "$(cat $STUB_T/envdir)/x/1.kv";;
      findfail) mkdir -p $HOME/Library/Caches/ollama/kv-v1; touch $STUB_T/findfail;;
      tailfail) touch $STUB_T/tailfail;;
      rotate) mv $HOME/.ollama/logs/server.log $HOME/.ollama/logs/server-1.log; cat $STUB_T/loadlines > $HOME/.ollama/logs/server.log;;
      agent) printf 'llm-agent-proxy-1\nllm-agent-run-7\n' > $STUB_T/containers; echo "agent-model:latest id 27 GB 100% GPU 65536 llamacpp 4m" >> $STUB_T/loaded;;
    esac;;
  # like the real scripts: a replay adds only the rows its file does not have yet, the other two print theirs
  *replay*) case $(cat $STUB_T/record) in full|short|nobench) ;; *) exit 1;; esac
    variant=$6 out=$7; [ "$(cat $STUB_T/record)" = short ] && n=7 || n=8
    [ -e $out ] || for i in $(seq $n); do echo "{\"variant\": \"$variant\"}"; done > $out;;
  *eval_domain*) for i in $(seq 21); do echo "{\"keep\": $LIB_KEEP_THINKING}"; done;;
  *bench.py*) [ "$(cat $STUB_T/record)" = nobench ] || for i in $(seq 20); do echo '{"bench": 1}'; done;;
  *) exit 1;;
esac
S
# what Ollama logs for a load when the slot count is set: no context, which ollama ps gives (the curl stand-in above)
planned='msg="MLX request scheduler" parallel=2 drafting=shared-verification attention=per-request'
other='msg="MLX request scheduler" parallel=4 drafting=shared-verification attention=per-request'

# scene NAME CONTAINERS ENV CHAT LOADLINES RECORD [openfail]: one run of the script in a clean folder; its output is in $OUT
# The log starts with the line of a server started the day before with 2 slots, the value the script asks for.
scene() {
  [ -n "$KEEP" ] || rm -rf $STUB_T/d
  rm -rf $STUB_T/calls $STUB_T/env $STUB_T/running $STUB_T/loaded $STUB_T/dockerfail $STUB_T/openfail $STUB_T/tailfail $STUB_T/envdisk $STUB_T/diskignored $STUB_T/findfail $STUB_T/restorefail $STUB_T/envdir $STUB_T/home/Library; : > $STUB_T/calls
  echo 'time=2026-12-21T10:00:00.000-03:00 level=INFO msg="server config" OLLAMA_NUM_PARALLEL:2 OLLAMA_CONTEXT_LENGTH:131072' > $STUB_T/home/.ollama/logs/server.log
  [ -z "$7" ] || touch $STUB_T/$7
  [ "$6" != dirwrite ] || printf %s "$STUB_T/other cache" > $STUB_T/envdir
  printf '%s\n' "$2" > $STUB_T/containers; [ -z "$3" ] || printf %s "$3" > $STUB_T/env
  echo "$4" > $STUB_T/chat; echo "$5" > $STUB_T/loadlines; echo "$6" > $STUB_T/record
  OUT=$(HOME=$STUB_T/home PATH=$STUB_T/bin:$PATH OLLAMA_EXCLUSIVE=${ALLOWED-yes} EVAL_LOCK=1 D=$STUB_T/d PY=$STUB_T/bin/py PY3=$STUB_T/bin/py TRIES=2 \
        OLLAMA_URL=http://127.0.0.1:9 OLLAMA_HOST=127.0.0.1:9 ./history_blocks.sh 2>&1); CODE=$?
  NAME=$1
}
no() { echo "FAILED in '$NAME': $1"; echo "$OUT" | tail -5; cat $STUB_T/calls; exit 1; }
calls() { grep -c "$1" $STUB_T/calls; }

ALLOWED=; scene "no permission" "llm-agent-proxy-1" "" ok "$planned" full; unset ALLOWED
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "set OLLAMA_EXCLUSIVE=yes" && [ ! -s $STUB_T/calls ] || no "nothing may start without permission"
scene "an agent container is running at the start" "llm-agent-run-7" "" fail "$planned" ok
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "other agent containers" || no "it must refuse to start"
[ "$(calls 'setenv\|unsetenv\|pkill\|open')" = 0 ] || no "a run that never restarted Ollama must leave its settings alone"

scene "the load fails after the restart, variable was unset" "llm-agent-proxy-1" "" fail "$planned" ok
[ $CODE -ne 0 ] && [ ! -e $STUB_T/envdisk ] && echo "$OUT" | grep -q "ollama restarted: .*OLLAMA_KV_CACHE_DISK_SIZE:0$" && echo "$OUT" | grep -q "ollama restored: OLLAMA_NUM_PARALLEL:0 .*OLLAMA_KV_CACHE_DISK_SIZE:$" || no "Ollama must be restarted without the variable"
[ "$(calls pkill)" = 2 ] && [ ! -e $STUB_T/env ] && [ "$(grep -o 'OLLAMA_NUM_PARALLEL:[0-9]*' $STUB_T/home/.ollama/logs/server.log | tail -1)" = OLLAMA_NUM_PARALLEL:0 ] || no "two restarts, variable unset again"

scene "the load fails after the restart, variable was 3" "llm-agent-proxy-1" 3 fail "$planned" ok
[ "$(cat $STUB_T/env)" = 3 ] && echo "$OUT" | grep -q "ollama restored: OLLAMA_NUM_PARALLEL:3 " || no "the earlier value must come back"

scene "an agent starts during the run" "llm-agent-proxy-1" "" agent "$planned" ok
echo "$OUT" | grep -q "NOT RESTORED: an agent container is running" && [ "$(calls pkill)" = 1 ] && [ ! -e $STUB_T/env ] || no "no restart under a running agent, but the variable goes back"

scene "Docker cannot be asked when the run ends" "llm-agent-proxy-1" "" dockerdown "$planned" ok
echo "$OUT" | grep -q "NOT RESTORED: an agent container is running (docker ps failed, cannot tell)" && [ "$(calls pkill)" = 1 ] && [ ! -e $STUB_T/env ] || no "no restart when it cannot be known that Ollama is free"

scene "an agent starts between two conditions" "llm-agent-proxy-1" "" ok "$planned" agent
[ -e $STUB_T/d/record.done ] && echo "$OUT" | grep -q "other agent containers are running" || no "the next condition must not start"
[ "$(calls 'ollama stop agent-model')" = 0 ] && [ -e $STUB_T/loaded ] || no "the agent's model must stay loaded"
echo "$OUT" | grep -q "NOT RESTORED: an agent container is running (llm-agent-run-7)" && [ "$(calls pkill)" = 1 ] || no "no restart under the agent"

scene "Ollama does not come back after the restart" "llm-agent-proxy-1" "" ok "$planned" ok openfail
echo "$OUT" | grep -q "did not restart with OLLAMA_NUM_PARALLEL=2: ollama did not answer after the start" || no "an old log line must not confirm a restart"
[ "$(calls 'api/chat')" = 0 ] && [ ! -e $STUB_T/d/record.done ] && [ ! -e $STUB_T/env ] || no "nothing is loaded and the variable goes back"
echo "$OUT" | grep -q "NOT RESTORED: ollama did not answer after the start" || no "the failed restore must be said"

scene "Ollama starts with its disk cache on" "llm-agent-proxy-1" "" ok "$planned" ok diskignored
echo "$OUT" | grep -q "did not restart with" && [ "$(calls 'api/chat')" = 0 ] || no "nothing may be loaded while the disk cache is on"

scene "Ollama writes to its disk cache during a condition" "llm-agent-proxy-1" "" ok "$planned" diskwrite
echo "$OUT" | grep -q "record: the load changed during the condition.*wrote to its disk cache" && [ ! -e $STUB_T/d/record.done ] || no "the condition must not be accepted"

scene "Ollama writes to a disk cache in another folder" "llm-agent-proxy-1" "" ok "$planned" dirwrite
echo "$OUT" | grep -q "record: the load changed during the condition.*wrote to its disk cache" && [ ! -e $STUB_T/d/record.done ] || no "the folder Ollama was given must be searched"

scene "the disk cache cannot be searched" "llm-agent-proxy-1" "" ok "$planned" findfail
echo "$OUT" | grep -q "record: the load changed during the condition.*could not search" && [ ! -e $STUB_T/d/record.done ] || no "a search that failed is not 'nothing written'"

scene "the load has other slots" "llm-agent-proxy-1" "" ok "$other" ok
echo "$OUT" | grep -q "record: the load is not the planned one" && [ ! -e $STUB_T/d/record.done ] && [ ! -e $STUB_T/d/conversations.jsonl ] || no "a wrong load must stop before anything is measured"

scene "the load has another window" "llm-agent-proxy-1" "" smallwindow "$planned" ok
echo "$OUT" | grep -q "record: the load is not the planned one" && [ ! -e $STUB_T/d/record.done ] && [ ! -e $STUB_T/d/conversations.jsonl ] || no "a load with another window must stop before anything is measured"

scene "the model is loaded again during a condition" "llm-agent-proxy-1" "" ok "$planned" reload
echo "$OUT" | grep -q "record: the load changed during the condition" && [ ! -e $STUB_T/d/record.done ] || no "the condition must not be accepted"
ls $STUB_T/d/conversations.jsonl.mismatch.* > /dev/null 2>&1 && grep -q "MISMATCH" $STUB_T/d/loads.txt || no "its files must be moved aside and the mismatch written down"

# the new log holds exactly one planned load, so only the file itself shows that Ollama restarted
scene "Ollama's log is replaced during a condition" "llm-agent-proxy-1" "" ok "$planned" rotate
echo "$OUT" | grep -q "record: the load changed during the condition.*Ollama's log was replaced since the load" && [ ! -e $STUB_T/d/record.done ] || no "a restart during a condition must not be accepted"

# the lines that were captured hold one planned load, but the capture ended with an error
scene "the log is only partly captured when a condition ends" "llm-agent-proxy-1" "" ok "$planned" tailfail
echo "$OUT" | grep -q "record: the load changed during the condition.*could not capture Ollama's log" && [ ! -e $STUB_T/d/record.done ] || no "a capture that failed must not be accepted"

scene "the planned load" "llm-agent-proxy-1" "" ok "$planned" ok
[ -e $STUB_T/d/record.done ] && grep -q "== record .* as planned" $STUB_T/d/loads.txt || no "a planned load must be accepted"
echo "$OUT" | grep -q "ollama restored" || no "the later failure must still restore Ollama"

# every condition of the plan leaves its own file: 12 replays of the 8 saved calls, 6 benchmarks, 4 domain runs
scene "the whole run" "llm-agent-proxy-1" "" ok "$planned" full
[ $CODE -eq 0 ] && echo "$OUT" | grep -q "all done" && echo "$OUT" | grep -q "ollama restored" || no "it must finish and restore Ollama"
for b in 1 2 3; do for c in fresh-keep fresh-omit bench-keep bench-omit; do
  [ "$(grep -c "\"${c#*-}\"" $STUB_T/d/replay-b$b-$c.jsonl)" = 8 ] && [ -e $STUB_T/d/b$b-$c.done ] || no "b$b-$c must have 8 rows of its own variant"
done; done
for r in keep-1:1 keep-2:1 omit-1:0 omit-2:0; do
  [ "$(grep -c "\"keep\": ${r#*:}" $STUB_T/d/domain-${r%:*}.jsonl)" = 21 ] || no "domain-${r%:*} must have 21 rows with its own setting"
done
[ "$(ls $STUB_T/d/replay-*.jsonl | grep -c .) $(ls $STUB_T/d/bench-*.jsonl | grep -c .) $(ls $STUB_T/d/*.done | grep -c .) $(grep -c 'as planned' $STUB_T/d/loads.txt)" = "12 6 17 17" ] || no "files, benchmarks, finished conditions or loads do not add up"

scene "everything is measured but Ollama is not restored" "llm-agent-proxy-1" "" ok "$planned" full restorefail
[ $CODE -ne 0 ] && [ "$(ls $STUB_T/d/*.done | grep -c .)" = 17 ] && echo "$OUT" | grep -q "NOT RESTORED" && ! echo "$OUT" | grep -q "all done" || no "a failed restore must not end as a success"

scene "the whole run, for the reruns below" "llm-agent-proxy-1" "" ok "$planned" full
KEEP=1
scene "a finished run is started again" "llm-agent-proxy-1" "" ok "$planned" full
[ $CODE -eq 0 ] && [ "$(echo "$OUT" | grep -c 'already done')" = 17 ] && [ "$(calls 'api/chat')" = 0 ] && [ "$(calls 'pkill\|open\|setenv\|ollama stop')" = 0 ] || no "everything is skipped, nothing is loaded or restarted"
# the files are complete, but were made from something else: nothing may be skipped as done
cp $STUB_T/d/conversations.jsonl $STUB_T/kept; sed 's/"tool"/"tool", "content": "other"/' $STUB_T/kept > $STUB_T/d/conversations.jsonl
scene "a conversation was changed, with the same number of lines" "llm-agent-proxy-1" "" ok "$planned" full
other() { [ $CODE -ne 0 ] && echo "$OUT" | grep -q "$1 is finished, but not with these" && ! echo "$OUT" | grep -q "all done" && [ "$(calls 'api/chat\|pkill')" = 0 ] || no "finished files of another run must be refused"; }
other record; mv $STUB_T/kept $STUB_T/d/conversations.jsonl
export HIST_THINK=low; scene "another thinking level" "llm-agent-proxy-1" "" ok "$planned" full; unset HIST_THINK; other record
export LIB_LIMIT=8; scene "another loop setting" "llm-agent-proxy-1" "" ok "$planned" full; unset LIB_LIMIT; other record
cp $STUB_T/d/domain-keep-2.done $STUB_T/kept; : > $STUB_T/d/domain-keep-2.done
scene "a .done file that does not say what it was made from" "llm-agent-proxy-1" "" ok "$planned" full; other domain-keep-2; mv $STUB_T/kept $STUB_T/d/domain-keep-2.done
mkdir $STUB_T/marks; cp $STUB_T/d/*.done $STUB_T/marks; for f in $STUB_T/d/*.done; do : > $f; done; touch $STUB_T/shafail
scene "no hash can be made and the .done files are empty" "llm-agent-proxy-1" "" ok "$planned" full
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "record: could not work out the hash" && ! echo "$OUT" | grep -q "all done" || no "two missing hashes are not the same hash"
rm $STUB_T/shafail; mv $STUB_T/marks/*.done $STUB_T/d/
mv $STUB_T/d/replay-b2-fresh-omit.jsonl $STUB_T/d/moved
scene "a finished condition has lost its replay" "llm-agent-proxy-1" "" ok "$planned" full
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "replay-b2-fresh-omit.jsonl has 0 rows, expected 8" || no "a .done file alone must not be accepted"
mv $STUB_T/d/moved $STUB_T/d/replay-b2-fresh-omit.jsonl; : > $STUB_T/d/bench-b1-bench-keep.jsonl
scene "a finished condition has an empty benchmark" "llm-agent-proxy-1" "" ok "$planned" full
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "bench-b1-bench-keep.jsonl has 0 rows, expected 20" || no "an empty benchmark must not be accepted"
KEEP=

scene "a benchmark prints nothing and exits 0" "llm-agent-proxy-1" "" ok "$planned" nobench
[ $CODE -ne 0 ] && echo "$OUT" | grep -q "bench-b1-bench-omit.jsonl has 0 rows, expected 20" && [ "$(ls $STUB_T/d/*.done | grep -c .)" = 1 ] || no "the condition must stop before its replay"

scene "a replay ends with a row missing" "llm-agent-proxy-1" "" ok "$planned" short
echo "$OUT" | grep -q "has 7 rows, expected 8" && [ "$(ls $STUB_T/d/*.done | grep -c .)" = 1 ] || no "an incomplete condition must not be accepted"
rm -rf $STUB_T
echo ok
