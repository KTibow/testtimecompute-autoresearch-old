import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "public"))
from ttc.evalkit import Submission
from berth_common import gen_instance, cost, greedy
SEEDS = [661001 + 17 * i for i in range(10)]

def evaluate(repo):
    sub = Submission(repo)
    try:
        per, msgs = [], []
        for s in SEEDS:
            inst = gen_instance(s); ref, _ = cost(inst, greedy(inst))
            out, dt = sub.run(json.dumps(inst), timeout=3)
            if out is None:
                per.append(0.0); msgs.append("timeout/no run.sh"); continue
            try:
                c, msg = cost(inst, json.loads(out)["schedule"])
            except Exception as e:
                c, msg = None, f"bad output: {str(e)[:60]}"
            per.append(ref / c if c else 0.0); msgs.append(msg)
        return dict(score=sum(per) / len(per), per_instance=per, msgs=msgs, build=sub.build_log[-300:])
    finally:
        sub.close()
