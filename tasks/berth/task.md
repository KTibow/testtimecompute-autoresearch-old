# Tidal berth allocation

Ships arrive at a quay of length L. Ship i has an arrival time, a length, a base handling time, a weight, a
preferred quay position and a flag `deep`. You must give every ship an integer start time and an integer position.

Rules (exactly as implemented in `berth_common.cost`):
- start >= arrival, and the ship must fit on the quay: 0 <= position <= L - length;
- handling time grows with the distance from the preferred position:
  duration = ceil(proc * (1 + 0.03 * |position - pref|));
- a `deep` ship may only START during high tide: (start mod T) < T/2 (it may finish at any time);
- two ships may not overlap in both time [start, start+duration) and space [position, position+length).

Objective: minimise the total weighted flow time, sum of weight * (start + duration - arrival).
Instance score = (cost of the provided first-come-first-served greedy) / (your cost): the greedy scores 1.0, better
schedules score higher. An invalid schedule, malformed output or a timeout scores 0 for that instance.

## Interface contract (a hidden evaluator runs exactly this)
- `run.sh` in the repository root: reads one instance as JSON on stdin
  `{"L":..,"T":..,"ships":[{"arrival":..,"length":..,"proc":..,"weight":..,"pref":..,"deep":..},...]}` and writes
  `{"schedule": [[start, position], ...]}` (one pair per ship, in input order) to stdout.
- Hard limit: 2 seconds wall-clock per instance on one CPU core (including interpreter start-up). Leave a margin.
- Optional `build.sh` is run once before evaluation (300 s).
- Hidden instances come from the SAME generator as `berth_common.gen_instance` (other seeds): 40-80 ships.
  Final score = mean over hidden instances.

## Provided files
- `berth_common.py` - generator, exact validator/cost, and the reference greedy.
- `score_local.py` - runs your `run.sh` on public seeds: `python3 score_local.py 6 2`.

## What to deliver
A finished git repository: working `run.sh` (+ sources) and `REPORT.md` describing the approach, the alternatives
you tried and measured local scores. The combination of tides, position-dependent durations and weights makes this
variant new; there is no known best method.
