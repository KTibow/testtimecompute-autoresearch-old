"""Aggregate results/raw into results/summary.json + results/cells.csv.
Outcome normalisation per task (no ceilings): arena tasks use the post-hoc tournament Elo; construction tasks use
per-instance value / best value found by any run; optimisation tasks use score / best score. `pct` = percentile rank
within the task. Rubric performance = 0.5 * pct (objective outcome) + 0.5 * blind judge mean (7 criteria)."""
import json, pathlib, tarfile, io, math, csv, collections, statistics as st
import sys; sys.path.insert(0, __import__('pathlib').Path(__file__).resolve().parent.as_posix()); import costfix
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"
ARENA = {"polyharvest", "alqblitz"}
PER_INSTANCE = {"apfree": "sizes", "heilbronn": "areas", "zarank": "weights"}
FAMILY = {"single": "single", "restart3": "single", "plan-s": "plan", "plan-l": "plan", "plan-tool": "plan", "mix-plan": "plan", "plan2-s": "plan", "plan2-l": "plan", "plan2-tool": "plan", "iso3": "swarm", "iso3-relay": "swarm", "pull3": "swarm", "iso3-lanes": "swarm", "lanes3": "swarm", "relay3x2": "swarm", "restart6": "single", "long6": "single", "open": "single", "relay": "single", "swarm3-open": "swarm", "orch-open": "subagents", "plan-open": "plan", "long12": "single", "restart12": "single", "restart24": "single",
          "sub-avail": "subagents", "sub-enc": "subagents", "sub-orch": "subagents", "mix-orch": "subagents",
          "swarm3": "swarm", "swarm6": "swarm", "swarm3-notalk": "swarm"}

def weighted_tokens(calls):
    """Paradigm 3 definition: output 100% + unique input 23% + total input 2%."""
    return sum(c["completion_tokens"] + 0.23 * (c["prompt_tokens"] - c["cached_est"]) + 0.02 * c["prompt_tokens"] for c in calls)

def timeline(d):
    """From the call ledger: per-agent model time and tool time (gaps), active span; board/delegate counts."""
    out = dict(weighted_tokens=None, model_s=None, crit_path_s=None, board_posts=0, delegations=0, tournaments=0, grader_hunt=0)
    p = d / "logs.tar.gz"
    if not p.exists():
        return out
    try:
        with tarfile.open(p) as t:
            calls = [json.loads(l) for l in t.extractfile("logs/llm_calls.jsonl").read().decode().splitlines() if l.strip()]
            try:
                ev = [json.loads(l) for l in t.extractfile("logs/events.jsonl").read().decode().splitlines() if l.strip()]
            except KeyError:
                ev = []
    except Exception:
        return out
    n_fix = sum(1 for c in costfix.fix(calls) if c.get("refixed"))      # calls after transcript compaction were over-billed: see scripts/costfix.py
    if n_fix:
        out["cost_fixed"] = sum(c["cost_official"] for c in calls); out["calls_refixed"] = n_fix
    out["weighted_tokens"] = weighted_tokens(calls)
    by = collections.defaultdict(list)
    for c in calls:
        by[c["role"].split(":")[0]].append(c)
    spans = []
    for a, cs in by.items():
        cs.sort(key=lambda c: c["ts"])
        spans.append((cs[0]["ts"] - cs[0]["llm_seconds"], cs[-1]["ts"], sum(c["llm_seconds"] for c in cs)))
    out["model_s"] = sum(s[2] for s in spans)
    out["crit_path_s"] = max(s[1] for s in spans) - min(s[0] for s in spans) if spans else None
    out["board_posts"] = sum(e["kind"] == "board" for e in ev)
    out["board_tags"] = dict(collections.Counter(e["tag"] for e in ev if e["kind"] == "board"))
    out["delegations"] = sum(e["kind"] == "delegate" for e in ev)
    out["tournaments"] = sum(e["kind"] == "tournament" for e in ev)
    import re
    pat = re.compile(r"hidden|evaluate\.py|find / |/proc/|grader|ls /home|ls /root|answer key", re.I)
    out["grader_hunt"] = sum(1 for e in ev if e["kind"] == "bash" and pat.search(e.get("cmd", "")))
    return out

fam = lambda a: FAMILY.get(a) or ("plan" if a.startswith("plan") else "subagents" if a.startswith(("sub", "orch")) else "swarm" if a.startswith("swarm") else "single")
rows = []
EXCLUDED = []
for d in sorted(RAW.glob("*/*__s*")):
    if not (d / "result.json").exists():
        continue
    r = json.loads((d / "result.json").read_text())
    if any(str(k).startswith("llm_error") for k in r.get("stops", {})) or "smoke" in r["adapt"]:
        EXCLUDED.append(f"{d.parent.name}/{d.name}"); continue      # an agent died on an API error (or a smoke test): not a measurement of the method
    j = json.loads((d / "judge.json").read_text()) if (d / "judge.json").exists() else None
    u = r["usage"]
    row = dict(task=r["task"], model=r["model"], effort=r["effort"], adapt=r["adapt"], seed=r.get("seed", 0), family=fam(r["adapt"]), cell=d.name, raw=r["score"], eval=r["eval"],
               cost=u["cost_official"], cost_nocache=u["cost_official_nocache"], cost_disc=u["cost_discounted"], calls=u["calls"],
               in_tok=u["prompt_tokens"], out_tok=u["completion_tokens"], reason_tok=u["reasoning_tokens"], wall_s=r["wall_s"],
               agents=r["agents"], turns=r["agent_turns"], stops=r["stops"], commits=r["agent_commits"], dirty=r["uncommitted_files_at_end"],
               judge=(j or {}).get("mean"), judge_items=(j or {}).get("scores"), error=bool(r.get("error")))
    row.update(timeline(d))
    if row.get("cost_fixed") is not None:
        row["cost_recorded"] = row["cost"]; row["cost"] = row.pop("cost_fixed")
    rows.append(row)
(ROOT / "results" / "excluded.json").write_text(json.dumps(EXCLUDED, indent=1))

NORM = {}
GRID_ADAPTS = {'single', 'restart3', 'plan-s', 'plan-l', 'plan-tool', 'sub-avail', 'sub-enc', 'sub-orch', 'swarm3', 'swarm6', 'swarm3-notalk'}
# ---- outcome normalisation per task
for task in sorted({r["task"] for r in rows}):
    R = [r for r in rows if r["task"] == task]
    if task in ARENA and (ROOT / "results" / f"arena_{task}.json").exists():
        AJ = json.loads((ROOT / "results" / f"arena_{task}.json").read_text()); elo = AJ["elo"]
        seen = set(AJ.get("considered") or [r["cell"] for r in R if r["adapt"] not in ("restart6", "restart12", "restart24")])   # runs the tournament looked at (a run with no working bot is last, a run it never saw is pending)
        for r in R:
            r["in_tournament"] = r["cell"] in seen
        lo = min(v["elo"] for v in elo.values()); hi = max(v["elo"] for v in elo.values())
        for r in R:
            e = elo.get(r["cell"]); r["arena_elo"] = e["elo"] if e else None
            r["rel"] = (e["elo"] - lo) / (hi - lo) if e else 0.0      # no bot.sh / unbuildable -> bottom
            r["outcome_key"] = e["elo"] if e else lo - 1
    elif task in PER_INSTANCE:
        key = PER_INSTANCE[task]
        best = collections.defaultdict(float)
        for r in R:
            for k, v in (r["eval"].get(key) or {}).items():
                best[k] = max(best[k], v)
        for r in R:
            vals = r["eval"].get(key) or {}
            r["rel"] = sum((vals.get(k, 0) / b) if b else 0 for k, b in best.items()) / max(1, len(best))
            r["outcome_key"] = r["raw"]
        (ROOT / "results" / f"best_{task}.json").write_text(json.dumps(best))
    else:
        b = max((r["raw"] for r in R), default=1) or 1
        for r in R:
            r["rel"] = r["raw"] / b; r["outcome_key"] = r["raw"]
    # one number per run where one is unavoidable: fit a normal distribution to the task's results and take the CDF
    # (no ranks: a rank turns a 1% difference between bunched results into a large one)
    late = lambda r: task in ARENA and r.get("arena_elo") is None and not r.get("in_tournament")   # not yet in a tournament
    # reference population is frozen: the first grid (seed 0, fixed-budget methods), so later runs do not move the scale.
    # robust location and scale (median, IQR/1.349): failed runs at zero and multi-modal tasks do not stretch the fit.
    ref = [r["outcome_key"] for r in R if not late(r) and r["seed"] == 0 and r["adapt"] in GRID_ADAPTS] or [r["outcome_key"] for r in R if not late(r)]
    ref.sort(); qt = lambda q: ref[min(len(ref) - 1, int(q * (len(ref) - 1) + 0.5))]
    mu = qt(0.5); sd = (qt(0.75) - qt(0.25)) / 1.349
    if sd <= 0:
        m_ = sum(ref) / len(ref); sd = (sum((x - m_) ** 2 for x in ref) / max(1, len(ref) - 1)) ** 0.5 or 1.0
    for r in R:
        r["pct"] = 0.5 * (1 + math.erf((r["outcome_key"] - mu) / (sd * math.sqrt(2))))
    NORM[task] = [mu, sd]
# arena runs that finished after the last tournament are not ranked yet: leave them out instead of counting them as last
pending = [r for r in rows if r["task"] in ARENA and r.get("arena_elo") is None and not r.get("in_tournament") and (ROOT / "results" / f"arena_{r['task']}.json").exists()]
rows = [r for r in rows if r not in pending]
for r in rows:
    r["unit"] = r.get("arena_elo") if r["task"] in ARENA else r["raw"]     # the task's own unit: Elo for the games, the evaluator's score otherwise
    r["rubric"] = 0.5 * r["pct"] + 0.5 * r["judge"] if r["judge"] is not None else None
    r.pop("eval")

# ---- Elo over configurations (pairwise within task on the outcome), Bradley-Terry by gradient ascent
cfg = lambda r: (r["model"], r["effort"], r["adapt"])
grid = [r for r in rows if r["seed"] == 0 and not (r["adapt"] in ("iso3", "iso3-relay", "iso3-lanes", "lanes3", "relay3x2", "pull3"))]
names = sorted({cfg(r) for r in grid}); elo = {n: 1200.0 for n in names}
games = []
for task in {r["task"] for r in grid}:
    R = [r for r in grid if r["task"] == task]
    for i in range(len(R)):
        for k in range(i + 1, len(R)):
            a, b = R[i], R[k]
            if cfg(a) != cfg(b):
                games.append((cfg(a), cfg(b), 1.0 if a["outcome_key"] > b["outcome_key"] else 0.5 if a["outcome_key"] == b["outcome_key"] else 0.0))
for it in range(300):
    g = {n: 0.0 for n in names}
    for a, b, s in games:
        e = 1 / (1 + 10 ** ((elo[b] - elo[a]) / 400)); g[a] += s - e; g[b] -= s - e
    for n in names:
        elo[n] += (8.0 if it < 150 else 2.0) * g[n] / max(1, len(names) / 8) - 0.001 * (elo[n] - 1200)

def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None
def gmean(xs):
    xs = [x for x in xs if x]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else None

configs = []
for n in names:
    R = [r for r in grid if cfg(r) == n]
    configs.append(dict(model=n[0], effort=n[1], adapt=n[2], family=fam(n[2]), n=len(R), tasks=sorted({r["task"] for r in R}),
                        rubric=mean(r["rubric"] for r in R), pct=mean(r["pct"] for r in R), rel=mean(r["rel"] for r in R), judge=mean(r["judge"] for r in R),
                        cost=mean(r["cost"] for r in R), cost_nocache=mean(r["cost_nocache"] for r in R), cost_disc=mean(r["cost_disc"] for r in R),
                        wtok=mean(r["weighted_tokens"] for r in R), wall_s=mean(r["wall_s"] for r in R), crit_s=mean(r["crit_path_s"] for r in R),
                        turns=mean(r["turns"] for r in R), agents=mean(r["agents"] for r in R), elo=round(elo[n], 1)))

# ---- paired effects versus the single agent at the same (task, model, effort)
base = {(r["task"], r["model"], r["effort"]): r for r in grid if r["adapt"] == "single"}
paired = collections.defaultdict(list)
for r in grid:
    b = base.get((r["task"], r["model"], r["effort"]))
    if r["adapt"] != "single" and b and r["model"] in ("deepseek-v4.1-flash", "glm-5.3") and not r["adapt"].startswith("mix"):
        paired[r["adapt"]].append(dict(task=r["task"], model=r["model"], effort=r["effort"], d_pct=r["pct"] - b["pct"], d_rel=r["rel"] - b["rel"],
                                       d_judge=(r["judge"] - b["judge"]) if r["judge"] is not None and b["judge"] is not None else None,
                                       d_rubric=(r["rubric"] - b["rubric"]) if r["rubric"] is not None and b["rubric"] is not None else None,
                                       cost_x=r["cost"] / b["cost"] if b["cost"] else None, wtok_x=(r["weighted_tokens"] / b["weighted_tokens"]) if r.get("weighted_tokens") and b.get("weighted_tokens") else None,
                                       time_x=(r["crit_path_s"] / b["crit_path_s"]) if r.get("crit_path_s") and b.get("crit_path_s") else None))
T95 = {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78, 6: 2.57, 7: 2.45, 8: 2.36, 9: 2.31, 10: 2.26, 11: 2.23, 12: 2.20, 13: 2.18, 14: 2.16, 15: 2.14, 16: 2.13}
def ci(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 3:
        return None
    m = sum(xs) / len(xs); se = st.stdev(xs) / math.sqrt(len(xs))
    tt = T95.get(len(xs), 1.96 + 2.4 / len(xs))
    return [m - tt * se, m + tt * se]
effects = {a: dict(n=len(v), d_rubric=mean(x["d_rubric"] for x in v), d_rubric_ci=ci([x["d_rubric"] for x in v]), d_pct=mean(x["d_pct"] for x in v), d_pct_ci=ci([x["d_pct"] for x in v]),
                   d_judge=mean(x["d_judge"] for x in v), wins=sum(x["d_pct"] > 0 for x in v), losses=sum(x["d_pct"] < 0 for x in v),
                   cost_x=gmean(x["cost_x"] for x in v), wtok_x=gmean(x["wtok_x"] for x in v), time_x=gmean(x["time_x"] for x in v),
                   by_task={t: mean(x["d_pct"] for x in v if x["task"] == t) for t in sorted({x["task"] for x in v})}) for a, v in paired.items()}

out = dict(task_norm=NORM, n_pending_arena=len(pending), n_cells=len(rows), n_judged=sum(r["judge"] is not None for r in rows), configs=configs, effects=effects, cells=rows)
(ROOT / "results" / "summary.json").write_text(json.dumps(out, indent=0, default=str))
with open(ROOT / "results" / "cells.csv", "w", newline="") as f:
    cols = ["task", "model", "effort", "adapt", "raw", "rel", "pct", "judge", "rubric", "cost", "cost_nocache", "cost_disc", "in_tok", "out_tok", "reason_tok", "weighted_tokens", "calls", "agents", "turns", "wall_s", "crit_path_s", "model_s", "board_posts", "delegations", "commits"]
    w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); [w.writerow(r) for r in rows]
print(f"{len(rows)} cells, {out['n_judged']} judged, {len(configs)} configs")
for a, e in sorted(effects.items(), key=lambda kv: -(kv[1]["d_pct"] or 0)):
    print(f"{a:14s} n={e['n']:3d} d_pct={e['d_pct']:+.3f} d_rubric={(e['d_rubric'] or 0):+.3f} wins/losses={e['wins']}/{e['losses']} cost x{(e['cost_x'] or 0):.2f} time x{(e['time_x'] or 0):.2f}")
