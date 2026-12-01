"""Collect budget-free runs from worker branches: for every shard, only that shard's own cells are taken from its branch
(a worker branch also carries stale copies of other shards' partial files from the commit it was started on).
Prints per shard: worker starts, finished cells, and for unfinished cells the marks and calls so far.
usage: python3 scripts/collect_free.py 700-719 780-797 800-812 ..."""
import subprocess, sys, pathlib, json, time, os, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT)
now = time.time()
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, **k)
for spec in sys.argv[1:]:
    lo, hi = (spec.split("-") + [spec])[:2]
    for g in range(int(lo), int(hi) + 1):
        f = ROOT / "shards" / f"g{g}.txt"
        if not f.exists(): continue
        br = f"origin/claude/ttc-g{g}"
        if sh("git", "fetch", "-q", "origin", f"claude/ttc-g{g}").returncode:
            print(f"g{g}: no branch"); continue
        starts = sh("git", "log", "--oneline", br).stdout.count("worker start")
        cells = [l.split() for l in f.read_text().splitlines() if l.strip()]; notes = []; fin = 0
        for c in cells:
            d = f"results/raw/{c[0]}/{c[1]}__{c[2]}__{c[3]}__s{c[4]}"
            if sh("git", "cat-file", "-e", f"{br}:{d}").returncode:
                notes.append(f"{c[3][5:]}/s{c[4]}[not started]"); continue
            same = (ROOT / d / "result.json").exists() and sh("git", "rev-parse", f"{br}:{d}/result.json").stdout.strip() == sh("git", "hash-object", str(ROOT / d / "result.json")).stdout.strip()
            if not same or not (ROOT / d / "logs.tar.gz").exists():       # also replaces a cut-short result by the resumed run's
                shutil.rmtree(ROOT / d, ignore_errors=True)
                subprocess.run(f"git archive {br} {d} | tar x", shell=True)
            if (ROOT / d / "result.json").exists():
                r = json.loads((ROOT / d / "result.json").read_text())
                if not any(str(k).startswith("llm_error") for k in r.get("stops", {})):       # a cut-short result is not a finished run (it may be a stale copy while the run goes on)
                    fin += 1
                    if r.get("resumes"): notes.append(f"{c[3][5:]}/s{c[4]}[finished, resumes={r['resumes']}]")
                    continue
                if not (ROOT / d / "progress.partial.json").exists():
                    notes.append(f"{c[3][5:]}/s{c[4]}[cut short, no progress file]"); continue
            nm = sum(1 for _ in open(ROOT / d / "dones.partial.jsonl")) if (ROOT / d / "dones.partial.jsonl").exists() else 0
            pr = ""
            if (ROOT / d / "progress.partial.json").exists():
                p = json.loads((ROOT / d / "progress.partial.json").read_text()); pr = f", {p['calls']} calls, last {(now - p['last']) / 60:.0f} min ago"
            notes.append(f"{c[3][5:]}/s{c[4]}[{nm} marks{pr}]")
        print(f"g{g}: starts={starts} finished {fin}/{len(cells)}  " + " ".join(notes))
