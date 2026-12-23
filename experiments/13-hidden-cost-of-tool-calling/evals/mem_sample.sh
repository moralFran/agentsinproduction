#!/bin/sh
# mem_sample.sh OUT.csv [SECONDS]: memory of the machine and of each of Ollama's model processes, one line per
# interval (default 15 s) until it is stopped. A process's footprint is what macOS charges it, GPU memory
# included; its resident size leaves most of that out. `models` lists every model process on its own:
# pid:name=footprint GB, so growth can be put down to one model.
# GB in this file's output means 2^30 bytes.
out=$1; every=${2:-15}; page=$(sysctl -n hw.pagesize)
[ -n "$out" ] || { echo "usage: mem_sample.sh OUT.csv [SECONDS]"; exit 2; }
[ -s "$out" ] || echo "epoch,free_pct,swap_used_mb,wired_gb,docker_vm_rss_gb,ollama_ps,models" > "$out"
while :; do
  free=$(memory_pressure | awk -F': ' '/free percentage/ {print $2}' | tr -d '%')
  swap=$(sysctl -n vm.swapusage | awk '{print $6}' | tr -d 'M')
  wired=$(vm_stat | awk -v p="$page" '/wired down/ {printf "%.1f", $4*p/2^30}')
  models=""
  for pid in $(pgrep -f 'ollama runner|llama-server'); do
    name=$(ps -o command= -p "$pid" | sed -n 's/.*--model \([^ ]*\).*/\1/p' | sed 's|.*/||' | cut -c1-24)
    b=$(footprint -f bytes "$pid" 2>/dev/null | sed -n 's/.*Footprint: \([0-9]*\) B.*/\1/p')
    models="$models$pid:$name=$(echo "${b:-0}" | awk '{printf "%.2f", $1/2^30}') "
  done
  vm=$(ps -A -o rss=,comm= | awk '/Virtualization.VirtualMachine/ {v+=$1} END {printf "%.1f", v/2^20}')
  sizes=$(ollama ps | awk 'NR > 1 {printf "%s=%s%s ", $1, $3, $4}')
  echo "$(date +%s),$free,$swap,$wired,$vm,$sizes,$models" >> "$out"
  sleep "$every"
done
