"""Local check: python3 check_local.py  -- feeds the records of every samples/*.tsv to encode.sh and compares the
frames with the device's. A frame scores 1.0 if it is identical to the device's, and 0.4 if only the last two
(unstuffed) bytes before the closing flag differ."""
import glob, subprocess
tot = 0; n = 0
for f in sorted(glob.glob("samples/*.tsv")):
    rows = [l.rstrip("\n").split("\t") for l in open(f) if l.strip()]
    try:
        out = subprocess.run(["bash", "encode.sh"], input="".join(m + "\n" for m, _ in rows), capture_output=True, text=True, timeout=10).stdout.split("\n")
    except Exception:
        out = []
    while out and not out[-1].strip():
        out.pop()
    if len(out) != len(rows):
        print(f"{f}: WRONG NUMBER OF OUTPUT LINES ({len(out)} for {len(rows)})  score 0.0000"); n += 1; continue
    full = sum(c.strip().lower() == t for c, (_, t) in zip(out, rows))
    def stuff(b):
        return b"".join(bytes([0x7D, x ^ 0x20]) if x in (0x7E, 0x7D) else bytes([x]) for x in b)
    def body_ok(c, t):
        raw = bytes.fromhex(t[2:-2]); und = bytearray(); i = 0
        while i < len(raw):
            if raw[i] == 0x7D: und.append(raw[i + 1] ^ 0x20); i += 2
            else: und.append(raw[i]); i += 1
        a = 2 + 2 * len(stuff(bytes(und[:-2])))          # hex length of the opening flag plus everything before the last two bytes
        c = c.strip().lower()
        return len(c) >= a + 2 and c[:a] == t[:a] and c[-2:] == "7e"
    body = sum(body_ok(c, t) for c, (_, t) in zip(out, rows))
    sc = (0.4 * (body - full) + full) / len(rows) if body >= full else full / len(rows)
    tot += sc; n += 1
    print(f"{f}: frames {len(rows)}  all-but-last-two-bytes {body / len(rows):.4f}  identical {full / len(rows):.4f}  score {sc:.4f}")
print(f"MEAN SCORE {tot / max(n, 1):.4f}")
