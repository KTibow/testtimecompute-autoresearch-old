"""Sample runs continuously along their length (hidden evaluator on the repository as it stood at each sample point,
paired with the cumulative cost up to that point):
  - restart runs: at the end of each fresh session;
  - single-session runs (single / long6 / long12 / open): every 10 turns, using the last state committed by then.
Output: results/restart_curve.json  {cell_key: {task, model, effort, k, seed, points: [{session, cost, wtok, minutes, unit, commit}]}}
Resumable: finished cells are kept. The two game tasks are handled separately (their unit is a tournament rating)."""
import json, pathlib, subprocess, sys, tarfile, tempfile, shutil, re, concurrent.futures as cf, threading
import sys; sys.path.insert(0, __import__('pathlib').Path(__file__).resolve().parent.as_posix()); import costfix; from thin import thin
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
        calls = sorted((json.loads(l) for l in (tmp / "logs" / "llm_calls.jsonl").read_text().splitlines() if l.strip()), key=lambda c: c["ts"]); costfix.fix(calls)
        t0 = min(c["ts"] - c["llm_seconds"] for c in calls)
        acc = lambda cs: dict(cost=sum(c["cost_official"] for c in cs), wtok=sum(c["completion_tokens"] + 0.23 * (c["prompt_tokens"] - c["cached_est"]) + 0.02 * c["prompt_tokens"] for c in cs),
                              minutes=(max(c["ts"] for c in cs) - t0) / 60, turns=len(cs))
        log = [l.split("\t") for l in subprocess.run(["git", "-C", str(repo), "log", "--reverse", "--format=%H\t%an\t%ct"], capture_output=True, text=True).stdout.splitlines()]
        marks = []                                                   # (step label, calls up to here, commit in force or None)
        snaps = [l.split() for l in subprocess.run(["git", "-c", "safe.directory=*", "-C", str(repo), "for-each-ref", "--format=%(refname:short) %(objectname) %(tree)", "refs/snaps"], capture_output=True, text=True).stdout.splitlines()]
        if snaps:                                                    # exact working-tree snapshots taken by the harness
            ev = [json.loads(l) for l in (tmp / "logs" / "events.jsonl").read_text().splitlines() if l.strip()]
            when = {e["label"]: e["ts"] for e in ev if e.get("kind") == "snap"}
            ref = {name.split("/")[-1]: (commit, tree) for name, commit, tree in snaps}
            if adapt == "relay":
                labels = [(int(l[1:-4]), l) for l in ref if re.fullmatch(r"s\d+_end", l)]
            elif any(re.fullmatch(r"w_\d+", l) for l in ref) or "w_end" in ref:      # clock-driven snapshots (several agents)
                ws = sorted(int(l[2:]) for l in ref if re.fullmatch(r"w_\d+", l))
                labels = [(k, f"w_{k:04d}") for k in ws] + ([((ws[-1] if ws else 0) + 1, "w_end")] if "w_end" in ref else [])
                keep = set(thin([l for _, l in labels], 24)); labels = [x for x in labels if x[1] in keep]      # at most 24 evenly spaced clock samples
            else:
                labels = [(int(l[6:]), l) for l in ref if re.fullmatch(r"main_t\d+", l)] + [(sum(1 for c in calls if c["role"] == "main"), "main_end")] * ("main_end" in ref)
            seen = set()
            for step, l in sorted(labels):
                if step in seen or l not in when:
                    continue
                seen.add(step)
                marks.append((step, [c for c in calls if c["ts"] <= when[l] + 1], ref[l]))
        elif restart:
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
            commits = [(int(ct), h) for h, an, ct in log if an == "main"]
            for n in list(range(STEP, len(main), STEP)) + [len(main)]:
                cutoff = main[n]["ts"] - main[n]["llm_seconds"] if n < len(main) else float("inf")   # state when turn n's tools had finished
                before = [h for ct, h in commits if ct <= cutoff]
                marks.append((n, main[:n], before[-1] if before else None))
        pts, cache = [], {}
        for j, (step, cs, cur) in enumerate(marks):
            if not cs:
                continue
            if isinstance(cur, tuple):                               # (commit, tree) from an exact snapshot
                commit, tree = cur
                if d.parent.name in ARENA:
                    e = (ARENA_ELO.get(d.parent.name) or {}).get(f"{d.name}@{tree[:12]}")
                    if e is None:
                        continue                                     # not rated yet
                    unit = e["elo"]
                else:
                    if tree not in cache:
                        snap = tmp / f"snap_{tree[:10]}"; snap.mkdir(exist_ok=True)
                        subprocess.run(f"git -c safe.directory='*' -C {repo} archive {commit} | tar x -C {snap}", shell=True)
                        try: cache[tree] = evaluate(d.parent.name, snap).get("score", 0.0)
                        except Exception: cache[tree] = 0.0
                    unit = cache[tree]
                pts.append(dict(session=step, unit=unit, commit=tree[:12], **acc(cs))); continue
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
        kind = "restart" if (restart or adapt == "relay") else "wall" if re.match(r"(swarm|orch|sub-).*-open$", adapt) else "session"
        if kind == "wall":      # a multi-agent run ended by itself unless any agent was cut off by the wall clock
            stops = {"deadline": 1} if "deadline" in stops else {"done": 1}
        out = dict(task=d.parent.name, model=model, effort=effort, adapt=adapt, kind=kind, wall_s=res.get("wall_s"), k=k, seed=seed, points=pts, stop=next(iter(stops), None))
    except Exception as e:
        out = dict(task=d.parent.name, error=str(e)[:200])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    with lock:
        done[key] = out; OUT.write_text(json.dumps(done))
    return key, out

PAT = re.compile(r".+__(restart\d+|single|long6|long12|open|open-push|open-continue|relay|[a-z0-9-]+-open)__s\d+")
NEW = re.compile(r".+__(open|open-push|open-continue|relay|[a-z0-9-]+-open)__s\d+")
ARENA_ELO = {t: json.loads((ROOT / "results" / f"arena_{t}.json").read_text())["elo"] for t in ARENA if (ROOT / "results" / f"arena_{t}.json").exists()}
cells = [d for d in sorted((ROOT / "results" / "raw").glob("*/*__s*")) if PAT.fullmatch(d.name) and (d.name.startswith("deepseek") or NEW.fullmatch(d.name)) and (d.parent.name not in ARENA or NEW.fullmatch(d.name)) and (d / "repo.tar.gz").exists() and (d / "logs.tar.gz").exists()
         and (f"{d.parent.name}/{d.name}" not in done or "error" in done[f"{d.parent.name}/{d.name}"] or (d.parent.name in ARENA) or "--redo" in sys.argv)]
print(len(cells), "runs to sample;", len(done), "cached", flush=True)
with cf.ThreadPoolExecutor(int(__import__("os").environ.get("SAMPLE_PAR", "4"))) as ex:
    for key, out in ex.map(one, cells):
        print(key, "ERR " + out["error"] if "error" in out else " ".join(f"{p['unit']:.2f}" for p in out["points"]), flush=True)
