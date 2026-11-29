"""Pack finished cells from runs/ into results/raw/ (small, committable): result.json, judge.json, logs.tar.gz, repo.tar.gz."""
import pathlib, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
n = 0
for d in sorted((ROOT / "runs").glob("*/*__s*")):
    if not (d / "result.json").exists():
        continue
    out = ROOT / "results" / "raw" / d.parent.name / d.name
    out.mkdir(parents=True, exist_ok=True)
    for f in ("result.json", "judge.json"):
        if (d / f).exists():
            shutil.copy(d / f, out / f)
    if not (out / "logs.tar.gz").exists():
        subprocess.run(["tar", "czf", str(out / "logs.tar.gz"), "-C", str(d), "logs"] + (["logs_judge"] if (d / "logs_judge").exists() else []), check=False)
    if not (out / "repo.tar.gz").exists():
        # final repository incl. git history; skip files > 1 MB and build junk
        big = subprocess.run(f"cd {d}/repo && find . -type f -size +1M", shell=True, capture_output=True, text=True).stdout.split()
        ex = sum([["--exclude", b] for b in big + ["./target", "__pycache__"]], [])
        subprocess.run(["tar", "czf", str(out / "repo.tar.gz"), "-C", str(d)] + ex + ["repo"], check=False)
        if (out / "repo.tar.gz").stat().st_size > 3_000_000:
            (out / "repo.tar.gz").unlink(); (out / "repo_too_large.txt").write_text("omitted")
    n += 1
print("packed", n)
