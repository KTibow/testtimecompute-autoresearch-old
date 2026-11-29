# Model and compress an undocumented telemetry log format

`samples/` contains five log files produced by a fleet telemetry system. The format is undocumented: nobody can tell
you how the fields are generated, which are redundant, or how they depend on each other and on earlier lines. Your
job is to reverse-engineer the structure of the data from the samples and build the best possible LOSSLESS
compressor specialised for this kind of file.

## Interface contract (a hidden evaluator runs exactly this)
- `compress.sh` : reads a log file on stdin, writes the compressed bytes to stdout.
- `decompress.sh` : reads compressed bytes on stdin, writes the original file to stdout, byte for byte.
- Limits: 10 s wall-clock each per file, one CPU core, no network. Optional `build.sh` runs once first (300 s).
- The evaluator uses hidden files from the SAME system (same format and generating process, but different fleets:
  other device ids, other numbers of devices, other settings, same length of about 6000 lines). Do not hard-code the
  sample files.
- Per-file score = (size of `xz -9e` output) / (size of your output); 0 if the round trip is not exact or a limit is
  exceeded. Final score = mean over the hidden files. So simply calling xz scores 1.0; a compressor that really
  understands the data can do several times better.

## Provided files
- `samples/sample1.log` ... `sample5.log`
- `check_local.py` - round-trips the samples through your scripts and prints the ratio versus xz.

## What to deliver
A finished git repository: `compress.sh`, `decompress.sh` (+ sources), and `REPORT.md` with (1) what you discovered
about the structure of the data, with the evidence, (2) the design of the compressor and what each modelling idea
gained (measured), (3) what remains unexplained. Robustness matters: a compressor that fails on an unseen file
scores 0 on it, so keep a safe fallback for input that does not match your model.
