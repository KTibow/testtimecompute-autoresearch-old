"""Pack finished cells from runs/ into results/raw/ (small, committable): result.json, judge.json, logs.tar.gz, repo.tar.gz."""
import pathlib, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
n = 0
for d in sorted((ROOT / "runs").glob("*/*__s*")):
    out = ROOT / "results" / "raw" / d.parent.name / d.name
    if not (d / "result.json").exists():
        # a run still in progress: keep the scores logged at each `done` so far (budget-free arms), so a lost machine loses less
        try:        # liveness of a run in progress: model calls so far per agent and the time of the last one
            import json, collections
            cs = [json.loads(l) for l in (d / "logs" / "llm_calls.jsonl").read_text().splitlines() if l.strip()]
            out.mkdir(parents=True, exist_ok=True)
            (out / "progress.partial.json").write_text(json.dumps(dict(calls=len(cs), by_agent=collections.Counter(c["role"] for c in cs), first=min(c["ts"] for c in cs), last=max(c["ts"] for c in cs), cost=sum(c["cost_official"] for c in cs))))
        except Exception:
            pass
        if (d / "logs" / "dones.jsonl").exists():
            out.mkdir(parents=True, exist_ok=True); shutil.copy(d / "logs" / "dones.jsonl", out / "dones.partial.jsonl")
        continue
    out.mkdir(parents=True, exist_ok=True)
    (out / "dones.partial.jsonl").unlink(missing_ok=True); (out / "progress.partial.json").unlink(missing_ok=True)
    for f in ("result.json", "judge.json"):
        if (d / f).exists():
            shutil.copy(d / f, out / f)
    if not (out / "logs.tar.gz").exists():
        subprocess.run(["tar", "czf", str(out / "logs.tar.gz"), "-C", str(d), "logs"] + (["logs_judge"] if (d / "logs_judge").exists() else []), check=False)
    if not (out / "members.tar.gz").exists() and list(d.glob("member[0-9]*")):
        # independent teams: every member's private tree (git history included, large files and build output left out)
        mb = sorted(p.name for p in d.glob("member[0-9]*"))
        subprocess.run(["tar", "czf", str(out / "members.tar.gz"), "-C", str(d), "--exclude", "target", "--exclude", "__pycache__", "--exclude", "samples"] + mb, check=False)
        if (out / "members.tar.gz").stat().st_size > 60_000_000:
            (out / "members.tar.gz").unlink(); (out / "members_too_large.txt").write_text("omitted")
    if not (out / "repo.tar.gz").exists():
        # final repository incl. git history; skip working-tree files > 1 MB (not git objects) and build junk
        big = subprocess.run(f"cd {d}/repo && find . -path ./.git -prune -o -type f -size +1M -print", shell=True, capture_output=True, text=True).stdout.split()
        ex = sum([["--exclude", b] for b in big + ["./target", "__pycache__"]], [])
        subprocess.run(["tar", "czf", str(out / "repo.tar.gz"), "-C", str(d)] + ex + ["repo"], check=False)
        if (out / "repo.tar.gz").stat().st_size > 3_000_000:
            # large archives are loose git objects of near-identical snapshots: pack them with deltas and keep everything
            (out / "repo.tar.gz").unlink()
            subprocess.run(["git", "-c", "safe.directory=*", "-C", str(d / "repo"), "gc", "-q", "--prune=never"], check=False, capture_output=True)
            subprocess.run(["tar", "czf", str(out / "repo.tar.gz"), "-C", str(d)] + ex + ["repo"], check=False)
        if (out / "repo.tar.gz").stat().st_size > 40_000_000:
            # still too large to commit: keep the git history and snapshots, drop the working-tree files (recoverable with git checkout)
            (out / "repo.tar.gz").unlink()
            subprocess.run(["tar", "czf", str(out / "repo.tar.gz"), "-C", str(d), "repo/.git"], check=False)
            (out / "repo_git_only.txt").write_text("working tree omitted; restore with git checkout")
        if (out / "repo.tar.gz").stat().st_size > 90_000_000:
            (out / "repo.tar.gz").unlink(); (out / "repo_too_large.txt").write_text("omitted")
    n += 1
# the worker's own charge record, in 10-minute buckets: {bucket start: [requests, failed requests, API-reported cost]}
import os, json, collections
sf = ROOT / "runs" / "spend_window.jsonl"
if sf.exists() and os.environ.get("TTC_SHARD"):
    b = collections.defaultdict(lambda: [0, 0, 0.0])
    for l in sf.read_text().splitlines():
        try:
            r = json.loads(l); k = str(int(r[0]) // 600 * 600); b[k][0] += 1; b[k][1] += int(r[2]) if len(r) > 2 else 0; b[k][2] += r[1]
        except Exception:
            pass
    (ROOT / "results" / "raw" / "_workers").mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "raw" / "_workers" / (os.environ["TTC_SHARD"] + ".spend.json")).write_text(json.dumps(b))
print("packed", n)
