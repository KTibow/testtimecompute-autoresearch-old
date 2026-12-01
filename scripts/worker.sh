#!/bin/bash
# Run one shard of benchmark cells on this machine, judging, packing and pushing results every few minutes.
# usage: INFERHUB_KEY=... scripts/worker.sh <shard-file> <par> [push-branch]
cd "$(dirname "$0")/.."
which bwrap >/dev/null || (apt-get update -qq && apt-get install -y -qq bubblewrap)
python3 -c "import scipy,networkx,sympy,pandas" 2>/dev/null || pip install -q numpy scipy sympy networkx pandas
mkdir -p runs
export TTC_SHARD=$(basename "$1" .txt)
# A machine restart kills this script. Keep what is needed to start it again exactly as it was (scripts/wait_and_push.sh does
# that), and the time of the first start so the request-rate ramp does not begin again. Only the placeholder key is written.
[ -f runs/t0 ] || date +%s > runs/t0
export TTC_T0=$(cat runs/t0)
if [ "$INFERHUB_KEY" = proxy-injected ]; then
  echo "INFERHUB_KEY=proxy-injected TTC_RPM='$TTC_RPM' TTC_RPM_RAMP='$TTC_RPM_RAMP' TTC_USD_PER_HOUR='$TTC_USD_PER_HOUR' TTC_RESTORE='$TTC_RESTORE' TTC_JUDGE='$TTC_JUDGE' nohup setsid bash scripts/worker.sh '$1' '${2:-6}' '$3' >> runs_worker.out 2>&1 &" > runs/worker.cmd
fi
# A checkout made with a blob size limit leaves large files out (seen: the logpress samples were absent, so agents got a
# task without data). Restore every missing file the runs need, record the outcome on the branch, and stop if one stays missing.
RESTORED=0
for f in $(git ls-files tasks ttc scripts); do
  [ -e "$f" ] && continue
  mkdir -p "$(dirname "$f")"; if git show "HEAD:$f" > "$f" 2>>runs/worker.log; then RESTORED=$((RESTORED+1)); else rm -f "$f"; fi
done
MISSING=$(for f in $(git ls-files tasks ttc scripts); do [ -e "$f" ] || echo "$f"; done | wc -l)
mkdir -p results/raw/_workers
echo $(( $(cat runs/starts 2>/dev/null || echo 0) + 1 )) > runs/starts.new
echo "$(basename "$1" .txt) started $(date -u +%FT%TZ) starts=$(( $(cat runs/starts 2>/dev/null || echo 0) + 1 )) head=$(git rev-parse --short HEAD) par=${2:-6} rpm=${TTC_RPM:-default} ramp=${TTC_RPM_RAMP:-none} usd_per_hour=${TTC_USD_PER_HOUR:-none} restore=${TTC_RESTORE:-no} task_files_restored=$RESTORED task_files_missing=$MISSING logpress_samples=$(ls tasks/logpress/public/samples 2>/dev/null | wc -l)" > "results/raw/_workers/$(basename "$1" .txt).txt"
if [ -n "$3" ]; then
  git add "results/raw/_workers/$(basename "$1" .txt).txt" >/dev/null 2>&1; git commit -qm "worker start: $(basename "$1")" >/dev/null 2>&1
  for i in 1 2 3 4; do git push -q -u origin "HEAD:$3" 2>>runs/worker.log && break; sleep $((i*5)); done
fi
mv runs/starts.new runs/starts
if [ "$MISSING" != 0 ]; then echo "[worker] ERROR: $MISSING task files missing from the checkout; not starting"; exit 1; fi
case "$1" in *g2[0-9][0-9].txt) export TTC_RPM=14;; esac   # late helper shards run at a lower request rate
# runs cut short by the balance outage of 1 Dec are put back from their packed checkpoints before the runner starts
[ -n "$TTC_RESTORE" ] && [ ! -f runs/restored ] && python3 scripts/restore_runs.py "$1" >> runs/worker.log 2>&1 && touch runs/restored
python3 -u -m ttc.runner --cells "$1" --par "${2:-6}" >> runs/worker.log 2>&1 &
RUNNER=$!
sync_results() {
  [ -n "$TTC_JUDGE" ] && python3 -u -m ttc.judge --par 3 >> runs/judge.log 2>&1      # the blind judge is not an outcome of the budget-free wave and costs money: off unless asked for
  python3 scripts/pack.py >> runs/worker.log 2>&1
  if [ -n "$3" ]; then
    git add results/raw >/dev/null 2>&1
    git commit -qm "results: $(basename $1) $(ls results/raw/*/ 2>/dev/null | grep -c __s)" >/dev/null 2>&1
    for i in 1 2 3 4; do git push -q -u origin "HEAD:$3" 2>>runs/worker.log && break; sleep $((i*5)); done
  fi
}
while kill -0 $RUNNER 2>/dev/null; do
  sleep 420
  sync_results "$@"
  echo "[worker] $(date +%H:%M) done=$(grep -c 'score=' runs/worker.log) of $(wc -l < $1)"
done
sync_results "$@"; sync_results "$@"
echo "[worker] FINISHED done=$(grep -c 'score=' runs/worker.log) of $(wc -l < $1)"
