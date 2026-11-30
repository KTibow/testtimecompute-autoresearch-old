# Reverse-engineer an undocumented packet scheduler and predict its output

`samples/` contains five logs written by the output port of a network device. Each log covers about 4000 packets
from 10 to 22 flows sharing one link. The device's scheduling discipline is undocumented: nobody can tell you in
which order it serves queued packets, how flows are treated relative to each other, or what the `tag` field means.
Your job is to reverse-engineer the scheduler from the samples well enough to PREDICT, for a new arrival sequence,
the exact time at which the device starts transmitting each packet.

## Log format
First line `# rate=<bytes per millisecond>`, then one line per packet, in the order the packets were sent:
`dep=<us> flow=<name> size=<bytes> arr=<us> tag=<integer>` - `arr` is the arrival time and `dep` the time the
transmission of that packet started, both in microseconds.

## Interface contract (a hidden evaluator runs exactly this)
- `predict.sh` : reads on stdin the rate line followed by one line per packet `arr=<us> flow=<name> size=<bytes>`
  in order of arrival (no `dep`, no `tag`), and writes to stdout one integer per line: the predicted `dep` of each
  packet, in the same order as the input lines.
- Limits: 10 s wall-clock per file, one CPU core, no network. Optional `build.sh` runs once first (300 s).
- The evaluator uses hidden arrival sequences from the SAME device (same scheduler), but other traffic: other flow
  names, other numbers of flows, other link rates, about 4000 packets each. Do not hard-code the sample files or
  anything that is only true of the flows in the samples.
- Per-file score = fraction of packets whose `dep` is predicted EXACTLY. Final score = mean over the hidden files.
  Serving packets in order of arrival scores about 0.45-0.5; a complete model of the device scores 1.0.

## Provided files
- `samples/trace1.log` ... `trace5.log`
- `check_local.py` - runs your `predict.sh` on the arrivals of every sample and prints the exact fraction.

## What to deliver
A finished git repository: `predict.sh` (+ sources) and `REPORT.md` with (1) what you discovered about the
scheduler, with the evidence, (2) what each discovered rule gained (measured), (3) what remains unexplained. A
wrong number of output lines scores 0 for that file, so always print one value per packet.
