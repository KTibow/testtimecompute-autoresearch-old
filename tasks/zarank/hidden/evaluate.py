import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "public"))
from zar_common import SIZES, verify
REF = json.loads((pathlib.Path(__file__).parent / "ref.json").read_text())

def evaluate(repo):
    per, msgs = {}, {}
    for name in SIZES:
        p = repo / "solutions" / (name + ".json")
        try:
            w, msg = verify(name, json.loads(p.read_text())) if p.exists() and p.stat().st_size < 2_000_000 else (0, "missing")
        except Exception as e:
            w, msg = 0, f"unreadable: {str(e)[:60]}"
        per[name] = w; msgs[name] = msg
    return dict(score=sum(per[k] / REF[k] for k in SIZES) / len(SIZES), weights=per, msgs=msgs)
