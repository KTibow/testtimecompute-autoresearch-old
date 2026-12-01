"""Budget-free wave 4 (README): cost against outcome per method, from the marks the harness logs at every `done`.
One row per method and point (k answers / sessions, or N agents): n, mean score with a t interval, cracked rate with an
exact binomial interval, and measured spend (list price cached and uncached, weighted tokens, turns, model hours).
Also: safety stops per arm, per-agent crack rate over all plain single agents, expected best-of-N from members.
usage: python3 scripts/free_wave.py [task=logpress]"""
import json, pathlib, sys, tarfile, statistics as st, math, itertools, collections
from scipy.stats import beta, t as tdist
ROOT = pathlib.Path(__file__).resolve().parents[1]
TASK = sys.argv[1] if len(sys.argv) > 1 else "logpress"
CRACK = {"logpress": 4, "framefmt": 0.7, "evchain": 0.5}.get(TASK)
SAFETY = ("max_turns", "deadline")
ARMS = ["free-single", "single-1344", "free-continue", "free-restart", "free-indep8", "free-peers3", "free-peers8", "free-orch"]
def ci(k, n):
    return (beta.ppf(0.025, k, n - k + 1) if k else 0.0, beta.ppf(0.975, k + 1, n - k) if k < n else 1.0)
def mean_ci(v):
    if len(v) < 2 or st.pstdev(v) == 0:
        return (st.mean(v), 0.0) if v else (float("nan"), 0.0)
    return st.mean(v), tdist.ppf(0.975, len(v) - 1) * st.stdev(v) / math.sqrt(len(v))
def load(d):
    r = json.loads((d / "result.json").read_text()); marks, members = [], None
    if (d / "rescore.json").exists():       # a run whose run-time evaluation aborted for a harness reason, scored again afterwards
        rs = json.loads((d / "rescore.json").read_text()); r["score"] = rs["final"]; r["error"] = None; r["rescored"] = rs
    try:
        tf = tarfile.open(d / "logs.tar.gz")
        names = tf.getnames()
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
                wtok=u["completion_tokens"] + 0.23 * (u["prompt_tokens"] - u["cached_est"]) + 0.02 * u["prompt_tokens"], model_s=float("nan"))
points = collections.defaultdict(list)      # (method, point) -> [(score, spend dict)]
agents = []                                 # every plain single agent: (source, score)
safety, excluded, nrun, teams = collections.Counter(), [], collections.Counter(), []
for arm in ARMS:
    for f in sorted((ROOT / "results" / "raw" / TASK).glob(f"deepseek-v4.1-flash__high__{arm}__s*/result.json")):
        r, marks, members = load(f.parent)
        if any(str(k).startswith("llm_error") for k in r.get("stops", {})) or r.get("error"):
            excluded.append((arm, r["seed"], str(r.get("error"))[-100:], dict(r.get("stops", {})))); continue
        nrun[arm] += 1
        if any(k in SAFETY for k in r.get("stops", {})):
            safety[arm] += 1
        by = {m["label"]: m for m in marks}
        if arm in ("free-single", "single-1344"):
            points[("single", 1)].append((r["score"], spend_of(r) if "k0" not in by else by["k0"]["run"])); agents.append((arm, r["score"]))
        elif arm == "free-continue":
            for k in (0, 1, 3, 8):
                if f"k{k}" in by and by[f"k{k}"]["score"] is not None:
                    points[("continue", k)].append((by[f"k{k}"]["score"], by[f"k{k}"]["run"]))
            if "k0" in by: agents.append((arm + " k0", by["k0"]["score"]))
            points[("continue", "end")].append((r["score"], spend_of(r)))
        elif arm == "free-restart":
            for k in (1, 3, 8):
                if f"k{k}" in by and by[f"k{k}"]["score"] is not None:
                    points[("restart", k)].append((by[f"k{k}"]["score"], by[f"k{k}"]["run"]))
            if "k1" in by: agents.append((arm + " k1", by["k1"]["score"]))
        elif arm == "free-indep8" and members:
            ms = [(s, m) for s, m in zip(members["hidden"], members.get("members") or []) if m]
            teams.append(ms); agents += [(arm + " member", s) for s, _ in ms]
            for n in (1, 3, 8):                 # exact expectation over the subsets of this run's members
                subs = list(itertools.combinations(ms, n))
                points[("indep", n)].append((st.mean(max(s for s, _ in c) for c in subs),
                                             {k: st.mean(sum(m[k] for _, m in c) for c in subs) for k in ("cost", "cost_nocache", "wtok", "calls", "model_s")},
                                             st.mean(max(s for s, _ in c) > CRACK for c in subs) if CRACK else None))
        elif arm.startswith("free-peers"):
            points[("peers", int(arm[-1]))].append((r["score"], spend_of(r) if not marks else max(marks, key=lambda m: m["ts"])["run"]))
            best = max((m["score"] or 0) for m in marks) if marks else None
            if best is not None and best > r["score"] + 0.05:
                print(f"  note: {arm} s{r['seed']} final {r['score']:.3f} below its best state at a peer's done {best:.3f}")
        elif arm == "free-orch":
            points[("orch", 1)].append((r["score"], spend_of(r) if "lead" not in by else by["lead"]["run"]))
print(f"== {TASK}: measured spend (x) against outcome (y); one row per method and point" + (f"; cracked = score > {CRACK}" if CRACK else ""))
out = {}
for (m, k), v in points.items():
    sc = [x[0] for x in v]; mu, hw = mean_ci(sc); row = dict(n=len(v), mean=mu, half=hw)
    line = f"{m:9s} {str(k):>12s} n={len(v):2d}  score {mu:.3f} +- {hw:.3f}"
    if CRACK:
        if m == "indep":
            p = st.mean(x[2] for x in v); row["cracked_rate"] = p; line += f"  cracked {p:.2f} (expected over member subsets)"
        else:
            c = sum(s > CRACK for s in sc); lo, hi = ci(c, len(sc)); row.update(cracked=c, lo=lo, hi=hi); line += f"  cracked {c}/{len(sc)} [{lo:.2f}, {hi:.2f}]"
    for key, fmt in (("cost", "${:.2f}"), ("cost_nocache", "nocache ${:.2f}"), ("wtok", "wtok {:.2e}"), ("calls", "turns {:.0f}"), ("model_s", "model {:.0f} s")):
        x = [s[1][key] for s in v if s[1].get(key) is not None and not (isinstance(s[1][key], float) and math.isnan(s[1][key]))]
        if x:
            row[key] = st.mean(x); line += "  " + fmt.format(st.mean(x))
    out[f"{m}|{k}"] = row; print(line)
print("== safety stops (an arm with more than 1 safety-stopped run in 8 is INVALID)")
for a in ARMS:
    if nrun[a]: print(f"{a:14s} runs {nrun[a]:2d}  safety-stopped {safety[a]}" + ("  INVALID" if safety[a] / nrun[a] > 0.125 else ""))
if CRACK and agents:
    c = sum(s > CRACK for _, s in agents); lo, hi = ci(c, len(agents)); p = c / len(agents)
    print(f"== plain single agents, all sources: cracked {c}/{len(agents)} = {p:.3f} [{lo:.3f}, {hi:.3f}]; predicted best-of-8 = {1 - (1 - p) ** 8:.2f} [{1 - (1 - lo) ** 8:.2f}, {1 - (1 - hi) ** 8:.2f}]")
    for src in sorted({s for s, _ in agents}):
        v = [x for s, x in agents if s == src]; print(f"   {src:22s} {sum(x > CRACK for x in v)}/{len(v)}")
    if teams:
        obs = sum(any(s > CRACK for s, _ in tm) for tm in teams); print(f"   observed teams of 8 with a crack: {obs}/{len(teams)}; cracks per team: {[sum(s > CRACK for s, _ in tm) for tm in teams]}")
if excluded:
    print("== excluded (llm_error stop or harness error): rerun these"); [print("  ", *e) for e in excluded]
(ROOT / "results" / f"free_wave_{TASK}.json").write_text(json.dumps(out, indent=1))
