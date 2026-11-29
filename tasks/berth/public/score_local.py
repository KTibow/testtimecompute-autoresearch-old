"""python3 score_local.py [n_instances=6] [time_limit_s=2] : runs ./run.sh on public seeds; score = greedy_cost / your_cost (higher is better)."""
import json, subprocess, sys, time
from berth_common import gen_instance, cost, greedy
n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
tl = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
tot = 0.0
for s in range(2000, 2000 + n):
    inst = gen_instance(s); ref, _ = cost(inst, greedy(inst)); t = time.time()
    try:
        p = subprocess.run(["bash", "run.sh"], input=json.dumps(inst), capture_output=True, text=True, timeout=tl)
        c, msg = cost(inst, json.loads(p.stdout)["schedule"])
    except subprocess.TimeoutExpired:
        c, msg = None, "TIMEOUT"
    except Exception as e:
        c, msg = None, f"bad output: {e}"
    sc = ref / c if c else 0.0
    tot += sc
    print(f"seed {s}: greedy {ref}  yours {c}  score {sc:.4f} ({msg}) {time.time() - t:.1f}s")
print(f"MEAN {tot / n:.4f}")
