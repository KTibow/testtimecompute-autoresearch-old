"""Run (task x model x effort x adaptation x seed) cells. Usage:
  python3 -m ttc.runner --tasks t1,t2 --models deepseek-v4.1-flash --efforts low,high --adapts single,swarm3 --par 8"""
import os, argparse, json, shutil, time, traceback, importlib.util, pathlib, threading, concurrent.futures as cf, collections
from .config import ROOT, MODELS
from .llm import Meter, summarize
from .agent import Ctx
from .strategies import STRATEGIES
from . import jail

ADAPTS = {
    "single":        ("single",    dict(turns=40)),
    "restart3":      ("restart",   dict(k=3, turns=15)),
    "plan-s":        ("preplan",   dict(ideas=4, matches=6, evolve=0, turns=40)),
    "plan-l":        ("preplan",   dict(ideas=8, matches=16, evolve=1, turns=40)),
    "plan-tool":     ("plantool",  dict(ideas=4, matches=6, turns=40)),
    "sub-avail":     ("subagents", dict(level="available", turns=40, sub_turns=20)),
    "sub-enc":       ("subagents", dict(level="encouraged", turns=30, sub_turns=20)),
    "sub-orch":      ("subagents", dict(level="orchestrator", turns=30, sub_turns=20)),
    "swarm3":        ("swarm",     dict(n=3, turns=25, closer_turns=8)),
    "swarm6":        ("swarm",     dict(n=6, turns=25, closer_turns=8)),
    "swarm3-notalk": ("swarm",     dict(n=3, turns=25, closer_turns=8, talk=False)),
    # idea tournament v2: atomic bets on decision axes, judged against an explicit default (see ttc/ideas2.py)
    "plan2-s":       ("preplan2",  dict(axes=3, options=3, matches=10, sharpen=0, turns=40)),
    "plan2-l":       ("preplan2",  dict(axes=5, options=4, matches=30, sharpen=1, turns=40)),
    "plan2-tool":    ("plantool2", dict(options=6, matches=8, turns=40)),
    # second-round swarm design prototypes (all 3 agents x 25 turns unless noted)
    "iso3":          ("swarm_iso", dict(n=3, turns=25, select_turns=10)),                 # independent attempts + measured selection
    "iso3-lanes":    ("swarm_iso", dict(n=3, turns=25, select_turns=10, lanes=True)),     # ... with diverse pre-assigned bets
    "iso3-relay":    ("swarm_iso", dict(n=3, turns=24, select_turns=10, relay=2)),        # ... each lane restarts fresh once (Paradigm 3 relay)
    "pull3":         ("swarm2",    dict(n=3, turns=25, closer_turns=8, pull=True)),       # shared dir, pull-only board (Wang / Park)
    "lanes3":        ("swarm2",    dict(n=3, turns=25, closer_turns=8, lanes=True)),      # shared dir, pre-assigned lanes
    "relay3x2":      ("swarm2",    dict(n=3, turns=24, closer_turns=8, phases=2)),        # shared dir, every agent restarts fresh at half time
    "restart6":      ("restart",   dict(k=6, turns=14, wall=150 * 60)),                   # single agent, ~2x a single agent's turns
    "long6":         ("single",    dict(turns=84, wall=150 * 60)),                        # same turns as restart6, ONE continuous session
    "long12":        ("single",    dict(turns=168, wall=210 * 60)),                       # same turns as restart12, one session
    "open":          ("single",    dict(turns=336, wall=330 * 60, open=True, snap=10)),   # one continuous session, no stated budget, snapshot every 10 turns
    # uncapped multi-agent and planning methods; the shared repository is snapshotted on a clock (tsnap seconds)
    "open-push":     ("single",    dict(turns=336, wall=330 * 60, open=True, snap=10, push=True)),  # control for relay: one memory, same advice, asked to continue after every `done`
    "open-continue": ("single",    dict(turns=336, wall=330 * 60, open=True, snap=10, push="continue")),  # plain open session; every `done` is answered with just "Continue."
    "swarm3-open":   ("swarm",     dict(n=3, turns=112, closer_turns=8, open=True, tsnap=150, wall=330 * 60)),
    "orch-open":     ("subagents", dict(level="orchestrator", turns=336, sub_turns=112, max_subs=40, open=True, tsnap=150, wall=330 * 60)),
    "plan-open":     ("preplan",   dict(ideas=8, matches=16, evolve=1, turns=336, open=True, snap=10, wall=330 * 60)),
    # every other method without a stated budget, sampled along its length (same ceilings as the ones above)
    "plan-s-open":     ("preplan",   dict(ideas=4, matches=6, turns=336, open=True, snap=10, wall=330 * 60)),
    "plan-tool-open":  ("plantool",  dict(ideas=4, matches=6, turns=336, open=True, snap=10, wall=330 * 60)),
    "plan2-s-open":    ("preplan2",  dict(axes=3, options=3, matches=10, sharpen=0, turns=336, open=True, snap=10, wall=330 * 60)),
    "plan2-l-open":    ("preplan2",  dict(axes=5, options=4, matches=30, sharpen=1, turns=336, open=True, snap=10, wall=330 * 60)),
    "plan2-tool-open": ("plantool2", dict(options=6, matches=8, turns=336, open=True, snap=10, wall=330 * 60)),
    "sub-avail-open":  ("subagents", dict(level="available", turns=336, sub_turns=112, max_subs=40, open=True, tsnap=150, wall=330 * 60)),
    "sub-enc-open":    ("subagents", dict(level="encouraged", turns=336, sub_turns=112, max_subs=40, open=True, tsnap=150, wall=330 * 60)),
    "swarm6-open":     ("swarm",     dict(n=6, turns=112, closer_turns=8, open=True, tsnap=150, wall=330 * 60)),
    "swarm3-notalk-open": ("swarm",  dict(n=3, turns=112, closer_turns=8, open=True, talk=False, tsnap=150, wall=330 * 60)),
    "relay":         ("restart",   dict(k=24, turns=14, wall=330 * 60, open_ended=True, snap=14)),  # fresh memory every 14 turns, snapshot at every session end; every session runs (a `done` only ends that session)
    "restart12":     ("restart",   dict(k=12, turns=14, wall=210 * 60)),                  # ~4x (the orchestrator's budget)
    "restart24":     ("restart",   dict(k=24, turns=14, wall=330 * 60)),                  # ~8x: where does the curve flatten?
    # pre-registered swarm experiments (README "Pre-registered swarm experiments"); budget convention in the comment
    "single-1344":   ("single",    dict(turns=1344, wall=26 * 3600, open=True, snap=10)),                                   # hidden ceiling 1344
    "single-b336":   ("single",    dict(turns=336, wall=330 * 60, snap=10, countdown=True)),                                # STATED 336 with countdown
    "swarm3-b112":   ("swarm",     dict(n=3, turns=112, closer_turns=8, tsnap=150, wall=330 * 60)),                         # STATED 112 each with countdown
    "orch-336":      ("subagents", dict(level="orchestrator", turns=336, sub_turns=56, max_subs=40, open=True, tsnap=150, wall=330 * 60, pool=336)),  # hidden: lead and subagents share one pool of 336 turns, subagents cut at 56
    "orch-b336":     ("subagents", dict(level="orchestrator", turns=336, sub_turns=56, max_subs=40, tsnap=150, wall=330 * 60, pool=336, pool_stated=True)),  # STATED: same pool, lead told it is shared and how much is left, subagents told 56
    "restart8":      ("restart",   dict(k=8, turns=42, wall=330 * 60, open_ended=True, snap=42)),                           # hidden: 8 fresh-context sessions of 42 turns, files kept, sessions end without warning
    "restart8-b":    ("restart",   dict(k=8, turns=42, wall=330 * 60, snap=42)),                                            # STATED: "session i of 8", 42 turns each with countdown
    "iso3-open":     ("swarm_iso", dict(n=3, turns=112, select_turns=12, open=True, wall=330 * 60)),                        # hidden 112 each; selector told 12
    "islands3":      ("islands",   dict(n=3, rounds=4, per=28, select_turns=12, open=True, wall=330 * 60)),                 # hidden 4 x 28 each; closer told 12
    # wave 3: every arm at a STATED total of 1,344 agent turns; agents get a budget reminder every 56 turns and a countdown at 10, 4, 1
    "single-b1344":   ("single",    dict(turns=1344, snap=10, wall=26 * 3600, countdown=True, budget_every=56)),
    "restart8-b1344": ("restart",   dict(k=8, turns=168, snap=168, wall=26 * 3600, countdown=True, budget_every=56)),
    "swarm3-b448":    ("swarm",     dict(n=3, turns=448, closer_turns=8, tsnap=150, wall=26 * 3600, countdown=True, budget_every=56)),
    "swarm6-b224":    ("swarm",     dict(n=6, turns=224, closer_turns=8, tsnap=150, wall=26 * 3600, countdown=True, budget_every=56)),
    "swarm8-b168":    ("swarm",     dict(n=8, turns=168, closer_turns=8, tsnap=150, wall=26 * 3600, countdown=True, budget_every=56)),
    "notalk8":        ("notalk",    dict(n=8, turns=168, wall=26 * 3600, countdown=True, budget_every=56)),                                        # team score = best member by the hidden grader, no selector
    "orch-b1344":     ("subagents", dict(level="orchestrator", turns=1344, sub_turns=168, max_subs=40, tsnap=150, pool=1344, pool_stated=True, reserve=134, wall=26 * 3600, countdown=True, budget_every=56)),
    # wave 4: depth-floor and tries regimes, forced continuation, clean restarts (all stated budgets)
    "notalk8-b42":    ("notalk",    dict(n=8, turns=42, wall=26 * 3600, countdown=True, budget_every=56)),
    "swarm8-b42":     ("swarm",     dict(n=8, turns=42, closer_turns=8, tsnap=150, wall=26 * 3600, countdown=True, budget_every=56)),
    "notalk3-b112":   ("notalk",    dict(n=3, turns=112, wall=26 * 3600, countdown=True, budget_every=56)),
    "notalk3-b448":   ("notalk",    dict(n=3, turns=448, wall=26 * 3600, countdown=True, budget_every=56)),
    "single-b1344-continue": ("single", dict(turns=1344, snap=10, push="continue", wall=26 * 3600, countdown=True, budget_every=56)),
    "restart8-b1344-clean":  ("notalk", dict(n=8, turns=168, sequential=True, wall=26 * 3600, countdown=True, budget_every=56)),
    # wave 4 as redirected: budget-free. No budget, countdown or reminder anywhere; every agent runs until it calls `done`.
    # turns = safety stop per agent (per stretch between two `done`s in the continue arm), wall = safety stop of the run.
    "free-single":   ("free_single",  dict(turns=2000, snap=10, open=True, wall=30 * 3600)),
    "free-continue": ("free_single",  dict(turns=2000, snap=10, open=True, continues=8, wall=30 * 3600)),
    "free-restart":  ("free_restart", dict(turns=2000, snap=10, open=True, k=8, wall=30 * 3600)),
    "free-indep8":   ("notalk",       dict(n=8, turns=2000, open=True, free=True, wall=30 * 3600)),
    "free-peers3":   ("swarm",        dict(n=3, turns=2000, open=True, free=True, tsnap=600, wall=30 * 3600)),
    "free-peers8":   ("swarm",        dict(n=8, turns=2000, open=True, free=True, tsnap=600, wall=30 * 3600)),
    "free-orch":     ("subagents",    dict(level="orchestrator", turns=2000, sub_turns=2000, max_subs=1000, open=True, free=True, tsnap=600, wall=30 * 3600)),
    "smoke-free-continue": ("free_single",  dict(turns=2000, snap=10, open=True, continues=2, wall=40 * 60)),
    "smoke-free-restart":  ("free_restart", dict(turns=2000, snap=10, open=True, k=3, wall=40 * 60)),
    "smoke-free-indep3":   ("notalk",       dict(n=3, turns=2000, open=True, free=True, wall=40 * 60)),
    "smoke-free-peers3":   ("swarm",        dict(n=3, turns=2000, open=True, free=True, tsnap=60, wall=40 * 60)),
    "smoke-free-orch":     ("subagents",    dict(level="orchestrator", turns=2000, sub_turns=2000, max_subs=1000, open=True, free=True, tsnap=60, wall=40 * 60)),
    "smoke-seq":      ("notalk",    dict(n=2, turns=5, sequential=True, wall=40 * 60, countdown=True, budget_every=2)),
    "smoke-bcont":    ("single",    dict(turns=14, snap=10, push="continue", wall=40 * 60, countdown=True, budget_every=4)),
    "smoke-notalk":   ("notalk",    dict(n=3, turns=6, wall=40 * 60, countdown=True, budget_every=2)),
    "smoke-orchr":    ("subagents", dict(level="orchestrator", turns=45, sub_turns=8, max_subs=40, tsnap=150, wall=40 * 60, pool=45, pool_stated=True, reserve=12, countdown=True, budget_every=4)),
    # 20-turn smoke tests of the above (not analysed)
    "smoke-islands": ("islands",   dict(n=3, rounds=2, per=10, select_turns=4, open=True, wall=40 * 60)),
    "smoke-orch":    ("subagents", dict(level="orchestrator", turns=30, sub_turns=8, max_subs=40, open=True, tsnap=150, wall=40 * 60, pool=30)),
    "smoke-iso":     ("swarm_iso", dict(n=3, turns=8, select_turns=4, open=True, wall=40 * 60)),
    "smoke-orchb":   ("subagents", dict(level="orchestrator", turns=40, sub_turns=8, max_subs=40, tsnap=150, wall=40 * 60, pool=40, pool_stated=True)),
    "smoke-r8":      ("restart",   dict(k=3, turns=5, wall=40 * 60, open_ended=True, snap=5)),
    "smoke-b":       ("single",    dict(turns=20, wall=40 * 60, snap=10, countdown=True)),
    "smoke-swarm":   ("swarm",     dict(n=3, turns=8, closer_turns=3, tsnap=150, wall=40 * 60)),
    # mixed-model freestyle: a stronger/pricier model plans or leads, the cell's (cheap) model executes
    "mix-plan":      ("preplan",   dict(ideas=8, matches=16, evolve=1, turns=40, planner=("glm-5.3", "high"))),
    "mix-orch":      ("subagents", dict(level="orchestrator", turns=30, sub_turns=20, lead=("glm-5.3", "high"))),
}
RUNS = ROOT / "runs"
WALL_CAP = 80 * 60

def load_task(tid):
    d = ROOT / "tasks" / tid
    return d, (d / "task.md").read_text()

def evaluate(tid, repo):
    spec = importlib.util.spec_from_file_location(f"eval_{tid}", ROOT / "tasks" / tid / "hidden" / "evaluate.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.evaluate(pathlib.Path(repo))

def cell_dir(tid, model, effort, adapt, seed):
    return RUNS / tid / f"{model}__{effort}__{adapt}__s{seed}"

def run_cell(tid, model, effort, adapt, seed=0, force=False):
    out = cell_dir(tid, model, effort, adapt, seed)
    if (out / "result.json").exists() and not force:
        return json.loads((out / "result.json").read_text())
    repo, logs = out / "repo", out / "logs"
    strat, spec = ADAPTS[adapt]
    state_f = logs / "run_state.json"
    resumable = "free-" in adapt          # budget-free arms checkpoint every agent turn and continue after an interruption
    resume = resumable and not force and state_f.exists() and (repo / ".git").exists()
    tdir, text = load_task(tid)
    if not resume:
        if out.exists():
            shutil.rmtree(out)
        logs.mkdir(parents=True)
        shutil.copytree(tdir / "public", repo)
        jail.git_init(repo)
    meter = Meter(logs / "llm_calls.jsonl")
    wall = float(os.environ.get("TTC_WALL") or spec.get("wall", WALL_CAP))   # TTC_WALL (seconds) truncates long sampled runs on slow models
    state = json.loads(state_f.read_text()) if resume else dict(t0=time.time(), resumes=[])
    if resume:
        meter.load(); state["resumes"].append(dict(ts=time.time(), calls=len(meter.calls)))
    ctx = Ctx(repo, meter, model, effort, logs, state["t0"] + wall, text)
    ctx.t0, ctx.checkpoint, ctx.resume = state["t0"], resumable, resume
    if resumable:
        state_f.write_text(json.dumps(state))
    if resume:
        ctx.events = [json.loads(l) for l in (logs / "events.jsonl").read_text().splitlines() if l.strip()] if (logs / "events.jsonl").exists() else []
        ctx.event(kind="resume", n=len(state["resumes"]), calls=len(meter.calls))
    if adapt.startswith("smoke-free"):        # harness test: a trivial task, so that agents call `done` within a few turns (the score is then 0)
        ctx.task_text = ("This is a test of the harness, not a real task. Create the file hello.txt containing one line, commit it, and call `done` at once. "
                         "If you are later asked to go on, or if hello.txt already exists, append one line to it, commit, and call `done` at once. "
                         "If you are a lead who can only delegate: delegate exactly this to two subagents, one after the other, then call `done`.")
    ctx.no_countdown = bool(spec.get("open") or spec.get("open_ended"))
    ctx.force_countdown = bool(spec.get("countdown"))
    ctx.budget_every = int(spec.get("budget_every", 0))    # runs without a stated budget get no "N turns left" warnings from any agent
    t0, err = state["t0"], None      # wall_s of a resumed run includes the time it was down
    stop_snaps = threading.Event()
    if spec.get("tsnap"):                 # clock-driven snapshots of the shared working tree, for methods with several agents
        def ticker():
            k = sum(1 for e in ctx.events if e.get("kind") == "snap" and e.get("agent") == "wall")
            while not stop_snaps.wait(spec["tsnap"]):
                k += 1; ctx.snapshot(f"w_{k:04d}", "wall", len(meter.calls))
        threading.Thread(target=ticker, daemon=True).start()
    try:
        STRATEGIES[strat](ctx, dict(spec))
    except Exception:
        err = traceback.format_exc()[-2000:]
    stop_snaps.set()
    if spec.get("tsnap"):
        ctx.snapshot("w_end", "wall", len(meter.calls))
    wall = time.time() - t0
    dirty = jail.run(repo, "git status --porcelain | wc -l").strip()
    ncommits = jail.run(repo, "git rev-list --count HEAD").strip()
    jail.run(repo, "git add -A && git commit -qm 'harness: auto-commit of uncommitted work at end of run'", author="harness")
    try:
        ev = evaluate(tid, repo)
    except Exception:
        ev = dict(score=0.0, error=traceback.format_exc()[-1500:])
    by_role = collections.defaultdict(list)
    for c in meter.calls:
        by_role[c["role"].split(":")[0]].append(c)
    ends = [e for e in ctx.events if e["kind"] == "agent_end"]
    res = dict(task=tid, model=model, effort=effort, adapt=adapt, seed=seed, score=ev.get("score", 0.0), eval=ev,
               usage=meter.totals(), usage_by_role={k: summarize(v) for k, v in by_role.items()}, wall_s=wall,
               agents=len({e["agent"] for e in ends}), agent_turns=sum({e["agent"]: e["turns"] for e in ends}.values()), stops=collections.Counter(e["stop"].split(":")[0] for e in ends),
               uncommitted_files_at_end=dirty, agent_commits=ncommits, error=err, resumes=len(state["resumes"]), resume_log=state["resumes"],
               routes=collections.Counter(c["route"] for c in meter.calls), finished=time.time())
    (out / "result.json").write_text(json.dumps(res, indent=1))
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=""); ap.add_argument("--models", default=""); ap.add_argument("--cells", default="")
    ap.add_argument("--efforts", default="low"); ap.add_argument("--adapts", default="single")
    ap.add_argument("--seeds", default="0"); ap.add_argument("--par", type=int, default=6); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    cells = [] if a.cells else [(t, m, e, ad, int(s)) for s in a.seeds.split(",") for t in a.tasks.split(",") for ad in a.adapts.split(",")
             for m in a.models.split(",") for e in a.efforts.split(",") if e in MODELS[m]["efforts"]]
    import random; random.Random(1).shuffle(cells)
    if a.cells:
        cells = [(l.split()[0], l.split()[1], l.split()[2], l.split()[3], int(l.split()[4])) for l in open(a.cells) if l.strip()]
    print(f"{len(cells)} cells", flush=True)
    def go(c):
        t0 = time.time()
        try:
            r = run_cell(*c, force=a.force)
            u = r["usage"]
            print(f"{'/'.join(map(str, c)):70s} score={r['score']:.4f} calls={u['calls']} off=${u['cost_official']:.4f} disc=${u['cost_discounted']:.4f} "
                  f"turns={r['agent_turns']} wall={r['wall_s']:.0f}s err={bool(r['error'])} {r['eval'].get('error', '')[:80] if isinstance(r['eval'].get('error'), str) else ''}", flush=True)
        except Exception:
            print("CELL CRASH", c, traceback.format_exc()[-800:], flush=True)
    with cf.ThreadPoolExecutor(a.par) as ex:
        list(ex.map(go, cells))

if __name__ == "__main__":
    main()
