"""Paired comparisons between continuously sampled methods (same task, same seed, same model and effort).
For each pair: difference in normal-fit score (0-100) at the end of both runs and at matched cost (the smaller of the two
final costs), with a t-interval over (task, seed) pairs and a sign count. Writes results/compare.json."""
import json, math, pathlib, statistics as st, sys, itertools
ROOT = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text()); NORM = S["task_norm"]
D = json.loads((ROOT / "results" / "restart_curve.json").read_text())
T95 = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23, 11: 2.20, 12: 2.18, 13: 2.16, 14: 2.14, 15: 2.13, 16: 2.12, 17: 2.11, 18: 2.10, 19: 2.09, 20: 2.09, 25: 2.06, 30: 2.04}
tq = lambda df: T95.get(df) or (T95[max(k for k in T95 if k <= df)] if df > 1 else 12.71)
ARENA = ("polyharvest", "alqblitz")
COST = {f"{c['task']}/{c['model']}__{c['effort']}__{c['adapt']}__s{c.get('seed', 0)}": c["cost"] for c in S["cells"]} if isinstance(S.get("cells"), list) else {}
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

def effects(model="deepseek-v4.1-flash", effort="high", base="open", budget=None, tasks=None, group=None):
    """Method effects with task fixed effects (ordinary least squares on the normal-fit score, 0-100), every run used.
    budget=None scores each run at its end; otherwise at that cumulative cost (runs that ended earlier keep their final score)."""
    import numpy as np
    if budget is None:      # final scores come from the stored evaluation of every run (also those whose repository was too large to keep)
        rows = [(c["adapt"], c["task"], 100 * c["pct"], c["cost"]) for c in S["cells"] if (c["model"], c["effort"]) == (model, effort) and c.get("pct") is not None
                and (c["adapt"] in ("single", "relay") or "open" in c["adapt"]) and (not tasks or c["task"] in tasks) and not (c["task"] in ARENA and c.get("arena_elo") is None)]
    else:
      rows = [(a, t, at(p, budget), p[-1][0]) for (m, e, a, t, s), p in runs.items() if (m, e) == (model, effort) and (not tasks or t in tasks) and not __import__('re').match(r'(restart|long)\d+$', a)]
    if group: rows = [(group.get(r[0], r[0]),) + tuple(r[1:]) for r in rows]
    ms = [base] + sorted({r[0] for r in rows} - {base}); ts = sorted({r[1] for r in rows})
    X = np.zeros((len(rows), len(ts) + len(ms) - 1)); y = np.array([r[2] for r in rows])
    for i, r in enumerate(rows):
        X[i, ts.index(r[1])] = 1
        if r[0] != base: X[i, len(ts) + ms.index(r[0]) - 1] = 1
    beta, *_ = np.linalg.lstsq(X, y, rcond=None); res = y - X @ beta; df = len(rows) - X.shape[1]
    cov = (res @ res / df) * np.linalg.pinv(X.T @ X); out = []
    for j, mth in enumerate(ms[1:]):
        b, se = beta[len(ts) + j], math.sqrt(cov[len(ts) + j, len(ts) + j]); rr = [r for r in rows if r[0] == mth]
        out.append(dict(method=mth, n=len(rr), effect=round(b, 1), lo=round(b - 1.98 * se, 1), hi=round(b + 1.98 * se, 1), cost=round(st.median(r[3] for r in rr), 3)))
    return dict(base=base, n_base=sum(r[0] == base for r in rows), cost_base=round(st.median([r[3] for r in rows if r[0] == base] or [0]), 3), resid_sd=round(math.sqrt(res @ res / df), 1), df=df, effects=out)
if __name__ == "__main__":
    full = {}
    for eff in ("high", "low"):
        for b in (None, 0.1, 0.2, 0.4):
            E = effects(effort=eff, budget=b); full[f"{eff}|{b or 'end'}"] = E
            print(f"\n{eff} effort, scored at {'end' if not b else '$%.2f' % b}; baseline open (n={E['n_base']}, median ${E['cost_base']}); residual sd {E['resid_sd']}, df {E['df']}")
            for x in sorted(E["effects"], key=lambda x: -x["effect"]):
                print(f"  {x['method']:20s} n={x['n']:2d} {x['effect']:+6.1f} [{x['lo']:+6.1f},{x['hi']:+6.1f}]  median ${x['cost']}")
    (ROOT / "results" / "effects.json").write_text(json.dumps(full, indent=1))

    GROUP = {**{a: "idea tournament" for a in ("plan-open", "plan-s-open", "plan-tool-open", "plan2-s-open", "plan2-l-open", "plan2-tool-open")},
             **{a: "delegation" for a in ("sub-avail-open", "sub-enc-open", "orch-open")}, "swarm3-open": "swarm of 3", "swarm3-notalk-open": "swarm of 3", "open-push": "keep going", "open-continue": "keep going"}
    con = {}
    def C(name, a, b, **kw):
        for eff in ("high", "low"):
            E = effects(effort=eff, base=b, **kw); x = next((x for x in E["effects"] if x["method"] == a), None)
            if x and E["n_base"]:
                con[f"{name}|{eff}"] = dict(a=a, b=b, n_a=x["n"], n_b=E["n_base"], effect=x["effect"], lo=x["lo"], hi=x["hi"], cost_a=x["cost"], cost_b=E["cost_base"])
                print(f"{eff:4s} {name:34s} {a} (n={x['n']}, ${x['cost']}) - {b} (n={E['n_base']}, ${E['cost_base']}): {x['effect']:+.1f} [{x['lo']:+.1f},{x['hi']:+.1f}]")
    print()
    C("more turns (stops by itself)", "open", "single"); C("say continue", "open-continue", "open"); C("coaching on top of continue", "open-push", "open-continue")
    C("fresh memory instead", "relay", "open-push"); C("message board", "swarm3-open", "swarm3-notalk-open"); C("six agents instead of three", "swarm6-open", "swarm3-open")
    C("keep going vs stopping", "keep going", "open", group=GROUP); C("idea tournament vs keep going", "idea tournament", "keep going", group=GROUP)
    C("delegation vs keep going", "delegation", "keep going", group=GROUP); C("swarm of 3 vs keep going", "swarm of 3", "keep going", group=GROUP); C("swarm of 6 vs keep going", "swarm6-open", "keep going", group=GROUP)
    C("relay vs keep going", "relay", "keep going", group=GROUP)
    con_all = dict(con); con.clear(); NOLP = [t for t in NORM if t != "logpress"]; print("\nwithout logpress")
    _C = C
    def C(name, a, b, **kw): _C(name, a, b, tasks=NOLP, **kw)
    C("more turns (stops by itself)", "open", "single"); C("say continue", "open-continue", "open"); C("coaching on top of continue", "open-push", "open-continue")
    C("fresh memory instead", "relay", "open-push"); C("message board", "swarm3-open", "swarm3-notalk-open"); C("six agents instead of three", "swarm6-open", "swarm3-open")
    C("keep going vs stopping", "keep going", "open", group=GROUP); C("idea tournament vs keep going", "idea tournament", "keep going", group=GROUP)
    C("delegation vs keep going", "delegation", "keep going", group=GROUP); C("swarm of 3 vs keep going", "swarm of 3", "keep going", group=GROUP); C("swarm of 6 vs keep going", "swarm6-open", "keep going", group=GROUP)
    C("relay vs keep going", "relay", "keep going", group=GROUP)
    full["contrasts_without_logpress"] = dict(con); con = con_all
    full["contrasts"] = con; (ROOT / "results" / "effects.json").write_text(json.dumps(full, indent=1))
    # the same comparison on the blind judge's rubric score (0-100, all eight tasks), against the pooled keep-going sessions
    import numpy as np
    rows = [(GROUP.get(c["adapt"], c["adapt"]), c["task"], 100 * c["judge"]) for c in S["cells"] if c["model"] == "deepseek-v4.1-flash" and c["effort"] == "high" and c.get("judge") is not None and (c["adapt"] in ("single", "relay") or "open" in c["adapt"])]
    ms = ["keep going"] + sorted({r[0] for r in rows} - {"keep going"}); ts = sorted({r[1] for r in rows})
    X = np.zeros((len(rows), len(ts) + len(ms) - 1)); y = np.array([r[2] for r in rows])
    for i, r in enumerate(rows):
        X[i, ts.index(r[1])] = 1
        if r[0] != "keep going": X[i, len(ts) + ms.index(r[0]) - 1] = 1
    b, *_ = np.linalg.lstsq(X, y, rcond=None); res = y - X @ b; df = len(rows) - X.shape[1]; cov = (res @ res / df) * np.linalg.pinv(X.T @ X)
    print("\njudge score (0-100), against keep-going sessions")
    full["judge"] = {}
    for j, m in enumerate(ms[1:]):
        e, se = b[len(ts) + j], math.sqrt(cov[len(ts) + j, len(ts) + j]); full["judge"][m] = dict(n=sum(r[0] == m for r in rows), effect=round(e, 1), lo=round(e - 1.98 * se, 1), hi=round(e + 1.98 * se, 1))
        print(f"  {m:18s} {full['judge'][m]}")
    (ROOT / "results" / "effects.json").write_text(json.dumps(full, indent=1))
