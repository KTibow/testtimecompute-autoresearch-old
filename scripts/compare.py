"""Paired comparisons between continuously sampled methods (same task, same seed, same model and effort).
For each pair: difference in normal-fit score (0-100) at the end of both runs and at matched cost (the smaller of the two
final costs), with a t-interval over (task, seed) pairs and a sign count. Writes results/compare.json."""
import json, math, pathlib, statistics as st, sys, itertools
ROOT = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text()); NORM = S["task_norm"]
D = json.loads((ROOT / "results" / "restart_curve.json").read_text())
T95 = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23, 11: 2.20, 12: 2.18, 13: 2.16, 14: 2.14, 15: 2.13, 16: 2.12, 17: 2.11, 18: 2.10, 19: 2.09, 20: 2.09, 25: 2.06, 30: 2.04}
tq = lambda df: T95.get(df) or (T95[max(k for k in T95 if k <= df)] if df > 1 else 12.71)
cdf = lambda t, u: 100 * 0.5 * (1 + math.erf(((u - NORM[t][0]) / (NORM[t][1] or 1)) / math.sqrt(2)))
runs = {}
for v in D.values():
    if "error" in v or not v.get("points") or "adapt" not in v or v["points"][0].get("unit") is None:
        continue
    pts = sorted(v["points"], key=lambda p: p["cost"])
    runs[(v["model"], v["effort"], v["adapt"], v["task"], v["seed"])] = [(p["cost"], cdf(v["task"], p["unit"])) for p in pts]
def at(pts, c):
    y = 0.0
    for cost, s in pts:
        if cost <= c * 1.0001: y = s
    return y
def summ(ds):
    n = len(ds)
    if n < 2: return dict(n=n, mean=ds[0] if ds else None)
    m, sd = st.mean(ds), st.stdev(ds); h = tq(n - 1) * sd / math.sqrt(n)
    return dict(n=n, mean=round(m, 1), lo=round(m - h, 1), hi=round(m + h, 1), wins=sum(d > 0 for d in ds), losses=sum(d < 0 for d in ds))
def compare(model, effort, a, b, tasks=None):
    end, matched, cost = [], [], []
    for (m, e, ad, t, s), pa in runs.items():
        if (m, e, ad) != (model, effort, a) or (tasks and t not in tasks): continue
        pb = runs.get((m, e, b, t, s))
        if not pb: continue
        end.append(pa[-1][1] - pb[-1][1]); c = min(pa[-1][0], pb[-1][0]); matched.append(at(pa, c) - at(pb, c)); cost.append(pa[-1][0] / pb[-1][0])
    return dict(a=a, b=b, model=model, effort=effort, end=summ(end), matched=summ(matched), cost_ratio=round(math.exp(st.mean(map(math.log, cost))), 2) if cost else None)
if __name__ == "__main__":
    meths = sorted({k[2] for k in runs if k[2] == "relay" or "open" in k[2]})
    out = []
    for model, effort in sorted({k[:2] for k in runs}):
        ms = [m for m in meths if any(k[:3] == (model, effort, m) for k in runs)]
        for a, b in itertools.permutations(ms, 2):
            if b not in ("open", "open-continue", "open-push", "relay", "swarm3-open", "plan2-s-open") or (a in ("open", "open-continue", "open-push", "relay", "swarm3-open", "plan2-s-open") and a > b):
                continue
            r = compare(model, effort, a, b)
            if r["end"]["n"] >= 3: out.append(r)
    (ROOT / "results" / "compare.json").write_text(json.dumps(out, indent=1))
    for r in out:
        e, m = r["end"], r["matched"]
        print(f'{r["model"][:8]} {r["effort"]:4s} {r["a"]:20s} - {r["b"]:14s} n={e["n"]:2d}  end {e["mean"]:+6.1f} [{e["lo"]:+6.1f},{e["hi"]:+6.1f}] {e["wins"]}W/{e["losses"]}L   matched {m["mean"]:+6.1f} [{m["lo"]:+6.1f},{m["hi"]:+6.1f}]  cost x{r["cost_ratio"]}')
