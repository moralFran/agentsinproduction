#!/bin/sh
# Experiment 13, part c. Usage: ./replay_tools.sh probe|pilot|mid|full   (each stage is started by hand, in this order)
#   probe  does the model return reasoning next to a tool call? Ten held-out questions through the loop on Qwen4 at
#          the low level and with thinking off, and on Huihui with thinking off (Huihui at low comes with the pilot)
#   pilot  the forced-answer replay (forced_answer_replay.py) at the low level on Huihui and on Glimmer: ten
#          questions, then two histories cut at two steps and the order check of one of them
#   mid    the same files continued to 30 questions, ten cut histories and two order checks; up to 60 questions when
#          30 give fewer than ten histories to cut
#   full   the same, with all 100 questions
# TAG (default c1) names one run; everything goes to the folder replay-tools-$TAG/. A rerun skips finished questions.
# The llama.cpp models run with Ollama's normal settings, as Qwen4 did in part a. Glimmer runs last, with
# OLLAMA_NUM_PARALLEL=$P and the disk cache off, as in part b; ollama_guard.sh puts the settings back at the end.
# After each part Ollama's log is checked: nothing evicted, the right runner, a window of 65,536, and for Glimmer $P
# slots and no new file in the disk cache. A part that fails marks the run INVALID, one that cannot be checked
# UNVERIFIED (see replay_low.sh), and neither run is continued. The log must hold only the model of the part and the
# embedding model, and as many chat requests as the replay made. Then the rows are counted. A pilot whose ten questions
# do not give two histories to cut asks up to ten more. When a stage still has too few, the script goes on to
# the other model, writes INCOMPLETE and ends with an error.
umask 077  # library text and reasoning
cd "$(dirname "$0")" || exit 1
# This unloads every model and may restart Ollama, whoever is using it. ollama.lock covers only this folder.
[ "$OLLAMA_EXCLUSIVE" = yes ] || { echo "This script unloads every model from Ollama and may restart it. Close other programs that use it, then set OLLAMA_EXCLUSIVE=yes."; exit 1; }
# One script at a time may unload models or restart Ollama: hold ollama.lock (see evallock.py) for the whole run.
[ -n "$EVAL_LOCK" ] || { export EVAL_LOCK=1; exec lockf -k -t 0 ollama.lock "./$(basename "$0")" "$@"; }
QWEN=huihui_ai/Qwen4-abliterated:35b-a3b-UD-Q5_K_M
HUIHUI=huihui_ai/Qwen3.8-abliterated
GLIMMER=muse-glimmer-1.5
TAG=${TAG:-c1}
P=2
D=${D:-replay-tools-$TAG}
PY=${PY:-../.venv/bin/python}  # check_replay_tools.sh puts a stand-in here
LOG=~/.ollama/logs/server.log
unset REPLAY_CUT REPLAY_CONTROL REPLAY_MIN_CUTS LIB_KEEP_THINKING LIB_FORCE_KEEP_TOOLS LIB_LIMIT LIB_FORCE_ANSWER LIB_NUM_CTX HELDOUT_QUESTIONS
. ./ollama_guard.sh
# blob MODEL: the file that Ollama's log names when it loads this llama.cpp model
blob() { ollama show "$1" --modelfile | awk '$1 == "FROM" {print $2; exit}'; }
# check NAME RUNNER MODEL: read the part's slice of Ollama's log; false with the reason in SEEN
check() {
  slice=$D/$1.$stamp.ollama.log
  if grep -q 'exceed available memory, evicting' $slice; then SEEN="Ollama evicted a model"; return 1; fi
  asked=$(grep '^chat requests ' $D/$1.$stamp.log | awk '{print $3}'); logged=$(grep -c 'POST *"/api/chat"' $slice)
  [ "$asked" = "$logged" ] || { SEEN="the log has $logged chat requests, the replay made ${asked:-an unknown number}"; return 1; }
  own=$EMBED; [ $2 = mlx ] || own="$EMBED $(blob $3)"
  for file in $(sed -n 's/.*msg="loading model via llama-server" model=\([^ ]*\).*/\1/p' $slice); do
    case " $own " in *" $file "*) ;; *) SEEN="another model was loaded: $file"; return 1;; esac
  done
  strange=$(sed -n 's/.*msg="starting mlx runner subprocess" model=\([^ ]*\).*/\1/p' $slice | grep -vx -e "$3" -e "$3:latest")
  [ -z "$strange" ] || { SEEN="another model was loaded: $strange"; return 1; }
  loads=$(grep -c 'msg="MLX request scheduler"' $slice)
  if [ $2 = mlx ]; then
    [ $loads -gt 0 ] && [ $loads = "$(grep -c "msg=\"MLX request scheduler\" parallel=$P " $slice)" ] || { SEEN="not every load had $P slots"; return 1; }
    kv_clean || return 1
  else
    [ $loads = 0 ] || { SEEN="an MLX model was loaded"; return 1; }
  fi
  w=$(window $3); [ "$w" = 65536 ] || { SEEN="the window is '${w:-unknown}', not 65536"; return 1; }
}
# part NAME RUNNER MODEL THINK QUESTIONS FILE [cut]: one replay command on a newly loaded model, checked and counted
part() {
  free_models
  stamp=$(date +%Y%m%d-%H%M%S)
  touch $D/.load
  pos=$(wc -c < $LOG | tr -d ' ') && ino=$(stat -f %i $LOG) || fail "cannot read Ollama's log"
  echo "$(date) start $1"
  HELDOUT_REPLAY_RESULTS=$D/$6 REPLAY_THINK=$4 REPLAY_STEPS=8 REPLAY_QUESTIONS=$5 $PY -I forced_answer_replay.py $3 $7 > $D/$1.$stamp.log 2>&1
  status=$?
  now=$(stat -f %i $LOG 2>/dev/null); size=$(wc -c < $LOG 2>/dev/null | tr -d ' ')
  if [ "$now" != "$ino" ] || [ -z "$size" ] || [ "$size" -lt "$pos" ] || ! tail -c +$((pos + 1)) $LOG > $D/$1.$stamp.ollama.log; then
    echo "$(date) $1: Ollama's log was replaced, got shorter or could not be read" > $D/UNVERIFIED
    fail "$1 could not be checked and the run $TAG stops: read Ollama's logs for that time, then mark the run invalid or delete $D/UNVERIFIED"
  fi
  if ! grep -q '^chat requests 0$' $D/$1.$stamp.log || grep -q 'POST *"/api/chat"' $D/$1.$stamp.ollama.log; then  # without a model call every question was already done
    if ! check $1 $2 $3; then
      echo "$(date) $1: $SEEN" > $D/INVALID
      fail "$1 was disturbed and the run $TAG is marked invalid ($SEEN): repeat it with a new TAG"
    fi
  fi
  if [ $status -eq 3 ]; then echo "$(date) $1: $(grep '^only ' $D/$1.$stamp.log)" >> $D/INCOMPLETE; return 0; fi
  [ $status -eq 0 ] || fail "see $D/$1.$stamp.log"
  if [ -n "$7" ]; then set -- "$D/${6%.jsonl}.cut.jsonl" $REPLAY_CUT $REPLAY_CONTROL; else [ $5 -gt 0 ] && set -- "$D/$6" $5 || set -- "$D/$6" $ALL; fi
  $PY -I replay_summary.py expect "$@" 2> $D/.expect || fail "rows are missing: $(cat $D/.expect)"
}
# both QUESTIONS: Huihui, then Glimmer; QUESTIONS 0 means all of them
both() {
  part huihui-low llamacpp $HUIHUI low $1 huihui-low.jsonl
  part huihui-low-cut llamacpp $HUIHUI low 0 huihui-low.jsonl cut
  restart_ollama $P
  part glimmer-low mlx $GLIMMER low $1 glimmer-low.jsonl
  part glimmer-low-cut mlx $GLIMMER low 0 glimmer-low.jsonl cut
}
case $1 in probe|pilot|mid|full) ;; *) fail "say which stage: probe, pilot, mid or full";; esac
mkdir -p $D
chmod 700 $D
rm -f $D/INCOMPLETE  # written again by this stage if it is still true
ALL=$(grep -c . heldout-questions.jsonl)
EMBED=$(blob embeddinggemma)
[ -n "$EMBED" ] && [ -n "$(blob $QWEN)" ] && [ -n "$(blob $HUIHUI)" ] || fail "ollama show does not name the model files"
for mark in INVALID UNVERIFIED; do [ ! -e $D/$mark ] || fail "the run $TAG is marked $mark ($(cat $D/$mark)) and is not continued"; done
{ date; echo "stage $1"; ollama --version; grep -o "OLLAMA_NUM_PARALLEL:[0-9]*\|OLLAMA_CONTEXT_LENGTH:[0-9]*\|OLLAMA_KV_CACHE_DISK_SIZE:[^ ]*" $LOG | sort -u; } >> $D/run.txt
./mem_sample.sh $D/mem.csv 15 & SAMPLER=$!
trap restore EXIT
trap 'exit 143' TERM INT HUP  # a stopped run restores too
case $1 in
  probe)
    part qwen4-low llamacpp $QWEN low 10 qwen4-low.jsonl
    part qwen4-off llamacpp $QWEN false 10 qwen4-off.jsonl
    part huihui-off llamacpp $HUIHUI false 10 huihui-off.jsonl;;
  pilot) export REPLAY_CUT=2 REPLAY_CONTROL=1 REPLAY_MIN_CUTS=2; both 10;;
  mid) export REPLAY_CUT=10 REPLAY_CONTROL=2 REPLAY_MIN_CUTS=10; both 30;;
  full) export REPLAY_CUT=10 REPLAY_CONTROL=2; both 0;;
esac
free_models
restore || fail "every part is finished, but Ollama does not have its settings back"
[ ! -e $D/INCOMPLETE ] || fail "$1 is incomplete: $(cat $D/INCOMPLETE)"
echo "$(date) $1 done"
