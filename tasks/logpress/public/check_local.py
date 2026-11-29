"""Local check: python3 check_local.py  -- round-trips every samples/*.log through compress.sh / decompress.sh
and prints the size ratio versus `xz -9e` (the evaluator's baseline). Ratio > 1 means you beat xz."""
import glob, lzma, subprocess, sys, time
tot = 0; n = 0
for f in sorted(glob.glob("samples/*.log")):
    raw = open(f, "rb").read()
    base = len(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME))
    try:
        t = time.time(); c = subprocess.run(["bash", "compress.sh"], input=raw, capture_output=True, timeout=10).stdout; tc = time.time() - t
        t = time.time(); d = subprocess.run(["bash", "decompress.sh"], input=c, capture_output=True, timeout=10).stdout; td = time.time() - t
        ok = d == raw
    except subprocess.TimeoutExpired:
        ok = False; c = b""; tc = td = 10
    ratio = base / len(c) if ok and c else 0.0
    tot += ratio; n += 1
    print(f"{f}: raw {len(raw)}  xz {base}  yours {len(c)}  roundtrip {'OK' if ok else 'FAILED'}  ratio {ratio:.3f}  ({tc:.1f}s / {td:.1f}s)")
print(f"MEAN RATIO {tot / max(n, 1):.3f}")
