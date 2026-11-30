"""Sample every restart run continuously: re-score the repository as it stood at the end of each fresh session
(hidden evaluator) and pair it with the cumulative cost up to that point.
Output: results/restart_curve.json  {cell_key: {task, model, effort, k, seed, points: [{session, cost, wtok, minutes, unit, commit}]}}
Resumable: finished cells are kept. The two game tasks are handled separately (their unit is a tournament rating)."""
import json, pathlib, subprocess, sys, tarfile, tempfile, shutil, re, concurrent.futures as cf, threading
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from ttc.runner import evaluate
ARENA = {"polyharvest", "alqblitz"}
OUT = ROOT / "results" / "restart_curve.json"
done = json.loads(OUT.read_text()) if OUT.exists() else {}
lock = threading.Lock()

def extract(tgz, dest):
    with tarfile.open(tgz) as t:
        for m in t:
            try: t.extract(m, dest, filter="data")
            except Exception: pass

def one(d):
    key = f"{d.parent.name}/{d.name}"
    m = re.fullmatch(r"(.+)__(\w+)__restart(\d+)__s(\d+)", d.name)
    model, effort, k, seed = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
    res = json.loads((d / "result.json").read_text())
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="rc_"))
    try:
        extract(d / "repo.tar.gz", tmp); extract(d / "logs.tar.gz", tmp)
        repo = tmp / "repo"
        calls = [json.loads(l) for l in (tmp / "logs" / "llm_calls.jsonl").read_text().splitlines() if l.strip()]
        t0 = min(c["ts"] - c["llm_seconds"] for c in calls)
        cum = {}
        for i in range(1, k + 1):
            cs = [c for c in calls if re.fullmatch(r"s(\d+)", c["role"]) and int(c["role"][1:]) <= i]
            if not any(c["role"] == f"s{i}" for c in calls):
                continue                      # session never ran (deadline)
            cum[i] = dict(cost=sum(c["cost_official"] for c in cs), wtok=sum(c["completion_tokens"] + 0.23 * (c["prompt_tokens"] - c["cached_est"]) + 0.02 * c["prompt_tokens"] for c in cs),
                          minutes=(max(c["ts"] for c in cs) - t0) / 60)
        log = [l.split("\t") for l in subprocess.run(["git", "-C", str(repo), "log", "--reverse", "--format=%H\t%an"], capture_output=True, text=True).stdout.splitlines()]
        last, cur, pts, cache = {}, None, [], {}
        for h, an in log:
            mm = re.fullmatch(r"s(\d+)", an)
            if mm: last[int(mm.group(1))] = h
        sessions = sorted(cum)
        for i in sessions:
            cur = last.get(i, cur)
            if i == sessions[-1]:              # final state (includes anything left uncommitted): the stored evaluation
                unit = res["score"]; commit = "final"
            elif cur is None:
                unit = 0.0; commit = None      # nothing committed yet: an empty deliverable
            else:
                if cur not in cache:
                    snap = tmp / f"snap_{cur[:10]}"; snap.mkdir(exist_ok=True)
                    subprocess.run(f"git -C {repo} archive {cur} | tar x -C {snap}", shell=True)
                    try: cache[cur] = evaluate(d.parent.name, snap).get("score", 0.0)
                    except Exception: cache[cur] = 0.0
                unit = cache[cur]; commit = cur[:8]
            pts.append(dict(session=i, unit=unit, commit=commit, **cum[i]))
        out = dict(task=d.parent.name, model=model, effort=effort, k=k, seed=seed, points=pts)
    except Exception as e:
        out = dict(task=d.parent.name, error=str(e)[:200])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    with lock:
        done[key] = out; OUT.write_text(json.dumps(done))
    return key, out

cells = [d for d in sorted((ROOT / "results" / "raw").glob("*/*__restart*__s*")) if d.parent.name not in ARENA and (d / "repo.tar.gz").exists() and (d / "logs.tar.gz").exists()
         and (f"{d.parent.name}/{d.name}" not in done or "error" in done[f"{d.parent.name}/{d.name}"])]
print(len(cells), "restart runs to sample;", len(done), "cached", flush=True)
with cf.ThreadPoolExecutor(4) as ex:
    for key, out in ex.map(one, cells):
        print(key, "ERR " + out["error"] if "error" in out else " ".join(f"{p['unit']:.2f}" for p in out["points"]), flush=True)
