#!/bin/bash
# Merge packed results of the pre-registered swarm waves (worker branches claude/ttc-g<first>..g<last>, and local runs/) into results/raw.
# usage: scripts/collect_wave.sh [first=300] [last=315]
cd "$(dirname "$0")/.."
python3 scripts/pack.py >/dev/null
for n in $(seq "${1:-300}" "${2:-315}"); do
  git fetch -q origin claude/ttc-g$n 2>/dev/null || { echo "g$n: no branch"; continue; }
  git archive origin/claude/ttc-g$n results/raw 2>/dev/null | tar x --skip-old-files 2>/dev/null
  echo "g$n: $(git ls-tree -r --name-only origin/claude/ttc-g$n results/raw | grep -c 'result.json') cells on branch (of $(wc -l < shards/g$n.txt)), last push $(git log -1 --format=%cr origin/claude/ttc-g$n)"
done
python3 scripts/swarm_wave.py
