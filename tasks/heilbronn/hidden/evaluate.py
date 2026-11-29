import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "public"))
from heil_common import NS, verify
REF = {int(k): v for k, v in json.loads((pathlib.Path(__file__).parent / "ref.json").read_text()).items()}

def evaluate(repo):
    per, msgs = {}, {}
    for n in NS:
        p = repo / "solutions" / f"n{n}.json"
        try:
            a, msg = verify(n, json.loads(p.read_text())) if p.exists() and p.stat().st_size < 1_000_000 else (0.0, "missing")
        except Exception as e:
            a, msg = 0.0, f"unreadable: {str(e)[:60]}"
        per[n] = a; msgs[n] = msg
    return dict(score=sum(per[n] / REF[n] for n in NS) / len(NS), areas=per, msgs=msgs)
