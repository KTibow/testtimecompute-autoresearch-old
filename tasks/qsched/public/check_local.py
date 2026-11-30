"""Local check: python3 check_local.py  -- for every samples/*.log, feeds the arrivals (rate header + arr/flow/size
lines in arrival order) to predict.sh and compares the predicted start-of-transmission times with the logged ones.
Prints the fraction predicted exactly per file. Serving packets in arrival order gets about 0.45-0.5."""
import glob, subprocess, time
tot = 0; n = 0
for f in sorted(glob.glob("samples/*.log")):
    L = open(f).read().splitlines(); rows = []
    for l in L[1:]:
        d = dict(x.split("=") for x in l.split())
        rows.append((int(d["arr"]), d["flow"], int(d["size"]), int(d["dep"])))
    rows.sort(key=lambda r: (r[0], r[3]))
    inp = L[0] + "\n" + "".join(f"arr={a} flow={fl} size={s}\n" for a, fl, s, _ in rows)
    t = time.time()
    try:
        out = subprocess.run(["bash", "predict.sh"], input=inp, capture_output=True, text=True, timeout=10).stdout.split()
        pred = [int(x) for x in out]
    except Exception:
        pred = []
    acc = sum(p == r[3] for p, r in zip(pred, rows)) / len(rows) if len(pred) == len(rows) else 0.0
    tot += acc; n += 1
    print(f"{f}: packets {len(rows)}  exact {acc:.4f}  ({time.time() - t:.1f}s)" + ("" if len(pred) == len(rows) else "  WRONG NUMBER OF OUTPUT LINES"))
print(f"MEAN EXACT {tot / max(n, 1):.4f}")
