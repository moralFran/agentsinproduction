# Shared by history_blocks.sh and replay_tools.sh (read with "."): unload models only when Ollama is free, restart it
# with other settings and put them back. The script that reads it sets D (its folder), P (slots) and SAMPLER.
KV=$(launchctl getenv OLLAMA_KV_CACHE_DIR)  # where Ollama is told to keep the disk cache; empty means its default
KV=${KV:-~/Library/Caches/ollama/kv-v1}
TRIES=${TRIES:-60}  # how often, two seconds apart, a started Ollama is asked whether it answers
fail() { echo "$(date) FAILED: $1"; exit 1; }
# Stop unless Ollama is this script's alone: no agent container and no eval that it did not start.
alone() {
  names=$(docker ps --format '{{.Names}}') || fail "docker ps failed, cannot tell whether an agent is running"
  others=$(echo "$names" | grep -v -e '^llm-agent-proxy-1$' -e '^llm-agent-recorder-1$' | grep 'agent')
  [ -z "$others" ] || fail "other agent containers are running: $others"
  busy=$(pgrep -fl 'eval_[a-z_]*\.py|bench/bench\.py|ctx_probe\.py|forced_answer_replay\.py|history_replay\.py|glimmer\.sh|concurrency\.sh|sweep\.sh')
  [ -z "$busy" ] || fail "another eval is using Ollama: $busy"
}
# Unload every model. Never when an agent is running: a model loaded now could be the agent's.
free_models() {
  alone
  loaded=$(ollama ps) || fail "ollama ps failed, cannot tell which models are loaded"
  for other in $(echo "$loaded" | awk 'NR > 1 {print $1}'); do ollama stop "$other" || fail "could not unload $other"; done
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    left=$(ollama ps | awk 'NR > 1 {print $1}' | tr '\n' ' ') || fail "ollama ps failed after the unload"
    [ -n "$left" ] || return 0
    sleep 1
  done
  fail "still loaded after the unload: $left"
}
ORIG=$(launchctl getenv OLLAMA_NUM_PARALLEL)  # empty when the variable is not set
ORIG_DISK=$(launchctl getenv OLLAMA_KV_CACHE_DISK_SIZE)
CHANGED=0  # 1 from the moment this script stops Ollama to start it with its own value
# put VARIABLE VALUE: set it for programs started from now on; an empty value unsets it
put() { if [ -n "$2" ]; then launchctl setenv $1 "$2"; else launchctl unsetenv $1; fi; }
# bounce SLOTS DISKSIZE: stop Ollama, set or unset the two variables, start Ollama. Sets GOT to what the new server logged.
bounce() {
  pkill -x Ollama  # the app ignores an AppleScript quit; SIGTERM stops it and its server
  for _ in $(seq 30); do pgrep -i -x ollama > /dev/null || break; sleep 1; done
  if pgrep -i -x ollama > /dev/null; then GOT="ollama did not stop"; return 1; fi
  put OLLAMA_NUM_PARALLEL "$1"; put OLLAMA_KV_CACHE_DISK_SIZE "$2"
  since=$(date +%Y-%m-%dT%H:%M:%S)
  open -a Ollama
  up=0
  for _ in $(seq $TRIES); do curl -sf http://127.0.0.1:11434/api/version > /dev/null && { up=1; break; }; sleep 2; done
  if [ $up -eq 0 ]; then GOT="ollama did not answer after the start"; return 1; fi
  sleep 3
  # Only what the new server logged counts. Ollama begins a new log at each start, but a start that fails
  # leaves the old log, with the settings of the server before.
  new=$(awk -v t="time=$since" 'substr($0, 1, 5) == "time=" && substr($0, 1, 24) >= t' ~/.ollama/logs/server.log)
  GOT="$(echo "$new" | grep -o 'OLLAMA_NUM_PARALLEL:[0-9]*' | tail -1) $(echo "$new" | grep -o 'OLLAMA_CONTEXT_LENGTH:[0-9]*' | tail -1) $(echo "$new" | grep -o 'OLLAMA_KV_CACHE_DISK_SIZE:[^ ]*' | tail -1)"
  [ "$GOT" = "OLLAMA_NUM_PARALLEL:${1:-0} OLLAMA_CONTEXT_LENGTH:131072 OLLAMA_KV_CACHE_DISK_SIZE:$2" ]
}
restart_ollama() {
  alone
  # Ollama keeps five old logs and begins a new one at each start: keep the one this restart closes
  [ -e $D/ollama-server-before-restart.log ] || cp ~/.ollama/logs/server.log $D/ollama-server-before-restart.log
  CHANGED=1
  bounce "$1" 0 || fail "ollama did not restart with OLLAMA_NUM_PARALLEL=$1: $GOT"
  echo "$(date) ollama restarted: $GOT"
}
# On every exit: put back what this script changed, and nothing else. False when Ollama was not restored.
restore() {
  trap - EXIT
  kill $SAMPLER 2>/dev/null
  [ $CHANGED -eq 1 ] || return 0  # Ollama was never restarted by this script: its settings are not this script's to touch
  put OLLAMA_NUM_PARALLEL "$ORIG"; put OLLAMA_KV_CACHE_DISK_SIZE "$ORIG_DISK"
  # Ollama restarts only when it is known to be free: a failed docker ps counts as an agent running
  if names=$(docker ps --format '{{.Names}}'); then
    others=$(echo "$names" | grep -v -e '^llm-agent-proxy-1$' -e '^llm-agent-recorder-1$' | grep 'agent')
  else
    others="docker ps failed, cannot tell"
  fi
  if [ -n "$others" ]; then
    echo "$(date) NOT RESTORED: an agent container is running ($others) and Ollama still serves with OLLAMA_NUM_PARALLEL=$P and no disk cache. The variables are back to '${ORIG:-unset}' and '${ORIG_DISK:-unset}': restart Ollama when it is free."
    return 1
  fi
  if bounce "$ORIG" "$ORIG_DISK"; then echo "$(date) ollama restored: $GOT"; else echo "$(date) NOT RESTORED: $GOT. Wanted OLLAMA_NUM_PARALLEL=${ORIG:-0}: restart Ollama by hand."; return 1; fi
}
# kv_clean: false, with the reason in SEEN, when Ollama wrote to its disk cache since $D/.load or that cannot be told
kv_clean() {
  written=  # no folder: nothing was ever written. A folder that cannot be searched is not "nothing written"
  if [ -e "$KV" ]; then written=$(find "$KV" -name '*.kv' -newer $D/.load 2>/dev/null) || { SEEN="could not search Ollama's disk cache in $KV"; return 1; }; fi
  if [ -n "$written" ]; then SEEN="Ollama wrote to its disk cache since the load: $written"; return 1; fi
}
# window MODEL: the window of the loaded model as ollama ps lists it; empty when it is not loaded or not all on one processor
window() { ollama ps | awk -v m="$1" '$1 == m || $1 == m ":latest" { for (i = 2; i < NF; i++) if ($i == "GPU" || $i == "CPU") print $(i + 1) }'; }
