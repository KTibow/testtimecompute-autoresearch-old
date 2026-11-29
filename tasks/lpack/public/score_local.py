"""Local scorer: python3 score_local.py [n_instances] [time_limit_s=2]  -- runs ./run.sh on public seeds 1000.. and prints per-instance and mean score."""
import json, subprocess, sys, time
from lpack_common import gen_instance, score
n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
tl = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
tot = 0.0
for s in range(1000, 1000 + n):
    inst = gen_instance(s)
    t = time.time()
    try:
        p = subprocess.run(["bash", "run.sh"], input=json.dumps(inst), capture_output=True, text=True, timeout=tl)
        sc, msg = score(inst, json.loads(p.stdout)["placements"])
    except subprocess.TimeoutExpired:
        sc, msg = 0.0, "TIMEOUT"
    except Exception as e:
        sc, msg = 0.0, f"bad output: {e}"
    tot += sc
    print(f"seed {s}: score {sc:.4f} ({msg}) {time.time() - t:.1f}s")
print(f"MEAN {tot / n:.4f}")
