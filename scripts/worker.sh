#!/bin/bash
# Run one shard of benchmark cells on this machine, judge them, pack and push results.
# usage: INFERHUB_KEY=... scripts/worker.sh <shard-file> <par> [push-branch]
cd "$(dirname "$0")/.."
which bwrap >/dev/null || (apt-get update -qq && apt-get install -y -qq bubblewrap)
python3 -c "import scipy,networkx,sympy,pandas" 2>/dev/null || pip install -q numpy scipy sympy networkx pandas
mkdir -p runs
python3 -u -m ttc.runner --cells "$1" --par "${2:-6}" 2>&1 | tee -a runs/worker.log
python3 -u -m ttc.judge --par 4 2>&1 | tee -a runs/worker.log
python3 scripts/pack.py
if [ -n "$3" ]; then
  git add results/raw && git commit -qm "results: $(basename $1)" && for i in 1 2 3 4; do git push -u origin "HEAD:$3" && break; sleep $((i*5)); done
fi
