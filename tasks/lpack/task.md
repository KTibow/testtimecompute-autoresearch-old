# Selection-packing of unequal circles in an L-shaped container

You are given a list of circles (radii) and an L-shaped container: the rectangle [0,W] x [0,H] with the top-right
notch (W-cw, W] x (H-ch, H] removed. Choose ANY SUBSET of the circles and place them inside the container without
overlap. A placed circle of radius r is worth r^2.5 (note: not its area - large circles are worth disproportionately
more, but they are harder to fit). Instance score = (sum of r^2.5 over placed circles) / (container area).
Any invalid output (overlap, circle outside the container or intruding into the notch, duplicate index, malformed
JSON, timeout) scores 0 for that instance.

There are typically far more circles than fit, so the problem is both WHICH circles and WHERE.

## Interface contract (a hidden evaluator runs exactly this)
- `run.sh` in the repository root: reads one instance as JSON on stdin
  `{"W":..,"H":..,"cw":..,"ch":..,"radii":[r0,r1,...]}` and writes JSON to stdout
  `{"placements": [[index, x, y], ...]}` (index into `radii`, centre coordinates).
- Hard limit: 2 seconds wall-clock per instance on one CPU core (including interpreter start-up). Leave a margin.
- Optional `build.sh` is run once before evaluation (e.g. to compile); it has 300 s.
- The evaluator uses hidden instances drawn from the SAME generator as `lpack_common.gen_instance` (other seeds):
  25-60 circles, three radius distributions (uniform, bimodal, power-law). Final score = mean over hidden instances.

## Provided files
- `lpack_common.py` - instance generator and the exact validator/scorer used by the evaluator.
- `score_local.py` - runs your `run.sh` on public seeds: `python3 score_local.py 6 2`.

## What to deliver
A finished git repository: working `run.sh` (+ sources), and `REPORT.md` describing the approach, the alternatives
you tried, and measured local scores. This is an open research problem: there is no known optimal method; a simple
greedy placement gets a low score and there is a lot of headroom. Higher mean score is better.
