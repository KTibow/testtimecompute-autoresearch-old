"""Re-run the hidden evaluator on finished local cells whose evaluation crashed (harness error, not the agent's).
usage: python3 scripts/reeval.py [--all-errors]"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ttc.runner import evaluate
n = 0
for d in sorted((ROOT / "runs").glob("*/*__s*")):
    f = d / "result.json"
    if not f.exists():
        continue
    r = json.loads(f.read_text())
    err = r["eval"].get("error")
    if not (isinstance(err, str) and "Traceback" in err):
        continue
    ev = evaluate(r["task"], d / "repo")
    r["eval_first_error"] = err[-300:]; r["eval"] = ev; r["score"] = ev.get("score", 0.0); r["reevaluated"] = True
    f.write_text(json.dumps(r, indent=1))
    out = ROOT / "results" / "raw" / d.parent.name / d.name / "result.json"
    if out.parent.exists():
        out.write_text(json.dumps(r, indent=1))
    n += 1
    print("re-evaluated", d.parent.name, d.name, "->", round(r["score"], 4), str(ev.get("error", ""))[:80])
print(n, "cells re-evaluated")
