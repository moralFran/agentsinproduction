#!/bin/sh
# Self-check for replay_low.sh (or the script named as argument): Ollama, Docker and the replay are stand-ins in
# a temporary folder, so no model is loaded or unloaded. Prints ok.
# Same guards as check_history_blocks.sh: it refuses when the script calls Python other than through $PY, it
# refuses while an eval is running, and the script gets an Ollama address nothing listens on.
cd "$(dirname "$0")" || exit 1
SCRIPT=${1:-replay_low.sh}
[ "$(grep -c 'venv/bin/python\|python3' $SCRIPT)" = 1 ] || { echo "$SCRIPT calls Python directly: the stand-in would be bypassed"; exit 1; }
busy=$(pgrep -fl 'forced_answer_replay|history_replay\.py|eval_[a-z_]*\.py|bench/bench\.py|ctx_probe\.py')
[ -z "$busy" ] || { echo "an eval is running, run this check when Ollama is idle: $busy"; exit 1; }
export STUB_T=$(mktemp -d)
mkdir -p $STUB_T/bin $STUB_T/home/.ollama/logs
stub() { cat > $STUB_T/bin/$1; chmod +x $STUB_T/bin/$1; }
stub docker <<'S'
#!/bin/sh
cat $STUB_T/containers
S
stub ollama <<'S'
#!/bin/sh
echo "ollama $*" >> $STUB_T/calls
[ "$1" != ps ] || { echo "NAME ID SIZE PROCESSOR CONTEXT RUNNER UNTIL"; cat $STUB_T/loaded 2>/dev/null; }
[ "$1" != stop ] || rm -f $STUB_T/loaded
S
stub pgrep <<'S'
#!/bin/sh
exit 1
S
stub sleep <<'S'
#!/bin/sh
# the memory sampler's sleep outlives it: away from the output that a scene waits for
exec /bin/sleep "$1" > /dev/null 2>&1
S
stub py <<'S'
#!/bin/sh
echo "py $*" >> $STUB_T/calls
log=$HOME/.ollama/logs/server.log
case "$(cat $STUB_T/mode) $REPLAY_STEPS" in
  disturb*) echo 'msg="llama-server model predicted to exceed available memory, evicting"' >> $log;;
  rotate*) echo 'msg="llama-server model predicted to exceed available memory, evicting"' >> $log; mv $log $HOME/.ollama/logs/server-1.log; : > $log;;
  shorter*) : > $log;;
  "agent 2") printf 'llm-agent-proxy-1\nllm-agent-run-7\n' > $STUB_T/containers; echo "agent-model:latest id 27 GB 100% GPU 65536 llamacpp 4m" > $STUB_T/loaded;;
esac
S

# scene NAME MODE: one run of the script; a scene given "again" keeps the folder of the scene before it
scene() {
  NAME=$1
  if [ "$3" != again ]; then rm -rf $STUB_T/d $STUB_T/loaded; : > $STUB_T/calls; echo "lines of an earlier day" > $STUB_T/home/.ollama/logs/server.log; fi
  echo "llm-agent-proxy-1" > $STUB_T/containers; echo "$2" > $STUB_T/mode
  OUT_TEXT=$(HOME=$STUB_T/home PATH=$STUB_T/bin:$PATH OLLAMA_EXCLUSIVE=${ALLOWED-yes} EVAL_LOCK=1 TAG=check D=$STUB_T/d OUT=$STUB_T PY=$STUB_T/bin/py \
             OLLAMA_URL=http://127.0.0.1:9 OLLAMA_HOST=127.0.0.1:9 ./$SCRIPT 2>&1); CODE=$?
}
no() { echo "FAILED in '$NAME': $1"; echo "$OUT_TEXT" | tail -4; cat $STUB_T/calls; exit 1; }
calls() { grep -c "$1" $STUB_T/calls; }

ALLOWED=; scene "no permission" clean; unset ALLOWED
[ $CODE -ne 0 ] && echo "$OUT_TEXT" | grep -q "set OLLAMA_EXCLUSIVE=yes" && [ ! -s $STUB_T/calls ] || no "nothing may start without permission"
scene "an undisturbed run" clean
[ $CODE -eq 0 ] && echo "$OUT_TEXT" | grep -q "all done" && [ "$(calls '^py ')" = 3 ] || no "three parts must run to the end"
sleep 1
scene "the same tag started again" clean again
[ $CODE -eq 0 ] && [ "$(ls $STUB_T/d/low.*.log | grep -vc ollama)" = 2 ] && [ "$(ls $STUB_T/d/low.*.logpos | wc -l | tr -d ' ')" = 2 ] || no "the first attempt's logs must stay next to the second's"

scene "a part is disturbed" disturb
[ $CODE -ne 0 ] && echo "$OUT_TEXT" | grep -q "was disturbed and the run check is marked invalid" && [ -s $STUB_T/d/INVALID ] && [ "$(calls '^py ')" = 1 ] || no "the run must stop at the disturbed part and be marked"
scene "the disturbed run started again with its tag" clean again
[ $CODE -ne 0 ] && echo "$OUT_TEXT" | grep -q "is marked invalid and is not continued" && [ "$(calls '^py ')" = 1 ] || no "a run marked invalid must not be continued"

scene "Ollama's log is replaced during a part, with an eviction in the log before" rotate
[ $CODE -ne 0 ] && echo "$OUT_TEXT" | grep -q "low could not be checked" && [ -s $STUB_T/d/UNVERIFIED ] && [ ! -e $STUB_T/d/INVALID ] && [ "$(calls '^py ')" = 1 ] || no "a part whose log was replaced must not pass"
scene "that run started again with its tag" clean again
[ $CODE -ne 0 ] && echo "$OUT_TEXT" | grep -q "has a part that could not be checked" && [ "$(calls '^py ')" = 1 ] || no "an unchecked run must not be continued"

scene "Ollama's log gets shorter during a part" shorter
[ $CODE -ne 0 ] && [ -s $STUB_T/d/UNVERIFIED ] && [ "$(calls '^py ')" = 1 ] || no "a part whose log got shorter must not pass"

scene "an agent starts during the last part" agent
[ $CODE -ne 0 ] && echo "$OUT_TEXT" | grep -q "other agent containers are running" || no "the last unload must not happen under an agent"
[ "$(calls 'ollama stop agent-model')" = 0 ] && [ -e $STUB_T/loaded ] && [ "$(calls '^py ')" = 3 ] || no "the agent's model must stay loaded"
rm -rf $STUB_T
echo ok
