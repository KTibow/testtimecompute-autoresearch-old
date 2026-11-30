import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "public"))
from oshop_common import SIZES, verify

def evaluate(repo):
    per, msgs = {}, {}
    for name in SIZES:
        p = repo / "solutions" / (name + ".json")
        try:
            s, msg = verify(name, json.loads(p.read_text())) if p.exists() and p.stat().st_size < 2_000_000 else (0.0, "missing")
        except Exception as e:
            s, msg = 0.0, f"unreadable: {str(e)[:60]}"
        per[name] = s; msgs[name] = msg
    return dict(score=sum(per.values()) / len(SIZES), ratios=per, msgs=msgs)
