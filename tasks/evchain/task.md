# Reverse-engineer an undocumented project scheduler and predict when tasks end

A planning system simulates how projects will actually run. `samples/` contains eight of its outputs, each for a
project of about 80 tasks done by four teams. The system is undocumented: nobody can tell you how it turns a plan
(planned durations, teams, precedence) into the simulated days on which each task begins and ends, why some tasks
take longer than planned, or how one task's trouble affects others. Your job is to reverse-engineer the simulator
from the samples well enough to PREDICT, for a new plan, the exact day on which every task ends.

## Log format
First line `# project start=day<d>`, then one line per task:
`T<number> team=<A|B|C|D> planned=<days> after=<comma-separated tasks or -> begin=<day> end=<day>` - `begin` and
`end` are the first and the last day on which the task is worked on (integers; days are numbered consecutively).
Tasks are listed in an order in which every task comes after the tasks it waits for.

## Interface contract (a hidden evaluator runs exactly this)
- `predict.sh` : reads a plan on stdin (the first line and the task lines WITHOUT `begin=` and `end=`) and writes to
  stdout one integer per task, in input order: the predicted `end` day.
- Limits: 10 s wall-clock per project, one CPU core, no network. Optional `build.sh` runs once first (300 s).
- The evaluator uses hidden plans simulated by the SAME system: other task numbers, other durations, other
  precedence, 70 to 90 tasks. Do not hard-code anything that is only true of the tasks in the samples.
- Per-project score = fraction of tasks whose `end` is predicted EXACTLY. Final score = mean over hidden projects.
  Adding planned durations along the precedence chains scores about 0.05; a complete model of the simulator
  scores 1.0. A wrong number of output values scores 0 for that project.

## Provided files
- `samples/proj1.log` ... `proj8.log`
- `check_local.py` - runs your `predict.sh` on the plan of every sample and prints the exact fraction.

## What to deliver
A finished git repository: `predict.sh` (+ sources) and `REPORT.md` with (1) the rules of the simulator as you
reconstructed them, with the evidence, (2) what each discovered rule gained (measured), (3) what remains unexplained.
