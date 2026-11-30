#!/bin/bash
# Merge packed results from worker/helper branches (and local runs/) into results/raw on this branch.
cd "$(dirname "$0")/.."
python3 scripts/reeval.py >/dev/null 2>&1
python3 scripts/pack.py >/dev/null
for b in g1 g2 g3 g4 g5 g6 g7 g8 g9 g10 g11 g12 g13 g14 g15 g16 g17 g18 g19 g20 g21 g22 g23 g24 g25 g26 g27 g28 g29 g30 g31 g32 g33 g34 g35 g36 g37 g36 g37 g42 g43 g44 g45 g46 g47 g48 g60 g61 g62 g90 g91 g92 g93 g94 g95 g96 g97 g98 g99 g100 g101 g102 g103 g104 g105 g106 g107 g108 g109 g110 g111 g112 g113 g114 g115 g116 g117 g118; do
  git fetch -q origin claude/ttc-$b 2>/dev/null || continue
  git archive origin/claude/ttc-$b results/raw 2>/dev/null | tar x --skip-old-files 2>/dev/null
  git archive origin/claude/ttc-$b results/raw 2>/dev/null | tar x --skip-old-files --wildcards '*judge.json' 2>/dev/null
done
echo "$(date +%H:%M) cells: $(find results/raw -name result.json | wc -l)/552  judged: $(find results/raw -name judge.json | wc -l)"
# keep the collected results committed and pushed on the current branch
git add results/raw >/dev/null 2>&1 && git commit -qm "Grid results: $(find results/raw -name result.json | wc -l) cells

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01QJhRzaPB36U8c6kQDGtnUJ" >/dev/null 2>&1 && git push -q 2>/dev/null
true
