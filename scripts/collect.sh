#!/bin/bash
# Merge packed results from worker branches (and local runs/) into results/raw on this branch.
cd "$(dirname "$0")/.."
python3 scripts/pack.py
for i in 1 2 3 4 5 6 7 8 9; do
  git fetch -q origin claude/ttc-w$i 2>/dev/null || continue
  git archive origin/claude/ttc-w$i results/raw 2>/dev/null | tar x --skip-old-files 2>/dev/null
  # judge.json may arrive after result.json: always refresh small json files
  git archive origin/claude/ttc-w$i results/raw 2>/dev/null | tar x --wildcards '*.json' 2>/dev/null
done
echo "cells: $(find results/raw -name result.json | wc -l)  judged: $(find results/raw -name judge.json | wc -l)"
