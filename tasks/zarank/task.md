# Weighted Zarankiewicz problem: heavy rectangle-free 0/1 matrices

For an m x n grid with a positive integer weight on every cell, select a set of cells such that no four selected
cells form an axis-parallel rectangle (i.e. the 0/1 matrix has no all-ones 2 x 2 submatrix; equivalently the
bipartite graph rows-columns has no 4-cycle). Maximise the total weight of the selected cells.

With all weights equal this is the classical Zarankiewicz problem z(m,n;2,2), where finite-geometry constructions
are optimal for special sizes. Here the weights are irregular (values 1..9, skewed towards small values; get them
from `zar_common.weights(name)`), so the classical extremal matrices are only a starting point.

Instances: Z12 (12x12), Z16 (16x16), Z20 (20x20), Z25 (25x25), Z24x36 (24x36), Z40 (40x40).

## Interface contract (the evaluator checks exactly this)
- For each instance, a file `solutions/<name>.json` with a JSON list of selected cells `[row, col]` (0-based).
- The evaluator verifies exactly with `zar_common.verify`: a rectangle, duplicate, out-of-range cell or a missing
  file scores 0 for that instance.
- Score = mean over the six instances of (your weight / reference weight), where the reference is a simple greedy
  (so a good method scores above 1). Submissions are also ranked against each other per instance.

## Provided files
- `zar_common.py` - weights and exact verifier. `python3 zar_common.py` prints your current totals.

## What to deliver
A finished git repository with the `solutions/` files, the code that produced them, and `REPORT.md` with a table of
the totals achieved, the methods you tried (constructions, greedy variants, local search, exact methods on the
small instances, bounds) and what you learned. You only have the compute available in this session.
