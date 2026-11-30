#!/bin/bash
# Run one shard of benchmark cells on this machine, judging, packing and pushing results every few minutes.
# usage: INFERHUB_KEY=... scripts/worker.sh <shard-file> <par> [push-branch]
cd "$(dirname "$0")/.."
which bwrap >/dev/null || (apt-get update -qq && apt-get install -y -qq bubblewrap)
python3 -c "import scipy,networkx,sympy,pandas" 2>/dev/null || pip install -q numpy scipy sympy networkx pandas
mkdir -p runs
case "$1" in *g2[0-9][0-9].txt) export TTC_RPM=14;; esac   # late helper shards run at a lower request rate
python3 -u -m ttc.runner --cells "$1" --par "${2:-6}" >> runs/worker.log 2>&1 &
RUNNER=$!
sync_results() {
  python3 -u -m ttc.judge --par 3 >> runs/judge.log 2>&1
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
