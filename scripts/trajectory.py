"""Re-score the repository as it stood at the end of each fresh session of the restart runs (hidden evaluators).
usage: python3 scripts/trajectory.py [adapt=restart12] -> results/trajectory_<adapt>.json"""
import json, pathlib, subprocess, sys, tarfile, tempfile, shutil, re, concurrent.futures as cf
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from ttc.runner import evaluate
ADAPT = sys.argv[1] if len(sys.argv) > 1 else "restart12"
TASKS = ("heilbronn", "logpress", "apfree")
def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True).stdout
def one(d):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="traj_"))
    with tarfile.open(d / "repo.tar.gz") as t:
        for m in t:
            try: t.extract(m, tmp, filter="data")
            except Exception: pass
    repo = tmp / "repo"
    log = [l.split("\t") for l in git(repo, "log", "--reverse", "--format=%H\t%an\t%ct\t%s").splitlines()]
    last = {}
    for h, an, ct, s in log:
        m = re.fullmatch(r"s(\d+)", an)
        if m: last[int(m.group(1))] = h
    k = int(ADAPT.replace("restart", "")); out, cur = [], None
    for i in range(1, k + 1):
        cur = last.get(i, cur)
        if cur is None:
            out.append(None); continue
        snap = tmp / f"snap{i}"; snap.mkdir()
        subprocess.run(f"git -C {repo} archive {cur} | tar x -C {snap}", shell=True)
        try: ev = evaluate(d.parent.name, snap)
        except Exception as e: ev = dict(score=0.0, error=str(e)[:100])
        out.append(dict(session=i, commit=cur[:8], score=ev.get("score", 0.0), committed_in_session=i in last, msgs=str(ev.get("msgs", ""))[:120]))
    notes = (repo / "NOTES.md").read_text(errors="replace")[:6000] if (repo / "NOTES.md").exists() else ""
    shutil.rmtree(tmp, ignore_errors=True)
    return dict(task=d.parent.name, cell=d.name, traj=out, final=json.loads((d / "result.json").read_text())["score"], notes=notes,
                subjects=[s for h, an, ct, s in log][:80])
cells = [d for t in TASKS for d in sorted((ROOT / "results" / "raw" / t).glob(f"deepseek-v4.1-flash__high__{ADAPT}__s*")) if (d / "repo.tar.gz").exists()]
with cf.ThreadPoolExecutor(4) as ex:
    res = list(ex.map(one, cells))
(ROOT / "results" / f"trajectory_{ADAPT}.json").write_text(json.dumps(res, indent=1))
for r in res:
    print(r["task"], r["cell"][-18:], "final %.3f |" % r["final"], " ".join("  -  " if x is None else f"{x['score']:.2f}" for x in r["traj"]))
