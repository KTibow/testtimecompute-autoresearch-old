import sys, pathlib, json
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2])); sys.path.insert(0, str(HERE))
from ttc.evalkit import Submission
from ttc import jail
import framefmt_gen as G

SEEDS = [(990011, 600), (990023, 600), (990037, 600), (990041, 600), (990059, 600)]

def evaluate(repo):
    sub = Submission(repo)
    try:
        per, msgs = [], []
        io = sub.tmp / "io"; io.mkdir()
        for seed, n in SEEDS:
            M = G.messages(seed, n)
            (io / "in.txt").write_text("".join(json.dumps(m, separators=(",", ":")) + "\n" for m in M)); (io / "out.txt").unlink(missing_ok=True)
            if not (sub.repo / "encode.sh").exists():
                per.append(0.0); msgs.append("missing encode.sh"); continue
            o = jail.run(sub.repo, "bash encode.sh < /io/in.txt > /io/out.txt 2>/dev/null", timeout=11, extra_rw=[(io, "/io")])
            if "timeout" in o:
                per.append(0.0); msgs.append("timeout"); continue
            try:
                out = (io / "out.txt").read_text().split("\n")
            except Exception:
                out = []
            while out and not out[-1].strip():
                out.pop()
            if len(out) != n:
                per.append(0.0); msgs.append(f"bad output ({len(out)} lines for {n} messages)"); continue
            sc = [G.score(m, c) for m, c in zip(M, out)]
            per.append(sum(sc) / n); msgs.append(f"body {sum(s >= 0.4 for s in sc) / n:.3f} full {sum(s == 1.0 for s in sc) / n:.3f}")
        return dict(score=sum(per) / len(per), per_instance=per, msgs=msgs, build=sub.build_log[-200:])
    finally:
        sub.close()
