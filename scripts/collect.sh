#!/bin/bash
# Merge packed results from worker/helper branches (and local runs/) into results/raw on this branch.
cd "$(dirname "$0")/.."
python3 scripts/pack.py >/dev/null
for b in w1 w2 w3 w4 w5 w6 w7 h0 h1 h2 h3 h4 h5 h6 h7; do
  git fetch -q origin claude/ttc-$b 2>/dev/null || continue
  git archive origin/claude/ttc-$b results/raw 2>/dev/null | tar x --skip-old-files 2>/dev/null
  git archive origin/claude/ttc-$b results/raw 2>/dev/null | tar x --skip-old-files --wildcards '*judge.json' 2>/dev/null
done
echo "$(date +%H:%M) cells: $(find results/raw -name result.json | wc -l)/456  judged: $(find results/raw -name judge.json | wc -l)"
