import sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2])); sys.path.insert(0, str(HERE))
from ttc.evalkit import Submission
from ttc import jail
import evchain_gen as G

SEEDS = [(770011, 80), (770023, 80), (770037, 90), (770041, 70), (770059, 80), (770063, 80)]

def evaluate(repo):
    sub = Submission(repo)
    try:
        per, msgs = [], []
        io = sub.tmp / "io"; io.mkdir()
        for seed, n in SEEDS:
            proj, true = G.full(seed, n)
            (io / "in.txt").write_text(G.render(proj)); (io / "out.txt").unlink(missing_ok=True)
            if not (sub.repo / "predict.sh").exists():
                per.append(0.0); msgs.append("missing predict.sh"); continue
            o = jail.run(sub.repo, "bash predict.sh < /io/in.txt > /io/out.txt 2>/dev/null", timeout=11, extra_rw=[(io, "/io")])
            if "timeout" in o:
                per.append(0.0); msgs.append("timeout"); continue
            try:
                pred = [int(x) for x in (io / "out.txt").read_text().split()]
            except Exception:
                pred = []
            if len(pred) != n:
                per.append(0.0); msgs.append(f"bad output ({len(pred)} values for {n} tasks)"); continue
            a = sum(p == true[t["id"]][1] for p, t in zip(pred, proj["tasks"])) / n
            per.append(a); msgs.append(f"exact {a:.4f}")
        return dict(score=sum(per) / len(per), per_instance=per, msgs=msgs, build=sub.build_log[-200:])
    finally:
        sub.close()
