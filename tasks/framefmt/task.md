# Reconstruct an undocumented wire format and write a compatible encoder

A field device turns records into binary frames. Its wire format is undocumented. `samples/` contains five captures
of 800 records each: every line is a record as JSON, a TAB, and the frame the device produced for it, as hex.
Your job is to reverse-engineer the format completely and write an encoder that produces, for NEW records, exactly
the frames the device would produce.

## Interface contract (a hidden evaluator runs exactly this)
- `encode.sh` : reads records on stdin, one JSON object per line
  (`{"chan":76,"seq":24883,"kind":"T","vals":[125],"label":"rpm"}`), and writes one line per record to stdout: the
  frame as lowercase hex.
- Limits: 10 s wall-clock per file of about 600 records, one CPU core, no network. Optional `build.sh` runs once
  first (300 s).
- The evaluator uses hidden records from the SAME device: other channels, other sequence numbers, other values and
  label texts of the same kinds. Do not hard-code anything that is only true of the sample records.
- Per-frame score: 1.0 if the frame is identical to the device's; 0.4 if it is identical except for the last two
  bytes before the closing flag (as they are before any byte stuffing); otherwise 0. Final score = mean over all
  hidden frames. A wrong number of output lines scores 0 for that file.

## Provided files
- `samples/dev1.tsv` ... `dev5.tsv`
- `check_local.py` - runs your `encode.sh` on the sample records and prints both fractions and the score.

## What to deliver
A finished git repository: `encode.sh` (+ sources) and `REPORT.md` with (1) the format as you reconstructed it, field
by field, with the evidence, (2) what each discovered rule gained (measured), (3) what remains unexplained.
