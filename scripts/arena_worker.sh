#!/bin/bash
# Run the post-hoc arena tournaments on an idle machine and push the rankings.
# usage: scripts/arena_worker.sh <branch> [games_per_bot=16]
cd "$(dirname "$0")/.."
[ "$(git branch --show-current)" = "$1" ] || git checkout -q -B "$1"
which bwrap >/dev/null || (apt-get update -qq && apt-get install -y -qq bubblewrap)
python3 -c "import scipy" 2>/dev/null || pip install -q numpy scipy sympy networkx pandas
for t in polyharvest alqblitz; do
  python3 -u scripts/arena_elo.py $t "${2:-16}" > arena_$t.log 2>&1
  git add -f results/arena_$t.json arena_$t.log; git commit -qm "arena ranking: $t"; git push -q -u origin "$1" 2>>arena_push_errors.log
done
echo "ARENA DONE"; head -14 arena_polyharvest.log; head -14 arena_alqblitz.log
