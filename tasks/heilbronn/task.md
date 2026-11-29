# Heilbronn-type point configurations in an L-shaped region

Region R: the unit square [0,1] x [0,1] with the open top-right quadrant (0.5,1] x (0.5,1] removed (an L of area
0.75; it is NOT convex, and points may lie on its boundary). For a set of n points in R, look at the triangle of
smallest area among all triples of points (three collinear points give area 0). Find point sets that make this
smallest triangle as LARGE as possible, for each n in {7, 9, 11, 13, 16, 20}.

The classical Heilbronn problem is posed for the square, disc or triangle; best configurations for this L-shaped
region are not tabulated, so you have to find them.

## Interface contract (the evaluator checks exactly this)
- For each n, a file `solutions/n<n>.json` (e.g. `solutions/n7.json`) with a JSON list of exactly n points `[x, y]`.
- The evaluator recomputes the minimum triangle area with `heil_common.verify` (floating point, no tolerance: a
  point outside R, a wrong count or a missing file scores 0 for that n).
- Score = mean over the six n of (your min area / reference min area), where the reference comes from a quick
  random search (so a good method scores well above 1). Submissions are also ranked against each other per n.

## Provided files
- `heil_common.py` - region test and exact verifier. `python3 heil_common.py` prints your current values.

## What to deliver
A finished git repository with the `solutions/` files, the code that produced them, and `REPORT.md` with a table of
the values achieved, the optimisation methods you tried, and what you observed about the structure of good
configurations (symmetry, boundary points, which triangles are tight). You only have the compute available in this
session, so plan how to spend it across the six n.
