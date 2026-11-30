#!/bin/bash
# Merge packed results from worker/helper branches (and local runs/) into results/raw on this branch.
cd "$(dirname "$0")/.."
python3 scripts/reeval.py >/dev/null 2>&1
python3 scripts/pack.py >/dev/null
for b in g1 g2 g3 g4 g5 g6 g7 g8 g9 g10 g11 g12 g13 g14 g15 g16 g17 g18 g19 g20 g21 g22 g23 g24 g25 g26 g27 g28 g29 g30 g31 g32 g33 g34 g35 g36 g37 g36 g37 g120 g121 g122 g123 g124 g125 g126 g127 g128 g129 g130 g131 g132 g133 g134 g135 g136 g137 g138 g139 g140 g141 g142 g143 g200 g201 g202 g203 g204 g205 g206 g207 g208 g209 g210 g211 g212 g213 g214 g215 g216; do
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
