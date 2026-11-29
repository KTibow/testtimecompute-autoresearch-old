import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "public"))
from apfree_common import GROUPS, verify
REF = json.loads((pathlib.Path(__file__).parent / "ref.json").read_text())

def evaluate(repo):
    per, msgs = {}, {}
    for name, mods in GROUPS.items():
        p = repo / "solutions" / (name + ".json")
        try:
            n, msg = verify(mods, json.loads(p.read_text())) if p.exists() and p.stat().st_size < 5_000_000 else (0, "missing")
        except Exception as e:
            n, msg = 0, f"unreadable: {str(e)[:60]}"
        per[name] = n; msgs[name] = msg
    return dict(score=sum(per[k] / REF[k] for k in GROUPS) / len(GROUPS), sizes=per, msgs=msgs)
