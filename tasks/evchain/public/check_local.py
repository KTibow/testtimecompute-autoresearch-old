"""Local check: python3 check_local.py  -- for every samples/*.log, feeds the plan (the log without begin= and end=)
to predict.sh and compares the predicted end days with the logged ones. Prints the exact fraction per file."""
import glob, re, subprocess
tot = 0; n = 0
for f in sorted(glob.glob("samples/*.log")):
    L = open(f).read().strip().splitlines()
    ends = [int(re.search(r" end=(\d+)", l).group(1)) for l in L[1:]]
    plan = L[0] + "\n" + "".join(re.sub(r" begin=\d+ end=\d+", "", l) + "\n" for l in L[1:])
    try:
        pred = [int(x) for x in subprocess.run(["bash", "predict.sh"], input=plan, capture_output=True, text=True, timeout=10).stdout.split()]
    except Exception:
        pred = []
    acc = sum(p == e for p, e in zip(pred, ends)) / len(ends) if len(pred) == len(ends) else 0.0
    tot += acc; n += 1
    print(f"{f}: tasks {len(ends)}  exact {acc:.4f}" + ("" if len(pred) == len(ends) else "  WRONG NUMBER OF OUTPUT LINES"))
print(f"MEAN EXACT {tot / max(n, 1):.4f}")
