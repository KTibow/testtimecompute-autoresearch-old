"""Second budget rule for the pre-registered swarm experiments: matched WEIGHTED TOKENS (Zanichelli and Leech: output 100% +
unique input 23% + total input 2%). For each arm: its mean weighted tokens W; the mean score of the hidden single
sessions read off their snapshot curves at W (results/restart_curve.json); the difference; and lambda =
ln(X / b) / ln N, where X is the weighted-token budget at which the single-session curve reaches the team's mean
score and b = W / N. Also the hidden score of the best single member of isolated-attempt arms (their team rule).
usage: python3 scripts/swarm_matched.py [task ...]"""
import json, pathlib, statistics as st, math, sys, tarfile, tempfile, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
REF = ["open", "open-continue", "open-push"]
TEAMS = {"swarm3-open": 3, "swarm3-notalk-open": 3, "swarm3-b112": 3, "swarm6-open": 6, "iso3-open": 3, "islands3": 3, "orch-336": 3, "orch-b336": 3, "orch-open": 3, "restart8": 1, "restart8-b": 1, "single-b336": 1, "single-1344": 1}
PRE = "deepseek-v4.1-flash__high__"
wt = lambda u: u["completion_tokens"] + 0.23 * (u["prompt_tokens"] - u["cached_est"]) + 0.02 * u["prompt_tokens"]
curve = json.loads((ROOT / "results" / "restart_curve.json").read_text())

def single_curve(task):
    """List of per-run step functions [(wtok, score)], for the hidden single sessions with snapshots."""
    out = []
    for k, v in curve.items():
        t, cell = k.split("/")
        if t == task and cell.startswith(PRE) and cell[len(PRE):].rsplit("__s", 1)[0] in REF and v["points"]:
            out.append([(p["wtok"], p["unit"]) for p in v["points"]])
    return out
def at(runs, w):
    vals = []
    for pts in runs:
        v = [u for x, u in pts if x <= w]
        vals.append(v[-1] if v else 0.0)          # beyond a run's end its final score is carried forward
    return st.mean(vals) if vals else None
def invert(runs, target):
    grid = sorted({x for pts in runs for x, _ in pts})
    for x in grid:
        if at(runs, x) >= target:
            return x
    return None

def best_member(d, task):
    """Hidden score of each attemptK/ directory in the packed repository of an isolated-attempt run."""
    from ttc.runner import evaluate
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bm_"))
    try:
        with tarfile.open(d / "repo.tar.gz") as t:
            t.extractall(tmp, filter="data")
        return [evaluate(task, a).get("score", 0.0) for a in sorted((tmp / "repo").glob("attempt[0-9]*"))]
    except Exception as e:
        return []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

for task in sys.argv[1:] or ["heilbronn", "logpress"]:
    runs = single_curve(task)
    if not runs:
        print(task, "no single-session curves"); continue
    ends = [pts[-1][0] for pts in runs]
    print(f"== {task}: {len(runs)} single-session curves, mean weighted tokens at the end {st.mean(ends) / 1e6:.2f}M, mean final score {at(runs, 1e18):.3f}")
    for arm, N in TEAMS.items():
        cells = sorted((ROOT / "results" / "raw" / task).glob(f"{PRE}{arm}__s*/result.json"))
        R = [json.loads(f.read_text()) for f in cells]
        R = [r for r in R if not any(str(k).startswith("llm_error") for k in r.get("stops", {}))]
        if not R: continue
        W = st.mean(wt(r["usage"]) for r in R); S = st.mean(r["score"] for r in R)
        ref = at(runs, W); line = f"{arm:20s} n={len(R):2d} W={W / 1e6:5.2f}M score {S:.3f}  single at W {ref:.3f}  diff {S - ref:+.3f}"
        if N > 1:
            X = invert(runs, S); b = W / N
            line += f"  lambda {math.log(X / b) / math.log(N):.2f}" if X and X > 0 else "  lambda undefined (team mean above the single curve)"
        if arm in ("iso3-open", "islands3"):
            bm = [max(m) for m in (best_member(f.parent, task) for f in cells) if m]
            if bm: line += f"  best member (hidden) mean {st.mean(bm):.3f}" + (f", cracked {sum(x > 4 for x in bm)}/{len(bm)}" if task == "logpress" else "")
        print(line)
