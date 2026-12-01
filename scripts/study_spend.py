"""Study's own request count and actual charges per hour, summed over worker branches.
Exact where a worker pushes its charge record (results/raw/_workers/gN.spend.json: 10-minute buckets of calls, failed
calls and API-reported cost, written by scripts/pack.py from the client's record). For older workers without it, an
ESTIMATE: every commit on the branch carries each run's calls so far (progress.partial.json or result.json), so calls per
interval are known to about 7 minutes; cost = calls x the mean API-reported cost per call in finished runs' ledgers.
Failed calls are not in those counts.
usage: python3 scripts/study_spend.py 840-853 860-865 870-873 [--since 2026-12-01T17:45]"""
import subprocess, sys, json, pathlib, os, collections, time, calendar, glob, tarfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT)
def sh(*a): return subprocess.run(a, capture_output=True, text=True)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
since = calendar.timegm(time.strptime(sys.argv[sys.argv.index("--since") + 1], "%Y-%m-%dT%H:%M")) if "--since" in sys.argv else 0
exact, est = collections.defaultdict(lambda: [0, 0, 0.0]), collections.defaultdict(float)      # hour -> [calls, failed, cost] ; hour -> calls
per_call = []
for f in glob.glob("results/raw/logpress/*__free-*/logs.tar.gz"):          # API-reported cost per call after `since`, finished runs
    try:
        for l in tarfile.open(f).extractfile("logs/llm_calls.jsonl").read().decode().splitlines():
            c = json.loads(l)
            if c["ts"] >= max(since, 1) and c["ts"] > time.time() - 30 * 3600: per_call.append(c.get("cost_discounted", 0) or 0)
    except Exception:
        pass
pc = sum(per_call) / len(per_call) if per_call else 0.00027
workers = []
for spec in args:
    lo, hi = (spec.split("-") + [spec])[:2]
    for g in range(int(lo), int(hi) + 1):
        br = f"origin/claude/ttc-g{g}"
        if not (ROOT / "shards" / f"g{g}.txt").exists() or sh("git", "fetch", "-q", "origin", f"claude/ttc-g{g}").returncode: continue
        sp = sh("git", "show", f"{br}:results/raw/_workers/g{g}.spend.json")
        if sp.returncode == 0:
            for b, (n, nf, cost) in json.loads(sp.stdout).items():
                if int(b) >= since: h = int(b) // 3600 * 3600; exact[h][0] += n; exact[h][1] += nf; exact[h][2] += cost
            workers.append((g, "exact")); continue
        cells = [l.split() for l in (ROOT / "shards" / f"g{g}.txt").read_text().splitlines() if l.strip()]
        dirs = [f"results/raw/{c[0]}/{c[1]}__{c[2]}__{c[3]}__s{c[4]}" for c in cells]
        commits = [l.split() for l in sh("git", "log", "--reverse", "--format=%H %ct", br, "--", "results/raw").stdout.splitlines()]
        prev = None
        for h, ct in commits:
            ct = int(ct); tot = 0
            for d in dirs:
                r = sh("git", "show", f"{h}:{d}/progress.partial.json")
                if r.returncode == 0: tot += json.loads(r.stdout)["calls"]; continue
                r = sh("git", "show", f"{h}:{d}/result.json")
                if r.returncode == 0: tot += json.loads(r.stdout)["usage"]["calls"]
            if prev is not None and tot > prev[1] and ct >= since:
                est[(prev[0] + ct) // 2 // 3600 * 3600] += tot - prev[1]       # the interval's calls go to the hour of its midpoint
            prev = (ct, tot) if prev is None or tot >= prev[1] else prev
        workers.append((g, "estimated"))
print("workers:", " ".join(f"g{g}:{m}" for g, m in workers)); print(f"mean API-reported cost per call in finished runs' ledgers: ${pc:.6f} (n={len(per_call)})")
for h in sorted(set(exact) | set(est)):
    n, nf, cost = exact[h]; e = est[h]
    print(time.strftime("%d %b %H:00", time.gmtime(h)), f"exact: {n} calls ({nf} failed) ${cost:.2f} | estimated: {e:.0f} calls ${e * pc:.2f} | total {(n + e) / 60:.0f} req/min, ${cost + e * pc:.2f}/h")
