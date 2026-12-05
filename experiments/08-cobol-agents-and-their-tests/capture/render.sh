#!/usr/bin/env bash
# Renders the A-v10 (V9, COBOL bank) terminal captures with the channel's VHS look. show_v9.py prints real material
# from the V9 experiment (the ticket's case, the duplicate debit twice in a row, the one-character change, the checks,
# the mutants, the agents' test files and plans, the cost ledger) and runs the agents' tests and the repository's old
# tests live, in a container without network. The command is typed off camera; the clip
# starts with the short command line and its output. Nothing is typed into the output by hand.
# usage: render.sh [name...]   (default: every capture)   OUT=<dir> overrides assets/capturas/A-v10; FORCE=1 re-renders
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"; here="$root/pipeline/vhs/A-v10"
out="${OUT:-$root/assets/capturas/A-v10}"; mkdir -p "$out"
[ $# -gt 0 ] || set -- v10-ticket v10-twice v10-diff v10-tests v10-oldtest v10-checks v10-legacy-prt v10-legacy-eod \
  v10-mutants v10-tally v10-oldcode v10-codextest v10-oldinput v10-plans v10-t4 v10-cost
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
cp "$here/show_v9.py" "$work/"
for n in "$@"; do
  [ -s "$out/$n.mp4" ] && [ -z "${FORCE:-}" ] && continue
  case $n in
    v10-ticket)  sub=ticket;  secs=10; fs=24 ;;
    v10-mutaba)  sub=mutaba;  secs=10; fs=24 ;;
    v10-twice)   sub=twice;   secs=12; fs=24 ;;
    v10-diff)    sub=diff;    secs=9;  fs=23 ;;
    v10-tests)   sub=tests;   secs=10; fs=24 ;;
    v10-oldtest) sub=oldtest; secs=9;  fs=23 ;;
    v10-checks)     sub=checks;     secs=9;  fs=23 ;;
    v10-legacy-prt) sub=legacy-prt; secs=10; fs=21 ;;
    v10-legacy-eod) sub=legacy-eod; secs=10; fs=22 ;;
    v10-mutants)    sub=mutants;    secs=12; fs=20 ;;
    v10-tally)      sub=tally;      secs=12; fs=22 ;;
    v10-oldcode)    sub=oldcode;    secs=10; fs=23 ;;
    v10-codextest)  sub=codextest;  secs=11; fs=22 ;;
    v10-oldinput)   sub=oldinput;   secs=10; fs=22 ;;
    v10-plans)      sub=plans;      secs=10; fs=21 ;;
    v10-t4)         sub=t4;         secs=12; fs=21 ;;
    v10-cost)       sub=cost;       secs=9;  fs=23 ;;
    *) echo "unknown capture $n"; exit 1 ;;
  esac
  wait_line=""
  case $sub in tests) wait_line='Wait+Screen@120s /duplicate-reversal/' ;; oldtest) wait_line='Wait+Screen@120s /reject-codes/' ;; t4) wait_line='Wait+Screen@180s /conversion-truncates/' ;; esac
  cat > "$work/$n.tape" <<TAPE
Source theme.tape
Set FontSize $fs
Output out.mp4
Hide
Type \`cd $work && export PROMPT='%F{green}❯%f ' && export V9_EXP='$root/experimento-a-youtube/experimentos/v09-cobol' && alias show='python3 show_v9.py' && clear\`
Enter
Sleep 300ms
Show
Type \`show $sub\`
Sleep 400ms
Enter
${wait_line}
Sleep ${secs}s
TAPE
  "$root/pipeline/scripts/vhs_record.sh" "$work/$n.tape" "$out/$n.mp4"
done
