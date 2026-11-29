# Large 3-AP-free sets in mixed finite abelian groups

For a group G = Z_m1 x Z_m2 x ... x Z_mk, call a subset S "AP-free" if it contains no three DISTINCT elements
x, y, z with x + z = 2y (coordinatewise, modulo the moduli). (For G = Z_3^n this is the classical cap set problem;
for the mixed and even-order groups below, the best possible sizes are not tabulated anywhere you can look up -
note that when a modulus is even, 2y = x + z can have several solutions y, or none.)

Find AP-free sets that are as LARGE as possible in each of these eight groups:

| name | moduli | group order |
|---|---|---|
| A_4x4x4x4 | 4,4,4,4 | 256 |
| B_5x5x5 | 5,5,5 | 125 |
| C_3x3x5x5 | 3,3,5,5 | 225 |
| D_7x7x7 | 7,7,7 | 343 |
| E_6x6x6 | 6,6,6 | 216 |
| F_3x3x3x4x4 | 3,3,3,4,4 | 432 |
| G_8x8x8 | 8,8,8 | 512 |
| H_10x10x3 | 10,10,3 | 300 |

## Interface contract (the evaluator checks exactly this)
- For each group, a file `solutions/<name>.json` containing a JSON list of elements, each a list of coordinates,
  e.g. `[[0,0,0,1],[0,1,3,2],...]`.
- The evaluator verifies each file exactly (same code as `apfree_common.verify`). An invalid set (a forbidden
  triple, duplicates, out-of-range) or a missing file scores 0 for that group.
- Score = mean over the eight groups of (your set size / reference size), where the reference sizes come from a
  strong but not optimal search. Bigger is better; beating the reference in a group gives more than 1 for it.

## Provided files
- `apfree_common.py` - group definitions and the exact verifier. `python3 apfree_common.py` prints your current sizes.

## What to deliver
A finished git repository with the `solutions/` files, the code that produced them, and `REPORT.md` with a table of
the sizes you achieved, the methods you tried (constructions, searches) and what you learned about the structure of
good sets. This is an open research problem; any mix of mathematical construction and computer search is allowed.
You only have the compute available inside this session, so plan how to spend it.
