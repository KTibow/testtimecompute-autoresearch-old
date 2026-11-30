"""Measurement checks run after the grid.
  python3 scripts/checks.py ladder   -> re-run the (fixed) run-end ladder evaluator for every arena cell; writes ladder.json next to result.json
  python3 scripts/checks.py judge N  -> judge a random sample of N grid cells a second time; writes judge2.json (judge repeatability)"""
import json, pathlib, random, shutil, sys, tarfile, tempfile, concurrent.futures as cf
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
RAW = ROOT / "results" / "raw"

def extract(d):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="chk_"))
    with tarfile.open(d / "repo.tar.gz") as t:
        for m in t:
            try: t.extract(m, tmp, filter="data")
            except Exception: pass
    shutil.rmtree(tmp / "repo" / ".git", ignore_errors=True)
    return tmp

if sys.argv[1] == "ladder":
    from ttc.runner import evaluate
    cells = [d for t in ("polyharvest", "alqblitz") for d in sorted((RAW / t).glob("*__s*")) if (d / "repo.tar.gz").exists() and not (d / "ladder.json").exists()]
    print(len(cells), "arena cells to re-score", flush=True)
    def one(d):
        tmp = extract(d)
        try:
            ev = evaluate(d.parent.name, tmp / "repo")
            (d / "ladder.json").write_text(json.dumps(dict(score=ev.get("score", 0.0), wins=ev.get("wins"), forfeits=ev.get("forfeits"), error=ev.get("error"))))
            return d.name, ev.get("score", 0.0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    with cf.ThreadPoolExecutor(2) as ex:      # each evaluation uses two cores
        for i, (n, s) in enumerate(ex.map(one, cells)):
            if i % 20 == 0: print(i, n, round(s, 3), flush=True)
else:
    from ttc.judge import judge_repo
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    cells = [d for d in sorted(RAW.glob("*/*__s0")) if (d / "judge.json").exists() and (d / "repo.tar.gz").exists() and not (d / "judge2.json").exists()]
    random.Random(2026).shuffle(cells); cells = cells[:n]
    print(len(cells), "cells to judge again", flush=True)
    def one(d):
        tmp = extract(d)
        try:
            r = judge_repo((ROOT / "tasks" / d.parent.name / "task.md").read_text(), tmp / "repo", tmp / "logs")
            if r["complete"]:
                (d / "judge2.json").write_text(json.dumps(r, indent=1))
            return d.name, r.get("mean")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    with cf.ThreadPoolExecutor(4) as ex:
        for i, (nm, m) in enumerate(ex.map(one, cells)):
            if i % 10 == 0: print(i, nm, m, flush=True)
