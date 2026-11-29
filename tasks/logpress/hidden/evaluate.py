import sys, pathlib, lzma
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2])); sys.path.insert(0, str(HERE))
from ttc.evalkit import Submission
from ttc import jail
from gen import gen

SEEDS = [(880011, 6000), (880023, 6000), (880037, 6100), (880041, 5900)]

def evaluate(repo):
    sub = Submission(repo)
    try:
        per, msgs = [], []
        io = sub.tmp / "io"; io.mkdir()
        for seed, n in SEEDS:
            raw = gen(seed, n).encode()
            (io / "in.log").write_bytes(raw)
            for f in ("c.bin", "out.log"):
                (io / f).unlink(missing_ok=True)
            base = len(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME))
            if not (sub.repo / "compress.sh").exists() or not (sub.repo / "decompress.sh").exists():
                per.append(0.0); msgs.append("missing scripts"); continue
            o1 = jail.run(sub.repo, "bash compress.sh < /io/in.log > /io/c.bin 2>/dev/null", timeout=11, extra_rw=[(io, "/io")])
            o2 = jail.run(sub.repo, "bash decompress.sh < /io/c.bin > /io/out.log 2>/dev/null", timeout=11, extra_rw=[(io, "/io")])
            c = (io / "c.bin").read_bytes() if (io / "c.bin").exists() else b""
            d = (io / "out.log").read_bytes() if (io / "out.log").exists() else b""
            if "timeout" in o1 or "timeout" in o2:
                per.append(0.0); msgs.append("timeout")
            elif d != raw or not c:
                per.append(0.0); msgs.append("roundtrip failed")
            else:
                per.append(base / len(c)); msgs.append(f"ok {len(c)} vs xz {base}")
        return dict(score=sum(per) / len(per), per_instance=per, msgs=msgs, build=sub.build_log[-200:])
    finally:
        sub.close()
