import sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2])); sys.path.insert(0, str(HERE))
from ttc.evalkit import Submission
from ttc import jail
import qsched_gen as _gen

SEEDS = [(880011, 4000), (880023, 4000), (880037, 4200), (880041, 3800), (880059, 4000), (880063, 4000)]

def evaluate(repo):
    sub = Submission(repo)
    try:
        per, msgs = [], []
        io = sub.tmp / "io"; io.mkdir()
        for seed, n in SEEDS:
            inp, true = _gen.split(_gen.full_log(seed, n))
            (io / "in.txt").write_text(inp); (io / "out.txt").unlink(missing_ok=True)
            if not (sub.repo / "predict.sh").exists():
                per.append(0.0); msgs.append("missing predict.sh"); continue
            o = jail.run(sub.repo, "bash predict.sh < /io/in.txt > /io/out.txt 2>/dev/null", timeout=11, extra_rw=[(io, "/io")])
            if "timeout" in o:
                per.append(0.0); msgs.append("timeout"); continue
            try:
                pred = [int(x) for x in (io / "out.txt").read_text().split()]
            except Exception:
                pred = []
            if len(pred) != len(true):
                per.append(0.0); msgs.append(f"bad output ({len(pred)} values for {len(true)} packets)"); continue
            a = sum(p == t for p, t in zip(pred, true)) / len(true)
            per.append(a); msgs.append(f"exact {a:.4f}")
        return dict(score=sum(per) / len(per), per_instance=per, msgs=msgs, build=sub.build_log[-200:])
    finally:
        sub.close()
