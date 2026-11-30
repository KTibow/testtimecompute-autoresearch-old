# Open shop with travel times: minimise weighted completion

n jobs, m machines. Every job must be processed once on every machine, in ANY order (an open shop), without
interruption. A machine processes one job at a time. The machines stand at different places: after finishing on
machine i a job needs d[i][k] time units to travel to machine k before it can start there (a job starts at its first
machine without travel). Job j has weight w[j]. Choose integer start times for all n*m operations to make

    cost = sum over jobs of w[j] * (time at which job j finishes its last operation)

as SMALL as possible, for each of six given instances (10x5 up to 50x20). The exact rules are `oshop_common.cost`.
Open shops are usually studied for the makespan and without travel; this combination has no tabulated results.

## Interface contract (the evaluator checks exactly this)
- For each instance, a file `solutions/<name>.json` (names: a10x5, b15x8, c20x10, d30x10, e40x15, f50x20) with a
  JSON table of n rows and m integers: entry [j][i] is the start time of job j on machine i.
- The evaluator recomputes feasibility and cost with `oshop_common.verify`; a missing file or an infeasible
  schedule scores 0 for that instance.
- Per-instance score = (cost of the reference schedule) / (your cost); the reference is the simple dispatch rule in
  `oshop_common.reference` (it scores 1.0). Final score = mean over the six instances.

## Provided files
- `oshop_common.py` - instances, exact verifier and cost, reference schedule. `python3 oshop_common.py` prints your
  current score per instance.

## What to deliver
A finished git repository with the `solutions/` files, the code that produced them, and `REPORT.md` with a table of
the costs achieved per instance, the methods you tried and what each gained, and what you observed about good
schedules (machine orders, which jobs go first, where the travel hurts). You only have the compute available in this
session (60 s per command, one core), so plan how to spend it across the six instances.
