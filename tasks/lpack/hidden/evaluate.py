import json, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "public"))
from ttc.evalkit import Submission
from lpack_common import gen_instance, score

SEEDS = [777001 + 13 * i for i in range(10)]

def evaluate(repo):
    sub = Submission(repo)
    try:
        per, msgs = [], []
        for s in SEEDS:
            inst = gen_instance(s)
            out, dt = sub.run(json.dumps(inst), timeout=5)   # 4 s limit + 1 s jail start-up grace
            if out is None:
                per.append(0.0); msgs.append("timeout/no run.sh"); continue
            try:
                sc, msg = score(inst, json.loads(out)["placements"])
            except Exception as e:
                sc, msg = 0.0, f"bad output: {str(e)[:60]}"
            per.append(sc); msgs.append(msg)
        return dict(score=sum(per) / len(per), per_instance=per, msgs=msgs, build=sub.build_log[-300:])
    finally:
        sub.close()
