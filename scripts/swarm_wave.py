"""Pre-registered swarm experiments (README): outcomes per arm, straight from results/raw. No pooled score.
logpress: shipped = score > 0, cracked = score > 4 (Fisher exact, two-sided). heilbronn and the second task set: raw
score, difference of means against the reference singles with a Welch 95% interval. Cells with an llm_error stop
are listed and left out."""
import json, pathlib, statistics as st, math, sys, collections
from scipy.stats import fisher_exact, t as tdist
ROOT = pathlib.Path(__file__).resolve().parents[1]
REF_H = ["open", "open-continue", "open-push"]                                   # hidden-budget single sessions, 336 turns
REF_L = REF_H + ["plan-open", "plan-s-open", "plan-tool-open", "plan2-l-open", "plan2-s-open", "plan2-tool-open", "sub-avail-open"]
ARMS = ["single-1344", "single-b336", "single-b1344", "open-continue-fixed", "open-push-fixed", "restart8", "restart8-b", "restart8-b1344", "swarm3-open", "swarm3-notalk-open", "swarm3-b112", "swarm3-b448", "swarm6-open", "swarm6-b224", "swarm8-b168", "notalk8", "orch-open", "orch-336", "orch-b336", "orch-b1344", "iso3-open", "islands3"]
rows, bad = collections.defaultdict(list), []
for f in sorted((ROOT / "results" / "raw").glob("*/deepseek-v4.1-flash__high__*__s*/result.json")):
    r = json.loads(f.read_text())
    # open-continue / open-push: the "continue" after a `done` crashed on a closed log file (fixed since); the run is then a plain open session that stopped at `done`
    if any(str(k).startswith("llm_error") for k in r.get("stops", {})) or (r.get("error") and r["adapt"] not in ("open-continue", "open-push")):
        bad.append((f.parent.parent.name, f.parent.name, str(r.get("error"))[-120:])); continue
    u = r["usage"]
    arm = r["adapt"] + ("-fixed" if r["adapt"] in ("open-continue", "open-push") and r["seed"] >= 10 else "")     # seeds >= 10 ran with the working "continue"
    rows[(r["task"], arm)].append(dict(seed=r["seed"], score=r["score"], turns=u["calls"], cost=u["cost_official"], wall=r["wall_s"] / 3600, stops=r["stops"]))
def pool(task, arms):
    return [x for a in arms for x in rows.get((task, a), [])]
def welch(a, b):
    if len(a) < 2 or len(b) < 2:
        return None
    va, vb = st.variance(a) / len(a), st.variance(b) / len(b); se = math.sqrt(va + vb)
    if se == 0:
        return (st.mean(a) - st.mean(b), 0.0)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    return (st.mean(a) - st.mean(b), tdist.ppf(0.975, df) * se)
out = {}
print("== logpress (shipped = score > 0, cracked = score > 4); p against the 336-turn hidden single sessions")
ref = pool("logpress", REF_L); rs, rc = sum(x["score"] > 0 for x in ref), sum(x["score"] > 4 for x in ref)
print(f"{'reference singles':22s} n={len(ref):2d} shipped {rs:2d} cracked {rc:2d}  median {st.median(x['score'] for x in ref):.2f}")
for a in ARMS:
    v = rows.get(("logpress", a), [])
    if not v: continue
    s, c = sum(x["score"] > 0 for x in v), sum(x["score"] > 4 for x in v)
    ps = fisher_exact([[s, len(v) - s], [rs, len(ref) - rs]])[1]; pc = fisher_exact([[c, len(v) - c], [rc, len(ref) - rc]])[1]
    out[("logpress", a)] = dict(n=len(v), shipped=s, cracked=c, p_shipped=ps, p_cracked=pc)
    print(f"{a:22s} n={len(v):2d} shipped {s:2d} (p={ps:.3f}) cracked {c:2d} (p={pc:.4f})  median {st.median(x['score'] for x in v):.2f}  turns {st.mean(x['turns'] for x in v):.0f}  ${st.mean(x['cost'] for x in v):.2f}  {st.mean(x['wall'] for x in v):.1f} h  scores {sorted(round(x['score'], 2) for x in v)}")
CRACK = {"framefmt": 0.7, "evchain": 0.5}            # frozen in tasks/tasks.jsonl before piloting
for task in [t for t in ("framefmt", "evchain") if any(k[0] == t for k in rows)]:
    print(f"== {task} (cracked = score > {CRACK[task]}; p against the hidden `open` single sessions)")
    ref = pool(task, ["open"]); rc = sum(x["score"] > CRACK[task] for x in ref)
    print(f"{'open (reference)':22s} n={len(ref):2d} cracked {rc:2d}  scores {sorted(round(x['score'], 2) for x in ref)}")
    for a in ARMS:
        v = rows.get((task, a), [])
        if not v: continue
        c = sum(x["score"] > CRACK[task] for x in v); pc = fisher_exact([[c, len(v) - c], [rc, len(ref) - rc]])[1]
        out[(task, a)] = dict(n=len(v), cracked=c, p_cracked=pc)
        print(f"{a:22s} n={len(v):2d} cracked {c:2d} (p={pc:.4f})  turns {st.mean(x['turns'] for x in v):.0f}  scores {sorted(round(x['score'], 2) for x in v)}")
WEAK = {"oshop": " [WEAK task: admitted by the letter of the pilot rule only]"}
for task in [t for t in ("heilbronn", "qsched", "cutline", "oshop", "framefmt", "evchain") if any(k[0] == t for k in rows)]:
    print(f"== {task} (raw score; difference against the hidden single sessions with a 95% interval)" + WEAK.get(task, ""))
    ref = [x["score"] for x in pool(task, REF_H)]
    if ref: print(f"{'reference singles':22s} n={len(ref):2d} mean {st.mean(ref):.3f} sd {st.pstdev(ref):.3f} max {max(ref):.3f}")
    for a in ARMS:
        v = rows.get((task, a), [])
        if not v: continue
        sc = [x["score"] for x in v]; w = welch(sc, ref) if ref else None
        out[(task, a)] = dict(n=len(v), mean=st.mean(sc), diff=w)
        print(f"{a:22s} n={len(v):2d} mean {st.mean(sc):.3f}" + (f"  diff {w[0]:+.3f} +- {w[1]:.3f}" if w else "") + f"  turns {st.mean(x['turns'] for x in v):.0f}  ${st.mean(x['cost'] for x in v):.2f}  {st.mean(x['wall'] for x in v):.1f} h")
if bad:
    print("== excluded (llm_error stop or harness error): rerun these"); [print("  ", *b) for b in bad]
(ROOT / "results" / "swarm_wave.json").write_text(json.dumps({f"{k[0]}|{k[1]}": v for k, v in out.items()}, indent=1))
