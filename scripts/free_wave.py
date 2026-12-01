"""Budget-free wave 4 (README): cost against outcome per method, from the marks the harness logs at every `done`.
One row per method and point (k answers / sessions, or N agents): n, mean score with a t interval, cracked rate with an
exact binomial interval, and measured spend (list price cached and uncached, weighted tokens, turns, model hours).
Rows of continue and restart use every run that has reached that stop, finished or not (the count of finished runs is shown).
Also: safety stops, resumed runs, per-agent first-stop crack rate, best-of-N from members, peers against independent teams.
Writes results/free_wave_<task>.json and the task's entry in results/free_wave_chart.json.
usage: python3 scripts/free_wave.py [task=logpress] [--no-resumed]"""
import json, pathlib, sys, tarfile, statistics as st, math, itertools, collections
from scipy.stats import beta, t as tdist, fisher_exact
ROOT = pathlib.Path(__file__).resolve().parents[1]
args = [a for a in sys.argv[1:] if not a.startswith("--")]
TASK = args[0] if args else "logpress"
NO_RESUMED = "--no-resumed" in sys.argv
CRACK = {"logpress": 4, "framefmt": 0.7, "evchain": 0.5}.get(TASK)
REAL = {"logpress": 1.05}.get(TASK)
PLAN = {"single": 12 if TASK == "logpress" else 6, "continue": 8 if TASK == "logpress" else 6, "restart": 8 if TASK == "logpress" else 6, "indep": 8 if TASK == "logpress" else 6,
        "peers3": 8 if TASK == "logpress" else 6, "peers8": 8 if TASK == "logpress" else 6, "orch": 8 if TASK == "logpress" else 6}
SAFETY = ("max_turns", "deadline")
ARMS = ["free-single", "single-1344", "free-continue", "free-restart", "free-indep8", "free-peers3", "free-peers8", "free-orch"]
KEYS = ("cost", "cost_nocache", "wtok", "calls", "model_s")
def ci(k, n):
    return (beta.ppf(0.025, k, n - k + 1) if k else 0.0, beta.ppf(0.975, k + 1, n - k) if k < n else 1.0)
def mean_ci(v):
    if not v: return float("nan"), 0.0
    if len(v) < 2 or st.pstdev(v) == 0: return st.mean(v), 0.0
    return st.mean(v), tdist.ppf(0.975, len(v) - 1) * st.stdev(v) / math.sqrt(len(v))
def load(d):
    r = json.loads((d / "result.json").read_text()) if (d / "result.json").exists() else None
    marks, members = [], None
    if r is not None and (d / "rescore.json").exists():       # run-time evaluation aborted for a harness reason; scored again afterwards
        rs = json.loads((d / "rescore.json").read_text()); r["score"] = rs["final"]; r["error"] = None; r["rescored"] = rs
    if r is None:
        if (d / "dones.partial.jsonl").exists():
            marks = [json.loads(l) for l in (d / "dones.partial.jsonl").read_text().splitlines() if l.strip()]
        return None, marks, None
    try:
        tf = tarfile.open(d / "logs.tar.gz"); names = tf.getnames()
        if "logs/dones.jsonl" in names:
            marks = [json.loads(l) for l in tf.extractfile("logs/dones.jsonl").read().decode().splitlines() if l.strip()]
            for m in marks:
                if m["score"] is None and r.get("rescored"):
                    m["score"] = r["rescored"]["marks"].get("done_" + m["label"])
        if "logs/members.json" in names:
            members = json.loads(tf.extractfile("logs/members.json").read())
    except Exception as e:
        print("  (no logs for", d.name, e, ")")
    return r, marks, members
def spend_of(r):
    u = r["usage"]
    return dict(cost=u["cost_official"], cost_nocache=u["cost_official_nocache"], calls=u["calls"],
                wtok=u["completion_tokens"] + 0.23 * (u["prompt_tokens"] - u["cached_est"]) + 0.02 * u["prompt_tokens"], model_s=None)
points = collections.defaultdict(list)      # (method, point) -> [(score, spend, cracked prob or None, finished?)]
agents, teams = [], []                      # plain single agents at their first stop: (source, score); finished indep teams
safety, excluded, nrun, nres, running = collections.Counter(), [], collections.Counter(), collections.Counter(), collections.Counter()
censored, cens_members = collections.Counter(), [0]
for arm in ARMS:
    for d in sorted((ROOT / "results" / "raw" / TASK).glob(f"deepseek-v4.1-flash__high__{arm}__s*")):
        r, marks, members = load(d)
        fin = r is not None
        if fin and (any(str(k).startswith("llm_error") for k in r.get("stops", {})) or r.get("error")):
            # cut short by a model-API failure (the account ran out of balance at 15:39 UTC on 1 Dec): the run is censored, not
            # finished. Stops it reached by itself before the failure are kept as in-progress observations; nothing else is used.
            censored[arm] += 1
            if arm == "free-indep8" and members and members.get("members"):
                agents += [(arm + " member (team cut short)", sc) for sc, m in zip(members["hidden"], members["members"]) if m and m["stop"] in ("done", "no_tool_calls")]
                cens_members[0] += sum(1 for m in members["members"] if m and m["stop"] not in ("done", "no_tool_calls"))
            if arm not in ("free-continue", "free-restart"):
                continue
            marks = [m for m in marks if m.get("stop") in ("done", "no_tool_calls")]; r = None; fin = False
        if fin and NO_RESUMED and r.get("resumes"):
            continue
        if fin:
            nrun[arm] += 1; nres[arm] += bool(r.get("resumes"))
            if any(k in SAFETY for k in r.get("stops", {})): safety[arm] += 1
        elif not censored[arm] or r is not None:
            running[arm] += 1
        by = {m["label"]: m for m in marks if m.get("score") is not None}
        if arm in ("free-single", "single-1344"):
            if fin:
                src = arm + (" alone (top-up)" if 100 <= r["seed"] < 200 else " loaded (top-up)" if 200 <= r["seed"] < 300 else "")
                points[("single", 1)].append((r["score"], by["k0"]["run"] if "k0" in by else spend_of(r), None, True)); agents.append((src, r["score"]))
        elif arm == "free-continue":
            for k in (0, 1, 3, 8):
                if f"k{k}" in by: points[("continue", k)].append((by[f"k{k}"]["score"], by[f"k{k}"]["run"], None, fin))
            if "k0" in by: agents.append((arm + " first stop", by["k0"]["score"]))
        elif arm == "free-restart":
            for k in (1, 3, 8):
                if f"k{k}" in by: points[("restart", k)].append((by[f"k{k}"]["score"], by[f"k{k}"]["run"], None, fin))
            if fin and not any(f"k{k}" in by for k in (8,)):      # the run ended before 8 sessions only at a safety stop
                pass
            if "k1" in by: agents.append((arm + " first session", by["k1"]["score"]))
        elif arm == "free-indep8" and fin and members:
            ms = [(s, m) for s, m in zip(members["hidden"], members.get("members") or []) if m]
            teams.append(ms); agents += [(arm + " member", s) for s, _ in ms]
            for n in range(1, 9):               # exact expectation over the subsets of this run's members
                subs = list(itertools.combinations(ms, n))
                points[("indep", n)].append((st.mean(max(s for s, _ in c) for c in subs), {k: st.mean(sum(m[k] for _, m in c) for c in subs) for k in KEYS},
                                             st.mean(max(s for s, _ in c) > CRACK for c in subs) if CRACK else None, True))
        elif arm.startswith("free-peers") and fin:
            points[("peers" + arm[-1], int(arm[-1]))].append((r["score"], max(marks, key=lambda m: m["ts"])["run"] if marks else spend_of(r), None, True))
            best = max([(m["score"] or 0) for m in marks] or [0])
            if best > r["score"] + 0.05: print(f"  note: {arm} s{r['seed']} final {r['score']:.3f} below its best state at a peer's done {best:.3f}")
        elif arm == "free-orch" and fin:
            points[("orch", 1)].append((r["score"], by["lead"]["run"] if "lead" in by else spend_of(r), None, True))
print(f"== {TASK}: measured spend (x) against outcome (y)" + (f"; cracked = score > {CRACK}" if CRACK else "") + ("; resumed runs left out" if NO_RESUMED else ""))
out, chart = {}, []
for (m, k), v in points.items():
    sc = [x[0] for x in v]; mu, hw = mean_ci(sc); nf = sum(x[3] for x in v)
    row = dict(method=m, point=k, n=len(v), n_finished_runs=nf, planned=PLAN.get(m), score=mu, score_half=hw)
    line = f"{m:9s} {str(k):>3s} n={len(v):2d} (finished {nf}/{PLAN.get(m)})  score {mu:.3f} +- {hw:.3f}"
    if CRACK:
        if m == "indep":
            p = st.mean(x[2] for x in v); tc = sum(any(s > CRACK for s, _ in tm) for tm in teams) if k == 8 else None
            row.update(cracked_rate=p); line += f"  cracked {p:.2f}" + (f" ({tc}/{len(teams)} teams)" if tc is not None else " (expected over member subsets)")
            if tc is not None:
                lo, hi = ci(tc, len(teams)); row.update(cracked=tc, cracked_lo=lo, cracked_hi=hi)
        else:
            c = sum(s > CRACK for s in sc); lo, hi = ci(c, len(sc)); row.update(cracked=c, cracked_rate=c / len(sc), cracked_lo=lo, cracked_hi=hi); line += f"  cracked {c}/{len(sc)} [{lo:.2f}, {hi:.2f}]"
    if REAL and m != "indep":
        rc = sum(s > REAL for s in sc); row["real_codec"] = rc; line += f"  real {rc}/{len(sc)}"
    for key, fmt in (("cost", "${:.2f}"), ("cost_nocache", "nocache ${:.2f}"), ("wtok", "wtok {:.2e}"), ("calls", "turns {:.0f}"), ("model_s", "model {:.1f} h")):
        x = [s[1][key] for s in v if s[1].get(key) is not None]
        if x:
            row[key] = st.mean(x); row[key + "_half"] = mean_ci(x)[1]; line += "  " + fmt.format(st.mean(x) / (3600 if key == "model_s" else 1))
    if CRACK and row.get("cost") and row.get("cracked_rate"):
        row["cost_per_crack"] = row["cost"] / row["cracked_rate"]; line += f"  $/crack {row['cost_per_crack']:.1f}"
    out[f"{m}|{k}"] = row; chart.append(row); print(line)
print("== runs: finished, still running, safety-stopped (an arm with more than 1 safety-stopped run in 8 is INVALID), resumed")
for a in ARMS:
    if nrun[a] or running[a] or censored[a]: print(f"{a:14s} finished {nrun[a]:2d}  running {running[a]:2d}  cut short by API failure {censored[a]:2d}  safety-stopped {safety[a]}  resumed {nres[a]}" + ("  INVALID" if nrun[a] and safety[a] / nrun[a] > 0.125 else ""))
if CRACK and agents:
    c = sum(s > CRACK for _, s in agents); lo, hi = ci(c, len(agents)); p = c / len(agents)
    print(f"== plain single agents at their first stop, all sources: cracked {c}/{len(agents)} = {p:.3f} [{lo:.3f}, {hi:.3f}]; predicted best-of-8 = {1 - (1 - p) ** 8:.2f} [{1 - (1 - lo) ** 8:.2f}, {1 - (1 - hi) ** 8:.2f}], best-of-3 = {1 - (1 - p) ** 3:.2f}")
    for src in sorted({s for s, _ in agents}):
        v = [x for s, x in agents if s == src]; print(f"   {src:28s} {sum(x > CRACK for x in v)}/{len(v)}")
    out["agents"] = dict(cracked=c, n=len(agents), lo=lo, hi=hi)
    if teams:
        obs = sum(any(s > CRACK for s, _ in tm) for tm in teams); per = [sum(s > CRACK for s, _ in tm) for tm in teams]
        print(f"   observed independent teams of 8 with a crack: {obs}/{len(teams)}; cracks per team: {per}")
        p8 = [x[0] for x in points.get(("peers8", 8), [])]
        if p8:
            a, b = sum(s > CRACK for s in p8), obs; pv = fisher_exact([[a, len(p8) - a], [b, len(teams) - b]])[1]
            print(f"   peers8 {a}/{len(p8)} against indep8 {b}/{len(teams)}: Fisher exact p = {pv:.3f}"); out["peers8_vs_indep8"] = dict(peers=[a, len(p8)], indep=[b, len(teams)], p=pv)
if excluded:
    print("== excluded (llm_error stop or harness error): rerun these"); [print("  ", *e) for e in excluded]
if not NO_RESUMED:
    (ROOT / "results" / f"free_wave_{TASK}.json").write_text(json.dumps(out, indent=1))
    cf = ROOT / "results" / "free_wave_chart.json"; allc = json.loads(cf.read_text()) if cf.exists() else {}
    allc[TASK] = dict(crack_threshold=CRACK, real_codec_threshold=REAL, x_default="cost", x_alternates=["cost_nocache", "wtok"], points=chart,
                      note="cost = mean measured list price with ideal cache (USD); *_half = 95% t half-width; cracked_lo/hi = exact binomial 95%; continue and restart points include runs still in progress that have reached that stop (n_finished_runs says how many are complete); indep points are exact expectations over member subsets of finished teams")
    cf.write_text(json.dumps(allc, indent=1))
