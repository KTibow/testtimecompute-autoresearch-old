# Squared-cut linear arrangement of six weighted graphs

Place the n vertices of a weighted graph on a line, one per position 0..n-1. For each of the n-1 gaps between
consecutive positions, the cut of the gap is the total weight of the edges that cross it (one end at or left of the
gap, the other right of it). Find, for each of six given graphs, an ordering that makes

    cost = sum over the n-1 gaps of (cut of the gap)^2

as SMALL as possible. The sum of the cuts alone would be the classical minimum linear arrangement problem and the
largest cut alone the cutwidth; the squared objective sits between the two and has no tabulated results.

The six graphs (720 to 2880 vertices: a grid with chords, a geometric graph, a tree with chords, clusters, a small
world, a three-dimensional mesh) are generated deterministically by `cut_common.instance(name)`; vertex labels are
shuffled, so the construction order is not available.

## Interface contract (the evaluator checks exactly this)
- For each graph, a file `solutions/<name>.json` (names: grid, geo, tree, clusters, ring, mesh3) with a JSON list
  that is a permutation of 0..n-1: entry p is the vertex placed at position p.
- The evaluator recomputes the cost with `cut_common.verify`; a missing file or a list that is not a permutation
  scores 0 for that graph.
- Per-graph score = sqrt(cost of the reference ordering / your cost), where the reference is the breadth-first
  ordering computed by `cut_common.reference` (so the reference scores 1.0 and halving every cut scores 2.0).
  Final score = mean over the six graphs.

## Provided files
- `cut_common.py` - instances, exact cost, reference ordering, verifier. `python3 cut_common.py` prints your
  current score per graph.

## What to deliver
A finished git repository with the `solutions/` files, the code that produced them, and `REPORT.md` with a table of
the costs achieved per graph, the methods you tried and what each gained, and what you observed about the structure
of good orderings. You only have the compute available in this session (60 s per command, one core), so plan how
to spend it across the six graphs.
