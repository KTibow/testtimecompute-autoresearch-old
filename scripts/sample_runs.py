"""Sample runs continuously along their length (hidden evaluator on the repository as it stood at each sample point,
paired with the cumulative cost up to that point):
  - restart runs: at the end of each fresh session;
  - single-session runs (single / long6 / long12 / open): every 10 turns, using the last state committed by then.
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

STEP = 10

def one(d):
    key = f"{d.parent.name}/{d.name}"
    m = re.fullmatch(r"(.+)__(\w+)__([\w-]+)__s(\d+)", d.name)
    model, effort, adapt, seed = m.group(1), m.group(2), m.group(3), int(m.group(4))
    restart = adapt.startswith("restart"); k = int(adapt[7:]) if restart else 0
    res = json.loads((d / "result.json").read_text())
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="rc_"))
    try:
        extract(d / "repo.tar.gz", tmp); extract(d / "logs.tar.gz", tmp)
        repo = tmp / "repo"
        calls = sorted((json.loads(l) for l in (tmp / "logs" / "llm_calls.jsonl").read_text().splitlines() if l.strip()), key=lambda c: c["ts"])
        t0 = min(c["ts"] - c["llm_seconds"] for c in calls)
        acc = lambda cs: dict(cost=sum(c["cost_official"] for c in cs), wtok=sum(c["completion_tokens"] + 0.23 * (c["prompt_tokens"] - c["cached_est"]) + 0.02 * c["prompt_tokens"] for c in cs),
                              minutes=(max(c["ts"] for c in cs) - t0) / 60, turns=len(cs))
        log = [l.split("\t") for l in subprocess.run(["git", "-C", str(repo), "log", "--reverse", "--format=%H\t%an\t%ct"], capture_output=True, text=True).stdout.splitlines()]
        marks = []                                                   # (step label, calls up to here, commit in force or None)
        if restart:
            last, cur = {}, None
            for h, an, ct in log:
                mm = re.fullmatch(r"s(\d+)", an)
                if mm: last[int(mm.group(1))] = h
            for i in range(1, k + 1):
                if not any(c["role"] == f"s{i}" for c in calls):
                    continue                                         # session never ran
                cur = last.get(i, cur)
                marks.append((i, [c for c in calls if re.fullmatch(r"s(\d+)", c["role"]) and int(c["role"][1:]) <= i], cur))
        else:
            main = [c for c in calls if c["role"] == "main"]
            commits = [(int(ct), h) for h, an, ct in log if an not in ("agent", "harness") or an == "main"]
            commits = [(int(ct), h) for h, an, ct in log if an == "main"]
            for n in list(range(STEP, len(main), STEP)) + [len(main)]:
                cutoff = main[n]["ts"] - main[n]["llm_seconds"] if n < len(main) else float("inf")   # state when turn n's tools had finished
                before = [h for ct, h in commits if ct <= cutoff]
                marks.append((n, main[:n], before[-1] if before else None))
        pts, cache = [], {}
        for j, (step, cs, cur) in enumerate(marks):
            if j == len(marks) - 1:
                unit, commit = res["score"], "final"                 # final state incl. anything left uncommitted: the stored evaluation
            elif cur is None:
                unit, commit = 0.0, None                             # nothing committed yet: an empty deliverable
            else:
                if cur not in cache:
                    snap = tmp / f"snap_{cur[:10]}"; snap.mkdir(exist_ok=True)
                    subprocess.run(f"git -C {repo} archive {cur} | tar x -C {snap}", shell=True)
                    try: cache[cur] = evaluate(d.parent.name, snap).get("score", 0.0)
                    except Exception: cache[cur] = 0.0
                unit, commit = cache[cur], cur[:8]
            pts.append(dict(session=step, unit=unit, commit=commit, **acc(cs)))
        stops = res.get("stops") or {}
        out = dict(task=d.parent.name, model=model, effort=effort, adapt=adapt, kind="restart" if restart else "session", k=k, seed=seed, points=pts, stop=next(iter(stops), None))
    except Exception as e:
        out = dict(task=d.parent.name, error=str(e)[:200])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    with lock:
        done[key] = out; OUT.write_text(json.dumps(done))
    return key, out

PAT = re.compile(r".+__(restart\d+|single|long6|long12|open)__s\d+")
cells = [d for d in sorted((ROOT / "results" / "raw").glob("*/*__s*")) if PAT.fullmatch(d.name) and d.name.startswith("deepseek") and d.parent.name not in ARENA and (d / "repo.tar.gz").exists() and (d / "logs.tar.gz").exists()
         and (f"{d.parent.name}/{d.name}" not in done or "error" in done[f"{d.parent.name}/{d.name}"])]
print(len(cells), "runs to sample;", len(done), "cached", flush=True)
with cf.ThreadPoolExecutor(4) as ex:
    for key, out in ex.map(one, cells):
        print(key, "ERR " + out["error"] if "error" in out else " ".join(f"{p['unit']:.2f}" for p in out["points"]), flush=True)
