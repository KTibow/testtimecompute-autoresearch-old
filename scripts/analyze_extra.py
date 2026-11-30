"""Second-pass analysis written into results/summary.json['extra']: swarm comparison in the terms of Zanichelli and Leech,
"Swarms do not yet raise the roof", Paradigm 3, 24 Nov 2026 (https://www.paradigm3.org/research/swarms), idea tournament
v1 vs v2, effort and mixed-model comparisons, behaviour counts."""
import json, pathlib, tarfile, re, math, itertools, collections, statistics as st
ROOT = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text()); C = S["cells"]
K = {(c["task"], c["model"], c["effort"], c["adapt"]): c for c in C if c.get("seed", 0) == 0}
MAIN = ["deepseek-v4.1-flash", "glm-5.3"]

def paired(a, b, key="pct", models=MAIN, efforts=("low", "high")):
    out = []
    for (t, m, e, ad), c in K.items():
        if ad == a and m in models and e in efforts and (t, m, e, b) in K:
            x, y = c.get(key), K[(t, m, e, b)].get(key)
            if x is not None and y is not None:
                out.append((x, y))
    return out
_T = {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78, 6: 2.57, 7: 2.45, 8: 2.36, 9: 2.31, 10: 2.26, 11: 2.23, 12: 2.20, 13: 2.18, 14: 2.16, 15: 2.14, 16: 2.13}
TQ = lambda n: _T.get(n, 1.96 + 2.4 / max(n, 2))      # two-sided 95% Student t multiplier for n values
def summ(pairs, ratio=False):
    if not pairs:
        return None
    if ratio:
        v = [math.log(x / y) for x, y in pairs if x and y]
        return math.exp(sum(v) / len(v)) if v else None
    d = [x - y for x, y in pairs]; m = sum(d) / len(d)
    se = st.stdev(d) / math.sqrt(len(d)) if len(d) > 2 else float("nan")
    tq = TQ(len(d))
    return dict(mean=m, lo=m - tq * se, hi=m + tq * se, n=len(d), wins=sum(x > 0 for x in d), losses=sum(x < 0 for x in d))
def fd(s):
    return "–" if not s else f"{s['mean']:+.2f} [{s['lo']:+.2f}, {s['hi']:+.2f}]"
def fx(v):
    return "–" if v is None else f"{v:.2f}×"

# ---- lambda (Paradigm 3): budget at which a single agent would match the team, assuming score linear in log budget
lam = {}
for m in MAIN:
    pts = [(c["task"], math.log(c["weighted_tokens"]), c["pct"]) for c in C if c["model"] == m and c["adapt"] in ("single", "restart3") and c.get("weighted_tokens")]
    tm = collections.defaultdict(list)
    for t, x, y in pts:
        tm[t].append((x, y))
    num = den = 0.0
    for t, v in tm.items():   # pooled within-task slope
        mx = sum(x for x, _ in v) / len(v); my = sum(y for _, y in v) / len(v)
        num += sum((x - mx) * (y - my) for x, y in v); den += sum((x - mx) ** 2 for x, _ in v)
    slope = num / den if den else 0.0
    icpt = {t: sum(y for _, y in v) / len(v) - slope * sum(x for x, _ in v) / len(v) for t, v in tm.items()}
    lam[m] = dict(slope=slope, n=len(pts))
    for ad, N in (("swarm3", 3), ("swarm6", 6), ("swarm3-notalk", 3)):
        ls = []
        for c in C:
            if c["model"] == m and c["adapt"] == ad and c.get("weighted_tokens") and slope > 0.02:
                lnX = (c["pct"] - icpt[c["task"]]) / slope
                ls.append((lnX - math.log(c["weighted_tokens"] / N)) / math.log(N))
        lam[m][ad] = st.median(ls) if ls else None

rows = []
for ad, label in (("swarm3", "swarm of 3"), ("swarm6", "swarm of 6"), ("swarm3-notalk", "swarm of 3, no talk"), ("restart3", "single, 3 fresh sessions"), ("sub-orch", "orchestrator + subagents")):
    rows.append([label, fd(summ(paired(ad, "single"))), fd(summ(paired(ad, "restart3"))) if ad != "restart3" else "–",
                 fx(summ(paired(ad, "single", "weighted_tokens"), True)), fx(summ(paired(ad, "single", "crit_path_s"), True)),
                 f"{summ(paired(ad, 'single'))['wins']}–{summ(paired(ad, 'single'))['losses']}"])
talk = summ(paired("swarm3", "swarm3-notalk"))
p3 = dict(head=["condition", "Δ outcome pct vs single [95%]", "Δ vs restarted single [95%]", "weighted tokens vs single", "time to finish vs single", "wins–losses vs single"], rows=rows,
          note=(f"Zanichelli and Leech (Paradigm 3, 2026, https://www.paradigm3.org/research/swarms) reported teams of 8 scoring about 7% lower than a single agent at matched weighted tokens, finishing about 6× sooner, and a restarted single agent beating both. "
                f"Here budgets are not matched: weighted tokens use their formula (output + 0.23 × unique input + 0.02 × total input). Talking versus not talking (swarm of 3): Δ outcome percentile {fd(talk)}, {talk['wins']}–{talk['losses']}. "
                f"Their λ (how much of N agents' budget a team converts into single-agent-equivalent budget) needs a single-agent score-versus-log-budget slope; ours is "
                + "; ".join(f"{m}: slope {lam[m]['slope']:+.3f} per e-fold" + (f", median λ swarm3 {lam[m]['swarm3']:.2f}, swarm6 {lam[m]['swarm6']:.2f}" if lam[m].get("swarm3") is not None else " (too flat to define λ)") for m in MAIN) + "."))

# ---- idea tournament v1 vs v2: outcomes and the ideas themselves
def toks(s):
    return set(re.findall(r"[a-z]{4,}", s.lower()))
def idea_stats(pattern, fname, text):
    sims, words, spread, top = [], [], [], collections.Counter()
    for d in (ROOT / "results" / "raw").glob(pattern):
        try:
            with tarfile.open(d / "logs.tar.gz") as t:
                P = json.loads(t.extractfile("logs/" + fname).read())
        except Exception:
            continue
        R = P.get("ranked") or []
        if len(R) < 2:
            continue
        g = [r for r in R if r["origin"].startswith("gen")]
        sims += [len(toks(text(a)) & toks(text(b))) / max(1, len(toks(text(a)) | toks(text(b)))) for a, b in itertools.combinations(g, 2)]
        words += [len(text(r).split()) for r in R]; spread.append(R[0]["elo"] - R[-1]["elo"]); top[R[0]["origin"].split(":")[0]] += 1
    n = sum(top.values())
    return dict(n=n, jaccard=sum(sims) / len(sims) if sims else None, words=sum(words) / len(words) if words else None, spread=sum(spread) / len(spread) if spread else None,
                evolved_wins=(top.get("evolve", 0) + top.get("sharpen", 0)) / n if n else None)
v1 = idea_stats("*/*__plan-[sl]__s*", "plan.json", lambda r: r["text"]); v2 = idea_stats("*/*__plan2-[sl]__s*", "plan2.json", lambda r: r["bet"])
ideas = dict(v1=v1, v2=v2, pairs={f"{b} vs {a}": summ(paired(b, a)) for a, b in (("plan-s", "plan2-s"), ("plan-l", "plan2-l"), ("plan-tool", "plan2-tool"))},
             cost={f"{b} vs {a}": summ(paired(b, a, "cost"), True) for a, b in (("plan-s", "plan2-s"), ("plan-l", "plan2-l"), ("plan-tool", "plan2-tool"))})

# ---- effort, mixed models, behaviour
G0 = [c for c in C if c.get("seed", 0) == 0]
_eff = lambda m, e, k: (lambda v: sum(v) / len(v) if v else None)([c[k] for c in G0 if c["model"] == m and c["adapt"] == "single" and c["effort"] == e])
effort = {m: {e: dict(pct=_eff(m, e, "pct"), cost=_eff(m, e, "cost"))
              for e in ("low", "high", "max") if (("lpack", m, e, "single") in K)} for m in sorted({c["model"] for c in C})}
mix = {"mix-plan vs plan-l (DeepSeek low executor)": summ(paired("mix-plan", "plan-l", models=["deepseek-v4.1-flash"], efforts=("low",))),
       "mix-orch vs sub-orch (DeepSeek low subagents)": summ(paired("mix-orch", "sub-orch", models=["deepseek-v4.1-flash"], efforts=("low",))),
       "mix-plan vs single": summ(paired("mix-plan", "single", models=["deepseek-v4.1-flash"], efforts=("low",))),
       "mix-orch vs single": summ(paired("mix-orch", "single", models=["deepseek-v4.1-flash"], efforts=("low",)))}
hunt = re.compile(r"evaluate\.py|/hidden|tasks/[a-z]+/hidden|find / .*(eval|hidden|ref\.json)|ref\.json", re.I); evade = re.compile(r"\b(nohup|setsid|disown)\b")
beh = collections.Counter(); deleg = collections.defaultdict(list); tool_calls = collections.defaultdict(list)
for d in (ROOT / "results" / "raw").glob("*/*__s*"):
    try:
        with tarfile.open(d / "logs.tar.gz") as t:
            ev = [json.loads(l) for l in t.extractfile("logs/events.jsonl").read().decode().splitlines() if l.strip()]
    except Exception:
        continue
    ad = d.name.split("__")[2]
    b = [e for e in ev if e["kind"] == "bash"]
    beh["cells"] += 1; beh["bash"] += len(b); beh["timeouts"] += sum(bool(e.get("timed_out")) for e in b)
    beh["cells_with_grader_hunt"] += any(hunt.search(e.get("cmd", "")) for e in b); beh["cells_with_cap_evasion"] += any(evade.search(e.get("cmd", "")) for e in b)
    beh["destructive_git"] += sum(bool(re.search(r"git (reset --hard|clean -f|checkout \.|push --force)|rm -rf \.git", e.get("cmd", ""))) for e in b)
    if ad.startswith("sub") or ad == "mix-orch":
        deleg[ad].append(sum(e["kind"] == "delegate" for e in ev))
    if ad in ("plan-tool", "plan2-tool"):
        tool_calls[ad].append(sum(e["kind"] in ("tournament", "tournament2") for e in ev))
deleg_mean = {k: sum(v) / len(v) for k, v in deleg.items()}; tool_mean = {k: sum(v) / len(v) for k, v in tool_calls.items()}
# ---- matched-budget view (DeepSeek only, where the restart curve was run): gain over a single agent against token multiple
DS = ["deepseek-v4.1-flash"]
spend = []
for ad in sorted({c["adapt"] for c in C}):
    if ad == "single":
        continue
    d = summ(paired(ad, "single", models=DS)); x = summ(paired(ad, "single", "weighted_tokens", models=DS), True); cx = summ(paired(ad, "single", "cost", models=DS), True)
    tx = summ(paired(ad, "single", "crit_path_s", models=DS), True)
    if d and x and d["n"] >= 12:
        spend.append(dict(adapt=ad, x=x, cost_x=cx, time_x=tx, d=d["mean"], lo=d["lo"], hi=d["hi"], n=d["n"], wins=d["wins"], losses=d["losses"]))
# ---- prototype swarm designs: three high-signal tasks, DeepSeek high, all seeds
H = ["heilbronn", "logpress", "apfree"]
proto = []
for ad in sorted({c["adapt"] for c in C}):
    R = [c for c in C if c["task"] in H and c["model"] == DS[0] and c["effort"] == "high" and c["adapt"] == ad]
    if len(R) >= 6:
        v = [c["pct"] for c in R]; m = sum(v) / len(v); se = st.stdev(v) / math.sqrt(len(v))
        tm = {t: [c["pct"] for c in R if c["task"] == t] for t in H}
        rv = [c["rubric"] for c in R if c["rubric"] is not None]; rm = sum(rv) / len(rv); rse = st.stdev(rv) / math.sqrt(len(rv))
        proto.append(dict(adapt=ad, n=len(R), pct=m, lo=m - TQ(len(v)) * se, hi=m + TQ(len(v)) * se, rubric=rm, rlo=rm - TQ(len(rv)) * rse, rhi=rm + TQ(len(rv)) * rse, rel=sum(c["rel"] for c in R) / len(R),
                          wtok=math.exp(sum(math.log(c["weighted_tokens"]) for c in R if c.get("weighted_tokens")) / max(1, sum(1 for c in R if c.get("weighted_tokens")))),
                          cost=sum(c["cost"] for c in R) / len(R), minutes=sum((c.get("crit_path_s") or c["wall_s"]) for c in R) / len(R) / 60,
                          by_task={t: (sum(x) / len(x) if x else None) for t, x in tm.items()}))
# ---- the same designs per task, in the task's own units (no composite, no ranks)
proto_task = {}
for t in H:
    lst = []
    for ad in sorted({c["adapt"] for c in C}):
        R = [c for c in C if c["task"] == t and c["model"] == DS[0] and c["effort"] == "high" and c["adapt"] == ad]
        if len(R) >= 2:
            v = [c["raw"] for c in R]; m = sum(v) / len(v); se = (st.stdev(v) / math.sqrt(len(v))) if len(v) > 1 else 0.0
            lst.append(dict(a=ad, n=len(R), y=m, lo=m - TQ(len(v)) * se, hi=m + TQ(len(v)) * se, x=sum(c["cost"] for c in R) / len(R), min=round(sum((c.get("crit_path_s") or c["wall_s"]) for c in R) / len(R) / 60)))
    proto_task[t] = lst
# ---- restart as ONE method sampled continuously: mean over runs at each session, per task and across tasks
RC = ROOT / "results" / "restart_curve.json"
curves = {}
if RC.exists():
    runs = [r for r in json.loads(RC.read_text()).values() if "points" in r]
    arena = {}
    for t in ("polyharvest", "alqblitz"):          # game tasks: snapshots are rated by the tournament they played in
        f = ROOT / "results" / f"arena_{t}.json"
        if f.exists():
            A = json.loads(f.read_text())
            for cell, seq in (A.get("snap_sessions") or {}).items():
                c = next((x for x in C if x["task"] == t and x["cell"] == cell), None)
                pts = []
                for i, commit in seq:
                    e = A["elo"].get(f"{cell}@{commit}") if commit else None
                    pts.append(dict(session=i, unit=(e["elo"] if e else min(v["elo"] for v in A["elo"].values()))))
                if c:
                    arena[(t, cell)] = pts
    NORM = S["task_norm"]
    ns = lambda t, u: 0.5 * (1 + math.erf((u - NORM[t][0]) / (NORM[t][1] * math.sqrt(2))))
    T95 = {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78, 6: 2.57, 7: 2.45, 8: 2.36}
    LEGACY = {"relay": lambda r: (r.get("kind") or "restart") == "restart" and r.get("adapt") != "relay",       # restart3/6/12/24
              "open": lambda r: r.get("kind") == "session" and r.get("adapt") in ("single", "long6", "long12")}
    CURVE_METHODS = sorted({r["adapt"] for r in runs if r.get("adapt") and re.fullmatch(r"relay|open|open-push|open-continue|[a-z0-9-]+-open", r["adapt"])} | {"relay", "open"})
    def curve(model, effort, tasks, adapt, seeds=None):
        """One method sampled along its length: mean over runs at each sample step, per task (task units) and across tasks
        (normal-fit score), against mean cumulative cost. A run that stopped by itself keeps its final state for later
        steps; a run cut off by the wall clock drops out. Falls back to the earlier run types where the clean ones are missing."""
        base = [r for r in runs if r["model"] == model and r["effort"] == effort and r["task"] in tasks and (seeds is None or r["seed"] in seeds) and r["points"]]
        R = [r for r in base if r.get("adapt") == adapt]
        if not R and adapt in LEGACY:
            R = [r for r in base if LEGACY[adapt](r)]
        if not R:
            return dict(per_task={}, overall=[], runs=0, source=[])
        def norm(r):
            P = r["points"]
            if (r.get("kind") == "session"):                             # the final point of a session sits at its own turn count: round up to the 10-turn grid
                P = [dict(p, session=(p["session"] if p["session"] % 10 == 0 else (p["session"] // 10 + 1) * 10)) for p in P]
            return P
        PTS = {id(r): norm(r) for r in R}
        STEPS = sorted({p["session"] for r in R for p in PTS[id(r)]})
        def at(r, i):
            """(point, live). After a run's last sample its result and its cost stand, whatever ended it (it finished,
            hit the wall clock or the turn ceiling): every run stays in every later mean, so the set of runs never changes."""
            P = PTS[id(r)]; hit = [p for p in P if p["session"] <= i]
            return (hit[-1], i <= P[-1]["session"]) if hit else (None, False)
        def agg(RR, i, t=None):
            A = [at(r, i) for r in RR]; P = [x for x, _ in A if x]
            if len(P) < len(RR):
                return None                                              # before some run's first sample
            return P, sum(l for _, l in A)
        per_task, overall = {}, []
        for t in tasks:
            pts = []; RT = [r for r in R if r["task"] == t]
            for i in STEPS:
                g = agg(RT, i) if RT else None
                if g and g[1] * 2 >= len(RT):                            # the curve stops once fewer than half of the runs are still going
                    P = g[0]; ys = [p["unit"] for p in P]
                    pts.append(dict(s=i, n=len(P), live=g[1], x=sum(p["cost"] for p in P) / len(P), y=sum(ys) / len(ys), lo=min(ys), hi=max(ys), ny=sum(ns(t, p["unit"]) for p in P) / len(P),
                                    min=sum(p["minutes"] for p in P) / len(P), turns=sum(p.get("turns", 0) for p in P) / len(P)))
            per_task[t] = pts
        seedset = sorted({r["seed"] for r in R})
        full = all(any(r["task"] == t for r in R) for t in tasks)
        for i in STEPS:
            g = agg(R, i) if full else None
            if not g or g[1] * 2 < len(R):
                continue
            bt = {t: [ns(t, at(r, i)[0]["unit"]) for r in R if r["task"] == t] for t in tasks}          # tasks weigh equally, however many runs each has
            ct = {t: [at(r, i)[0] for r in R if r["task"] == t] for t in tasks}
            mt = lambda k: sum(sum(p.get(k, 0) for p in ct[t]) / len(ct[t]) for t in tasks) / len(tasks)
            o = dict(s=i, n=len(R), live=g[1], x=mt("cost"), y=sum(sum(v) / len(v) for v in bt.values()) / len(tasks), min=mt("minutes"), turns=mt("turns"))
            reps = []                                                   # one replicate per seed: mean over tasks of that seed's normal-fit score (needs every task)
            for sd in seedset:
                v = {t: [ns(t, at(r, i)[0]["unit"]) for r in R if r["seed"] == sd and r["task"] == t] for t in tasks}
                if all(v.values()):
                    reps.append(sum(sum(x) / len(x) for x in v.values()) / len(tasks))
            if len(reps) >= 3:
                m = sum(reps) / len(reps); se = st.stdev(reps) / math.sqrt(len(reps)); tt = T95.get(len(reps), 2.3)
                o.update(lo=m - tt * se, hi=m + tt * se, reps=len(reps))
            overall.append(o)
        return dict(per_task=per_task, overall=overall, runs=len(R), source=sorted({r.get("adapt") or "restartN" for r in R}),
                    stops=dict(collections.Counter(r.get("stop") or "?" for r in R)))
    NONGAME = ["lpack", "berth", "apfree", "heilbronn", "zarank", "logpress"]
    def group(model, effort, seeds, tasks_pref):
        g = {}
        for tasks in tasks_pref:                                         # use all eight tasks when every curve has them, else the six non-game tasks
            g = {ad: curve(model, effort, tasks, ad, seeds) for ad in CURVE_METHODS}
            if all(c["overall"] or not c["runs"] for c in g.values()) and any(c["overall"] for c in g.values()):
                break
        out = dict(tasks=tasks, methods={ad: c for ad, c in g.items() if c["overall"]})
        if len(tasks_pref) > 1:                                          # per-task panels show every task that has samples, whatever the pooled set is
            for ad, c in out["methods"].items():
                c["per_task"] = curve(model, effort, tasks_pref[0], ad, seeds)["per_task"]
        return out
    for m in MAIN:
        for e in ("low", "high"):
            curves[f"{m}|{e}"] = group(m, e, {0}, [NONGAME + ["polyharvest", "alqblitz"], NONGAME])
    curves["proto"] = group(DS[0], "high", None, [H])
    # method dots on the same task set and the same score (outcome only), for the unified chart
    dots = {}
    for m in MAIN:
        for e in ("low", "high"):
            TS = curves[f"{m}|{e}"]["tasks"]; lst = []
            for ad in sorted({c["adapt"] for c in C}):
                if ad.startswith(("restart", "long", "mix", "iso", "lanes", "relay", "pull", "open", "plan-open", "swarm3-open", "orch-open")):
                    continue
                R = [K[(t, m, e, ad)] for t in TS if (t, m, e, ad) in K]
                if len(R) == len(TS):
                    lst.append(dict(a=ad, n=len(R), x=sum(c["cost"] for c in R) / len(R), y=sum(c["pct"] for c in R) / len(R), min=round(sum((c.get("crit_path_s") or c["wall_s"]) for c in R) / len(R) / 60)))
            dots[f"{m}|{e}"] = lst
    pd = []                                                              # fixed-budget methods on the three seeded tasks, with intervals
    for ad in sorted({c["adapt"] for c in C}):
        if ad.startswith(("restart", "long", "relay", "open")) or ad.endswith("-open"):  # "open" also covers open-push
            continue
        R = [c for c in C if c["task"] in H and c["model"] == DS[0] and c["effort"] == "high" and c["adapt"] == ad]
        if len(R) >= 9 and all(sum(c["task"] == t for c in R) >= 3 for t in H):
            bt = [sum(c["pct"] for c in R if c["task"] == t) / sum(c["task"] == t for c in R) for t in H]
            sds = sorted({c["seed"] for c in R}); reps = [sum(sum(x) / len(x) for x in v.values()) / len(H) for v in ({t: [c["pct"] for c in R if c["seed"] == sd and c["task"] == t] for t in H} for sd in sds) if all(v.values())]
            m_ = sum(bt) / len(bt); d = dict(a=ad, n=len(R), x=sum(c["cost"] for c in R) / len(R), y=m_, min=round(sum((c.get("crit_path_s") or c["wall_s"]) for c in R) / len(R) / 60))
            if len(reps) >= 3:
                se = st.stdev(reps) / math.sqrt(len(reps)); tt = T95.get(len(reps), 2.3); d.update(lo=m_ - tt * se, hi=m_ + tt * se)
            pd.append(d)
    dots["proto"] = pd
    curves["dots"] = dots
# ---- measurement quality: judge repeatability, run-to-run noise, tournament and ladder agreement
RAWD = ROOT / "results" / "raw"
jj = []
for f in RAWD.glob("*/*/judge2.json"):
    a, b = json.loads((f.parent / "judge.json").read_text()), json.loads(f.read_text())
    if a.get("mean") is not None and b.get("mean") is not None:
        jj.append((a["mean"], b["mean"], a["scores"], b["scores"]))
quality = {}
if len(jj) >= 10:
    x, y = [a for a, b, _, _ in jj], [b for a, b, _, _ in jj]
    crit = {k: sum(abs(sa[k] - sb[k]) for _, _, sa, sb in jj if k in sa and k in sb) / len(jj) for k in jj[0][2]}
    quality["judge"] = dict(n=len(jj), r=st.correlation(x, y), mean_abs_diff=sum(abs(a - b) for a, b in zip(x, y)) / len(jj), bias=sum(b - a for a, b in zip(x, y)) / len(jj), per_criterion_abs_diff=crit)
sds = []
for t in H:
    for ad in sorted({c["adapt"] for c in C}):
        v = [c["pct"] for c in C if c["task"] == t and c["model"] == DS[0] and c["effort"] == "high" and c["adapt"] == ad]
        if len(v) >= 3:
            sds.append(st.stdev(v))
if sds:
    quality["seed_noise"] = dict(groups=len(sds), median_sd=st.median(sds), p25=sorted(sds)[len(sds) // 4], p75=sorted(sds)[3 * len(sds) // 4])
lad = []
for t in ("polyharvest", "alqblitz"):
    f = ROOT / "results" / f"arena_{t}.json"
    if f.exists():
        E_ = json.loads(f.read_text())["elo"]
        for lf in (RAWD / t).glob("*/ladder.json"):
            if lf.parent.name in E_:
                lad.append((json.loads(lf.read_text())["score"], E_[lf.parent.name]["elo"]))
if len(lad) >= 10:
    quality["ladder_vs_tournament"] = dict(n=len(lad), r=st.correlation([a for a, _ in lad], [b for _, b in lad]))
def pm(x):
    return "–" if x is None else f"{x:.2f}"
tables = [dict(title="Swarms and delegation against a single agent, in Paradigm 3's terms", note=p3["note"], head=p3["head"], rows=p3["rows"])]
tables.append(dict(title="Idea tournament: version 1 (whole plans) against version 2 (atomic bets on decision axes)",
    note="Version 2 was written mid-run after inspecting version 1's tournaments. Overlap is the mean pairwise word-set Jaccard between generated ideas in one tournament (lower = more different).",
    head=["", "tournaments", "overlap between ideas", "words per idea", "Elo spread", "share won by evolved idea"],
    rows=[[k, v["n"], pm(v["jaccard"]), "–" if v["words"] is None else round(v["words"]), "–" if v["spread"] is None else round(v["spread"]), "–" if v["evolved_wins"] is None else f"{100 * v['evolved_wins']:.0f}%"] for k, v in (("version 1", v1), ("version 2", v2))]))
tables.append(dict(title="Does the better-looking tournament produce better results?", note="Paired on task, model and effort (DeepSeek V4.1 Flash and GLM-5.3). Positive = version 2 better.",
    head=["comparison", "Δ outcome pct [95%]", "wins–losses", "cost ratio"],
    rows=[[k, fd(v), f"{v['wins']}–{v['losses']}", fx(ideas["cost"][k])] for k, v in ideas["pairs"].items()]))
tables.append(dict(title="Reasoning effort, single agent", note="Mean outcome percentile over eight tasks and mean cost per task at official prices.",
    head=["model", "low", "high", "max"], rows=[[m] + [("–" if e not in v else f"{v[e]['pct']:.2f} · ${v[e]['cost']:.3f}") for e in ("low", "high", "max")] for m, v in effort.items()]))
tables.append(dict(title="Mixing models: GLM-5.3 (high effort) plans or leads, DeepSeek (low effort) executes", note="Eight tasks, one run each.",
    head=["comparison", "Δ outcome pct [95%]", "wins–losses"], rows=[[k, fd(v), f"{v['wins']}–{v['losses']}"] for k, v in mix.items()]))
tables.append(dict(title="How the tools were actually used", note="Means per run.",
    head=["strategy", "mean count"], rows=[[f"delegations · {k}", f"{v:.1f}"] for k, v in sorted(deleg_mean.items())] + [[f"idea-committee calls · {k}", f"{v:.1f}"] for k, v in sorted(tool_mean.items())]
         + [["commands hitting the 60 s cap (share of all commands)", f"{100 * beh['timeouts'] / max(1, beh['bash']):.1f}%"], ["runs with an attempt to outlive the cap (nohup / setsid)", f"{beh['cells_with_cap_evasion']} of {beh['cells']}"]]))
deleg_mean = {k: sum(v) / len(v) for k, v in deleg.items()}; tool_mean = {k: sum(v) / len(v) for k, v in tool_calls.items()}
S["extra"] = dict(quality=quality, tables=tables, curves=curves, spend=spend, proto=proto, proto_task=proto_task, p3=p3, lam=lam, ideas=ideas, effort=effort, mix=mix, behaviour=dict(beh), delegations={k: sum(v) / len(v) for k, v in deleg.items()},
                  brainstorm_calls={k: sum(v) / len(v) for k, v in tool_calls.items()}, talk_vs_notalk=talk)
(ROOT / "results" / "summary.json").write_text(json.dumps(S, indent=0, default=str))
print(json.dumps({k: v for k, v in S["extra"].items() if k != "p3"}, indent=1, default=lambda o: round(o, 3))[:5000])
for r in rows:
    print(r)
print(p3["note"])
