"""Put runs that were cut short by a model-API failure back on a worker's disk so the runner continues them.
For every cell of the shard whose packed result (results/raw/<task>/<cell>/ in the checkout) ended on an llm_error stop:
unpack logs and repository into runs/, drop the error stop from each agent checkpoint (the interrupted loop is then
"in progress" and resumes at its last completed turn), drop the error's marks and agent_end events, and remove the packed
copy so that the finished run is packed afresh. Cells whose agents had not taken a turn are left to start from nothing.
Old-code restart chains (no checkpoints): the completed sessions are kept and the chain goes on with fresh sessions
(logs/restart_from.json); the interrupted session's partial edits stay in the tree unless RESET_TO_LAST_DONE names the cell.
usage: python3 scripts/restore_runs.py shards/gN.txt"""
import json, pathlib, subprocess, sys, tarfile, shutil, io, os
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT)
RESET_TO_LAST_DONE = {"logpress/deepseek-v4.1-flash__high__free-restart__s5"}     # its interrupted session left a broken deliverable (1.19)
def blob(path):
    p = ROOT / path
    if p.exists(): return p.read_bytes()
    r = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True)      # left out by a blob-limited checkout: fetched on demand
    return r.stdout if r.returncode == 0 else None
def git(repo, *a):
    return subprocess.run(["git", "-c", "safe.directory=*", "-c", "user.name=harness", "-c", "user.email=h@h", "-C", str(repo), *a], capture_output=True, text=True)
for line in open(sys.argv[1]):
    c = line.split()
    if len(c) != 5: continue
    cell = f"{c[0]}/{c[1]}__{c[2]}__{c[3]}__s{c[4]}"; src = f"results/raw/{cell}"; run = ROOT / "runs" / cell
    if os.environ.get("TTC_RESTORE") == "fresh":      # rerun from nothing: only make sure no stale packed copy survives
        if not run.exists(): shutil.rmtree(ROOT / src, ignore_errors=True); print("restore: fresh start, stale packed copy removed:", cell)
        continue
    rj = blob(f"{src}/result.json")
    if run.exists() or rj is None: continue
    res = json.loads(rj)
    if not any(str(k).startswith("llm_error") for k in res.get("stops", {})):
        print("restore: not an interrupted run, left alone:", cell); continue
    lg, rp = blob(f"{src}/logs.tar.gz"), blob(f"{src}/repo.tar.gz")
    if lg is None or rp is None:
        shutil.rmtree(ROOT / src, ignore_errors=True); print("restore: packed logs or repository missing, starting from nothing:", cell); continue
    tmp = ROOT / "runs" / (cell.replace("/", "__") + ".restore"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    for b in (lg, rp):
        tarfile.open(fileobj=io.BytesIO(b)).extractall(tmp, filter="data")
    logs = tmp / "logs"; ck = sorted(logs.glob("ckpt_*.json")); mode = None
    if ck:
        turns = 0
        for f in ck:
            d = json.loads(f.read_text()); turns += d["turns"]
            while d["loop_results"] and str(d["loop_results"][-1]["stop"]).startswith("llm_error"):
                d["loop_results"].pop()
            f.write_text(json.dumps(d))
        if turns == 0:
            shutil.rmtree(tmp); shutil.rmtree(ROOT / src, ignore_errors=True); print("restore: no turn taken before the failure, starting from nothing:", cell); continue
        mode = "checkpoints"
    elif c[3] == "free-restart":
        marks = [json.loads(l) for l in (logs / "dones.jsonl").read_text().splitlines() if l.strip()] if (logs / "dones.jsonl").exists() else []
        done = [m for m in marks if m["stop"] in ("done", "no_tool_calls")]
        if not done:
            shutil.rmtree(tmp); shutil.rmtree(ROOT / src, ignore_errors=True); print("restore: no completed session, starting from nothing:", cell); continue
        calls = [json.loads(l) for l in (logs / "llm_calls.jsonl").read_text().splitlines() if l.strip()]
        (logs / "run_state.json").write_text(json.dumps(dict(t0=min(x["ts"] - x["llm_seconds"] for x in calls), resumes=[])))
        (logs / "restart_from.json").write_text(json.dumps(dict(done_sessions=len(done), reset=cell in RESET_TO_LAST_DONE)))
        nxt = logs / f"agent_s{len(done) + 1}.jsonl"
        if nxt.exists(): nxt.rename(logs / f"agent_s{len(done) + 1}_interrupted.jsonl")
        if cell in RESET_TO_LAST_DONE:
            repo = tmp / "repo"; snap = git(repo, "rev-parse", f"refs/snaps/done_k{len(done)}").stdout.strip()
            git(repo, "rm", "-rq", "--ignore-unmatch", "."); git(repo, "checkout", snap, "--", "."); git(repo, "add", "-A")
            git(repo, "commit", "-qm", f"harness: tree put back to the end of session {len(done)} (the interrupted session left a broken deliverable)")
        mode = f"restart chain continued after {len(done)} sessions" + (" from the last completed session's snapshot" if cell in RESET_TO_LAST_DONE else "")
    else:
        shutil.rmtree(tmp); shutil.rmtree(ROOT / src, ignore_errors=True); print("restore: no checkpoints, starting from nothing:", cell); continue
    for name, key, bad in (("dones.jsonl", "stop", None), ("events.jsonl", "stop", "agent_end")):
        f = logs / name
        if f.exists():
            keep = [l for l in f.read_text().splitlines() if l.strip() and not (str(json.loads(l).get(key, "")).startswith("llm_error") and (bad is None or json.loads(l).get("kind") == bad))]
            f.write_text("".join(l + "\n" for l in keep))
    if not (logs / "run_state.json").exists():
        shutil.rmtree(tmp); shutil.rmtree(ROOT / src, ignore_errors=True); print("restore: no run state, starting from nothing:", cell); continue
    run.parent.mkdir(parents=True, exist_ok=True); tmp.rename(run)
    shutil.rmtree(ROOT / src, ignore_errors=True)        # the finished run is packed afresh
    print(f"restore: {cell}: {mode}")
