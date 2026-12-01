"""Test-time-compute adaptations. Each takes a Ctx and a spec dict and drives agents until the repo is final."""
import threading, time, json
from .agent import Agent, fn
from . import ideas, ideas2, jail

CORE = """You are an autonomous research engineer working alone in a sandboxed Linux repository at /work (no network).
Available: bash, Python 3.13 (numpy, scipy, sympy, networkx, pandas), gcc/g++, rustc/cargo, go, node. One CPU core and at most 60 seconds per command.
Your goal is the best possible final result on the task, delivered as a finished git repository:
- the deliverable follows the task's interface contract EXACTLY (a hidden evaluator will run it; a broken interface scores zero);
- REPORT.md states what you tried, what worked, what did not, and your measured results (only claims you actually verified);
- everything is committed to git (small, meaningful commits) before you call `done`.
Work iteratively: get a correct simple baseline committed early, measure with the provided local tools, then improve. Budget: {turns} tool-using turns."""

NO_BUDGET = "There is no turn budget. Keep working for as long as you are still improving the result, and call `done` when you are not."

def _run_all(fn, n):
    """Run fn(i) for i < n in threads; an exception in any of them is re-raised (a silent dead thread would look like a finished agent)."""
    errs = []
    def wrap(i):
        try:
            fn(i)
        except Exception:
            import traceback; errs.append(traceback.format_exc()[-1500:])
    ths = [threading.Thread(target=wrap, args=(i,)) for i in range(n)]
    [t.start() for t in ths]; [t.join() for t in ths]
    if errs:
        raise RuntimeError("agent thread crashed: " + errs[0])

def task_prompt(ctx):
    return "<task>\n" + ctx.task_text + "\n</task>\n\nThe task files are already in /work. Begin."

class _As:
    """View of a Ctx with a different model/effort (for mixed-model strategies); shares meter and events."""
    snap_every = 0
    def __init__(self, ctx, model, effort):
        self.__dict__.update(ctx.__dict__); self._ctx = ctx; self.model, self.effort = model, effort
    def event(self, **kw):
        self._ctx.event(**kw)
    def snapshot(self, *a, **kw):
        return self._ctx.snapshot(*a, **kw)

RELAY_HINTS = "Keep NOTES.md current as you go (state, measured scores, dead ends, best next step) and commit working improvements as soon as you have them."
PUSH = "[harness] Noted. The session continues. Look at NOTES.md and your measured scores, then keep improving the result; if the scores have stopped improving, try a structurally different approach."

def _core(spec, turns):
    """System prompt of a full agent; open = no stated budget (the harness ceiling is far away and not announced)."""
    sys = CORE.format(turns=turns)
    if spec.get("open"):
        sys = sys.replace(f"Budget: {turns} tool-using turns.", NO_BUDGET); assert NO_BUDGET in sys
    return sys

def single(ctx, spec):
    turns = spec.get("turns", 60)
    sys = CORE.format(turns=turns)
    if spec.get("open"):   # no stated budget: the agent decides when it is finished (the harness ceiling is far away and not announced)
        sys = sys.replace(f"Budget: {turns} tool-using turns.", "There is no turn budget. Keep working for as long as you are still improving the result, and call `done` when you are not.")
        assert "no turn budget" in sys
    ctx.snap_every = spec.get("snap", 0)
    bare = spec.get("push") == "continue"      # the minimal version: no extra advice, and a `done` is answered with the single word "Continue."
    a = Agent(ctx, "main", sys + ("\n\n" + RELAY_HINTS if spec.get("push") and not bare else ""), max_turns=turns)
    a.loop(task_prompt(ctx))
    # push: the control for the relay. Same advice, same total turns, same "keep going" pressure - but one memory.
    # The relay starts a new session whatever the previous one did, so here a `done` is answered with a request to continue.
    while spec.get("push") and a.stop_reason in ("done", "no_tool_calls") and a.turns < turns and time.time() < ctx.deadline:
        ctx.event(kind="push", agent="main", turns=a.turns)
        a.loop("Continue." if bare else PUSH)

def restart(ctx, spec):
    """One agent, budget split into sequential fresh sessions (the control from 'Swarms do not yet raise the roof').
    open_ended: sessions are not told how many there are or how many turns they have (clean continuous sampling)."""
    k, turns = spec.get("k", 3), spec.get("turns", 30)
    ctx.snap_every = spec.get("snap", 0)
    for i in range(k):
        if time.time() > ctx.deadline:
            break
        if spec.get("open_ended"):
            sys = CORE.format(turns=turns).replace(f"Budget: {turns} tool-using turns.", "Your session is short and ends without warning.") + f"""

You work in a relay of sessions. Each session starts with a fresh memory; the repository is the only thing that persists, and another session will continue from whatever you leave.
{'Earlier sessions already worked on this: FIRST read NOTES.md, REPORT.md and `git log --stat | head -40` to see the state, then continue improving the result rather than starting over. If the last measured scores in NOTES.md stopped improving, try a structurally different approach.' if i else ''}
{RELAY_HINTS}"""
            assert "ends without warning" in sys
        else:
            sys = CORE.format(turns=turns) + f"""

This is session {i + 1} of {k}. Each session starts with a fresh memory; the repository is the only thing that persists.
{'Earlier sessions already worked on this: FIRST read NOTES.md, REPORT.md and `git log --stat` to see the state, then continue improving the result rather than starting over.' if i else ''}
Before calling done, update NOTES.md: current state, measured scores, dead ends, and the most promising next step for the next session."""
        a = Agent(ctx, f"s{i + 1}", sys, max_turns=turns)
        if spec.get("open_ended"):
            a.quiet = True          # no "N turns left" countdown: the session simply ends
        a.loop(task_prompt(ctx))

def preplan(ctx, spec):
    pctx = _As(ctx, *spec["planner"]) if spec.get("planner") else ctx
    ranked, log = ideas.tournament(pctx, ctx.task_text, spec.get("ideas", 4), spec.get("matches", 6), spec.get("evolve", 0))
    (ctx.logdir / "plan.json").write_text(json.dumps(dict(ranked=ranked, log=log), indent=1))
    turns = spec.get("turns", 60)
    plan = ideas.render(ranked, 2) if ranked else "(planning produced nothing)"
    prompt = task_prompt(ctx) + f"""

A planning committee generated {len(ranked)} candidate approaches and ranked them by an Elo tournament of pairwise debates. The top two:

{plan}

Execute the rank-1 plan (borrowing from rank 2 where it helps). The planners could not run code: if measurements contradict the plan, trust the measurements and adapt."""
    sys = CORE.format(turns=turns)
    if spec.get("open"):
        sys = sys.replace(f"Budget: {turns} tool-using turns.", NO_BUDGET); assert NO_BUDGET in sys
    ctx.snap_every = spec.get("snap", 0)
    Agent(ctx, "main", sys, max_turns=turns).loop(prompt)

def plantool(ctx, spec):
    turns, n, m = spec.get("turns", 60), spec.get("ideas", 4), spec.get("matches", 6)
    state = {"calls": 0}
    def brainstorm(args, agent):
        if state["calls"] >= spec.get("max_calls", 4):
            return "brainstorm budget exhausted; proceed with what you have."
        state["calls"] += 1
        q = str(args.get("question", ""))[:6000]
        ranked, log = ideas.tournament(ctx, ctx.task_text, n, m, 0, extra=f"\nThe engineer currently asks:\n<question>\n{q}\n</question>\nAnswer that question in the context of the task.\n", role=f"brainstorm{state['calls']}", seed=state["calls"])
        return f"{len(ranked)} ideas generated and ranked by Elo tournament ({len(log)} pairwise debates). Top 3:\n\n" + ideas.render(ranked, 3)
    tool = fn("brainstorm", "Ask an idea committee: several independent thinkers each propose an approach to your question, the proposals "
              "are ranked by an Elo tournament of pairwise debates, and you get the top 3. They see the task but NOT your repository, so include "
              "relevant findings/measurements in the question. Use it for the initial strategy and whenever you are stuck or plateauing.",
              {"question": {"type": "string"}}, ["question"])
    ctx.snap_every = spec.get("snap", 0)
    sys = _core(spec, turns) + ("\nYou also have a `brainstorm` tool (an idea committee whose proposals are ranked by an Elo tournament). "
          "Your first action after reading the task files must be a `brainstorm` call for the overall strategy; call it again whenever progress stalls or you face a design decision with several plausible options.")
    Agent(ctx, "main", sys, max_turns=turns, extra_tools={"brainstorm": (tool, brainstorm)}).loop(task_prompt(ctx))

SUB_SYS = """You are a subagent working in a shared sandboxed repository at /work (no network; bash, Python 3.13 with numpy/scipy/sympy/networkx/pandas, gcc/g++, rust, go, node).
A lead agent delegated one piece of a larger task to you. Do exactly that piece, verify it, commit your files (`git add <your files> && git commit`; if .git/index.lock exists, wait a second and retry), then call `done` with a precise report: what you built, measured numbers, file paths, problems. Other subagents may be editing other files concurrently: do not touch files outside your assignment. Budget: {turns} turns."""

DELEG = {
    "available": "\nYou also have a `delegate` tool that hands a self-contained piece of work to a subagent with its own fresh context.",
    "encouraged": "\nYou have a `delegate` tool that hands a self-contained piece of work to a subagent with its own fresh context. Use it actively: delegate "
                  "well-scoped implementation, experiments, alternative approaches and verification to subagents, several in parallel (multiple `delegate` calls in one turn run "
                  "concurrently) when the pieces touch different files. Keep for yourself: understanding the task, decomposition, integration, final checks.",
    "orchestrator": "\nYou are the LEAD and you do not write code or run experiments yourself: you only have read-only `inspect` (bash on a read-only view of the repo), "
                    "and `delegate`. Delegate essentially all work - baseline, improvements, alternative approaches, measurement, report writing, commits - to subagents, several in "
                    "parallel when the pieces touch different files (multiple `delegate` calls in one turn run concurrently). Your job: decomposition, precise briefs, "
                    "reading results, deciding what to do next, and making sure the final repository is complete and committed.",
}

def subagents(ctx, spec):
    level, turns, sub_turns = spec.get("level", "available"), spec.get("turns", 40), spec.get("sub_turns", 30)
    if spec.get("pool"):       # equal-total-turn design: lead and subagents draw from one pool; the last `reserve` turns are the lead's
        ctx.pool = dict(left=spec["pool"], lead="lead", reserve=spec.get("reserve", 0))
    n = {"k": len(list(ctx.logdir.glob("agent_sub*.jsonl"))) if getattr(ctx, "resume", False) else 0}      # resumed run: new subagents get new names
    def delegate(args, agent):
        with ctx.lock:
            n["k"] += 1; k = n["k"]
        if getattr(ctx, "pool", None) and ctx.pool.get("reserve") and ctx.pool["left"] <= ctx.pool["reserve"]:
            # the reserved final allotment: no more subagents; the lead gets write tools to integrate
            from .agent import BASH, WRITE
            if "bash" not in [t["function"]["name"] for t in agent.tools]:
                agent.tools[:0] = [BASH, WRITE]; ctx.event(kind="lead_integrates", left=ctx.pool["left"])
            return (f"delegation is closed: the remaining {ctx.pool['left']} turns are reserved for you. You now have `bash` and `write_file` yourself: "
                    "integrate what the subagents left, verify the deliverable against the interface contract, write REPORT.md, commit, and call done.")
        if k > spec.get("max_subs", 12) or (getattr(ctx, "pool", None) and ctx.pool["left"] <= 0):
            return "delegation budget exhausted."
        brief = str(args.get("task", ""))
        ssys = SUB_SYS.format(turns=sub_turns)
        if spec.get("open"):
            ssys = ssys.replace(f"Budget: {sub_turns} turns.", "There is no turn budget: finish the assignment properly, then report."); assert "no turn budget" in ssys
        sub = Agent(ctx, f"sub{k}", ssys, max_turns=sub_turns)
        ctx.event(kind="delegate", n=k, brief=brief[:1500])
        out = sub.loop(f"Overall task (for context only):\n<task>\n{ctx.task_text}\n</task>\n\nYour assignment from the lead:\n<assignment>\n{brief}\n</assignment>")
        tail = f"\n[shared budget: {ctx.pool['left']} turns left for you and all subagents together]" if spec.get("pool_stated") else ""
        if spec.get("reserve") and ctx.pool["left"] <= ctx.pool["reserve"]:
            tail += " Delegation is now closed; call `delegate` once more to receive your own tools for the final integration."
        return f"[subagent sub{k} finished after {sub.turns} turns, stop={sub.stop_reason}]\n{out}"[:6000] + tail
    dtool = fn("delegate", "Hand a self-contained assignment to a subagent. It shares the repository but starts with NO memory of your conversation: the brief must "
               "contain everything needed (goal, files to create/modify, interfaces, how to verify, what to report back). Returns the subagent's final report.",
               {"task": {"type": "string"}}, ["task"])
    extra = {"delegate": (dtool, delegate)}
    base = ("bash", "write_file")
    if level == "orchestrator":
        itool = fn("inspect", "Run a bash command on a READ-ONLY view of the repository (cat, ls, git log, running existing scripts that do not write files).",
                   {"command": {"type": "string"}, "timeout_s": {"type": "integer"}}, ["command"])
        extra["inspect"] = (itool, lambda a, ag: jail.run(ctx.workdir, str(a.get("command", "")), timeout=a.get("timeout_s") or 60, readonly=True))
        base = ()
    lm, le = spec.get("lead") or (None, None)
    lsys = CORE.format(turns=turns)
    if spec.get("open"):
        lsys = lsys.replace(f"Budget: {turns} tool-using turns.", NO_BUDGET); assert NO_BUDGET in lsys
    if spec.get("pool_stated"):
        lsys += (f"\nThe budget of {spec['pool']} turns is SHARED: every turn of every subagent counts against it, as do your own. A subagent gets at most {sub_turns} turns. "
                 "Each delegate result tells you how many turns are left; when none are left everything stops, so have a working, committed deliverable well before that.")
        if spec.get("reserve"):
            lsys += (f"\nThe last {spec['reserve']} turns of the budget are reserved for you: once only that many are left, running subagents are stopped, delegation closes, "
                     "and you receive `bash` and `write_file` to integrate, verify and commit the final deliverable yourself.")
    lead = Agent(ctx, "lead", lsys + DELEG[level], max_turns=turns, extra_tools=extra, base_tools=base, model=lm, effort=le); lead.loop(task_prompt(ctx))
    if spec.get("free"):
        mark(ctx, "lead", lead)

SWARM_SYS = """You are agent {name}, one of {n} peer agents working CONCURRENTLY in one shared sandboxed repository at /work (no network; bash, Python 3.13 with numpy/scipy/sympy/networkx/pandas, gcc/g++, rust, go, node). There is no manager. The team's goal is the best possible final result on the task, delivered as a finished git repository: the deliverable follows the interface contract EXACTLY (a hidden evaluator runs it), REPORT.md states verified results, everything committed.
{coord}
Git: one shared working tree. Commit only your own files (`git add <paths> && git commit -m ...`); if .git/index.lock exists, wait a second and retry. Never run destructive git commands (reset --hard, checkout ., clean, rebase) and never delete or rewrite a peer's files; to change the shared deliverable file, first make sure your version measures BETTER than the current one with the local scorer, then replace it in one commit and announce it.
Budget: {turns} turns each. When your lane is finished and you have nothing left that would improve the team's result, write your handoff and call `done`."""

COORD_TALK = """Coordination works through two shared media:
1. The BOARD (tools `board_post`; new posts from peers are shown to you automatically after each of your turns). Posts are short, tagged, and are information, not orders:
   CLAIM <lane> - you are taking a lane of work (claims are social and expire if you go silent; before duplicating a claimed lane, pick another)
   RESULT - a measured number with the command or commit that produced it        WRONG - a correction to an earlier post or wiki line, with evidence
   DEAD_END - something that did not work and why (one line)                      PROPOSE - a decision you will act on unless someone objects on the board soon
   NOTE - anything else worth one line. No greetings, no acknowledgements.
2. The WIKI: the directory SWARM/ in the repo. SWARM/STATUS.md is the single page a newcomer reads first: current best deliverable + its measured score, lanes and owners, CONFIRMED findings (with evidence), DEAD ENDS, NEXT ideas. Append to it as you learn things; correct wrong lines explicitly instead of silently deleting them.
Protocol: read SWARM/STATUS.md and the board -> CLAIM a lane nobody holds (prefer the hardest valuable one; different approaches to the core problem are good lanes, so are a solid baseline, a test/benchmark harness, and verification of the leading result) -> work, measure -> post RESULT / DEAD_END and update STATUS.md -> repeat. At most two agents should work on the same thing. Before `done`, add a handoff section to SWARM/STATUS.md (state, open questions, next step)."""

COORD_NOTALK = """You have NO communication channel with your peers: no message board, and you must not create one (do not leave notes for other agents in files). You can only see the repository itself (files and git log) to infer what others have done. Choose work that is unlikely to duplicate what a peer is doing, and check `git log` regularly."""

def swarm(ctx, spec):
    n, turns, talk = spec.get("n", 3), spec.get("turns", 40), spec.get("talk", True)
    board, cursors, block = [], {}, threading.Lock()
    live = ctx.logdir / "board_live.json"                  # board and read positions, kept on disk so a resumed run has them
    if getattr(ctx, "resume", False) and live.exists():
        d = json.loads(live.read_text()); board, cursors = d["board"], d["cursors"]
    def keep():
        if getattr(ctx, "checkpoint", False):
            tmp = live.with_suffix(".tmp"); tmp.write_text(json.dumps(dict(board=board, cursors=cursors))); tmp.replace(live)
    if talk and not (getattr(ctx, "resume", False) and (ctx.workdir / "SWARM" / "STATUS.md").exists()):
        (ctx.workdir / "SWARM").mkdir(exist_ok=True)
        (ctx.workdir / "SWARM" / "STATUS.md").write_text("# STATUS (shared wiki page - read first, keep current)\n\n## Best deliverable so far\n(none yet)\n\n## Lanes and owners\n\n## CONFIRMED (with evidence)\n\n## DEAD ENDS\n\n## NEXT ideas\n\n## Handoffs\n")
    TAGS = ["CLAIM", "RESULT", "WRONG", "DEAD_END", "PROPOSE", "NOTE"]
    def mk(name):
        def post(args, agent):
            tag = str(args.get("tag", "NOTE")).upper()
            if tag not in TAGS:
                return f"rejected: tag must be one of {TAGS}"
            with block:
                board.append(dict(t=time.time(), by=name, tag=tag, text=str(args.get("text", ""))[:600])); keep()
            ctx.event(kind="board", by=name, tag=tag, text=str(args.get("text", ""))[:600])
            return "posted"
        def unread():
            with block:
                c = cursors.get(name, 0); new = [b for b in board[c:] if b["by"] != name]; cursors[name] = len(board); keep()
            if not new:
                return None
            return "[board - new posts]\n" + "\n".join(f"{b['by']} {b['tag']}: {b['text']}" for b in new[-30:])
        tool = fn("board_post", "Post one short tagged message to the shared board (visible to all peers).",
                  {"tag": {"type": "string", "enum": TAGS}, "text": {"type": "string", "description": "<= 600 chars"}}, ["tag", "text"])
        return ({"board_post": (tool, post)}, unread) if talk else ({}, None)
    def go(i):
        name = f"A{i + 1}"
        time.sleep(0 if getattr(ctx, "resume", False) else i * spec.get("stagger", 12))
        extra, unread = mk(name)
        sys = SWARM_SYS.format(name=name, n=n, turns=turns, coord=COORD_TALK if talk else COORD_NOTALK)
        if spec.get("open"):
            sys = sys.replace(f"Budget: {turns} turns each. When your lane", "There is no turn budget. When your lane"); assert "no turn budget" in sys
        a = Agent(ctx, name, sys, max_turns=turns, extra_tools=extra, pre_turn=unread); a.loop(task_prompt(ctx))
        if spec.get("free"):
            with order:
                had = marks(ctx)
                if not any(m["agent"] == name for m in had):
                    mark(ctx, f"p{len(had) + 1}", a)        # the shared tree as it stood when this peer stopped
    seq, order = [], threading.Lock()
    if spec.get("free"):
        _run_all(go, n)
    else:
        ths = [threading.Thread(target=go, args=(i,)) for i in range(n)]
        [t.start() for t in ths]; [t.join() for t in ths]
    (ctx.logdir / "board.json").write_text(json.dumps(board, indent=1))
    if spec.get("free"):       # budget-free peers: the run ends when the last peer has called `done`; there is no closer
        return
    # closer: one fresh short session to make sure the shared repo is actually a finished deliverable
    sys = CORE.format(turns=spec.get("closer_turns", 12)) + f"\nA team of {n} agents has just finished working on this repository. You are the closer: do NOT start new research. Verify the deliverable obeys the interface contract and runs, pick the best-measured version if several exist, make REPORT.md accurate and complete, commit, call done."
    if time.time() < ctx.deadline:
        Agent(ctx, "closer", sys, max_turns=spec.get("closer_turns", 12)).loop(task_prompt(ctx))

def preplan2(ctx, spec):
    pctx = _As(ctx, *spec["planner"]) if spec.get("planner") else ctx
    ranked, axes, log = ideas2.tournament(pctx, ctx.task_text, spec.get("axes", 4), spec.get("options", 4), spec.get("matches", 24), spec.get("sharpen", 0),
                                          files=ideas2.file_brief(ctx.workdir))
    (ctx.logdir / "plan2.json").write_text(json.dumps(dict(ranked=ranked, axes=axes, log=log), indent=1))
    turns = spec.get("turns", 40)
    prompt = task_prompt(ctx)
    if ranked:
        prompt += f"""

A planning committee broke the task into its {len(axes)} most consequential decisions, generated {len(ranked)} short competing bets, and ranked them by an Elo tournament of pairwise debates (each judged on expected gain over the obvious default):

{ideas2.portfolio(ranked, axes)}

How to use this: get the defaults working and committed first. Then work down the ranked bets: run a bet's quick check before investing in it, keep it only if your measurements confirm it, and drop it without regret otherwise. The committee could not run code: measurements beat rankings."""
    ctx.snap_every = spec.get("snap", 0)
    Agent(ctx, "main", _core(spec, turns), max_turns=turns).loop(prompt)

def plantool2(ctx, spec):
    turns = spec.get("turns", 40)
    state = {"calls": 0}
    def brainstorm(args, agent):
        if state["calls"] >= spec.get("max_calls", 4):
            return "brainstorm budget exhausted; proceed with what you have."
        state["calls"] += 1
        decision = str(args.get("decision", ""))[:1500]; default = str(args.get("current_approach", ""))[:1500]; ctxt = str(args.get("findings", ""))[:4000]
        axis = dict(name="engineer's question", question=decision, default=default or "what the engineer is doing now")
        extra = f"What the engineer has measured so far:\n<findings>\n{ctxt}\n</findings>\n" if ctxt else ""
        ranked, axes, log = ideas2.tournament(ctx, ctx.task_text, n_options=spec.get("options", 6), n_matches=spec.get("matches", 8), fixed_axis=axis, extra=extra,
                                              role=f"brainstorm{state['calls']}", seed=state["calls"])
        if not ranked:
            return "the committee produced nothing usable; proceed on your own judgement."
        return f"{len(ranked)} distinct options generated and ranked by Elo tournament ({len(log)} pairwise debates), best first:\n" + "\n".join(
            f"{k + 1}. **{d['title']}** (Elo {d['elo']:.0f}): {d['bet']}\n   quick check: {d['check']}" for k, d in enumerate(ranked[:4]))
    tool = fn("brainstorm", "Ask an idea committee about ONE decision. Several independent thinkers propose short, genuinely different options that must beat your "
              "current approach; the options are ranked by an Elo tournament of pairwise debates; you get the best four, each with a two-minute check. "
              "They see the task but NOT your repository, so state the decision precisely and include your measurements.",
              {"decision": {"type": "string", "description": "the single decision you face, one or two sentences"},
               "current_approach": {"type": "string", "description": "what you do now / would do by default"},
               "findings": {"type": "string", "description": "relevant measurements and observations so far"}}, ["decision", "current_approach"])
    ctx.snap_every = spec.get("snap", 0)
    sys = _core(spec, turns) + ("\nYou also have a `brainstorm` tool (an idea committee: short competing options for ONE decision, ranked by an Elo tournament). "
          "Get a simple baseline working first, then call `brainstorm` on the decision that matters most for the score, and again when progress stalls. Test an option's quick check before investing in it.")
    Agent(ctx, "main", sys, max_turns=turns, extra_tools={"brainstorm": (tool, brainstorm)}).loop(task_prompt(ctx))


# ---------------------------------------------------------------- swarm design prototypes (second round)
ISO_SYS = CORE + """
You are one of {n} engineers attempting this task INDEPENDENTLY, each in a private copy of the repository; you cannot see or contact the others. Afterwards a selector will measure every attempt with the local scorer and keep the best parts, so make your own attempt as strong as you can and leave it runnable, with measured results in REPORT.md.{lane}"""

SELECT_SYS = CORE + """
{n} engineers attempted this task independently. Their finished attempts are in the directories {dirs} (read-only reference copies inside this repository). You are the SELECTOR: do not start new research.
1. Measure every attempt the same way with the task's local scorer or verifier (run each from inside its own directory).
2. Build the final deliverable in the repository ROOT from the best measured attempt. Where the deliverable is a set of independent solution files or per-instance outputs, take the best one PER ITEM across attempts; otherwise copy the best attempt's deliverable and sources to the root.
3. Verify that the root deliverable obeys the interface contract and re-measure it. Write REPORT.md in the root: the measured table of all attempts, what you selected and why, and each attempt's approach in two lines. Commit and call done."""

def _lanes(ctx, n):
    """Diverse lanes by construction: top bets from the v2 idea tournament, at most one per decision axis first."""
    ranked, axes, log = ideas2.tournament(ctx, ctx.task_text, n_axes=max(3, n), n_options=3, n_matches=3 * n + 3, files=ideas2.file_brief(ctx.workdir), role="lanes")
    (ctx.logdir / "lanes.json").write_text(json.dumps(dict(ranked=ranked, axes=axes), indent=1))
    picked, seen = [], set()
    for d in ranked + ranked:
        if len(picked) >= n:
            break
        if d["axis"] in seen and len(seen) < len(axes) or d in picked:
            continue
        seen.add(d["axis"]); picked.append(d)
    return [f"[{axes[d['axis']]['name']}] {d['title']}: {d['bet']} (quick check: {d['check']})" for d in picked]

def swarm_iso(ctx, spec):
    """Independent attempts in private copies + a selector that measures and keeps the best (per item where possible)."""
    import shutil
    n, turns = spec.get("n", 3), spec.get("turns", 25)
    lanes = _lanes(ctx, n) if spec.get("lanes") else []
    dirs = []
    for i in range(n):
        d = ctx.workdir.parent / f"cand{i + 1}"
        shutil.copytree(ctx.workdir, d, ignore=shutil.ignore_patterns(".git")); jail.git_init(d); dirs.append(d)
    def go(i):
        sub = _As(ctx, ctx.model, ctx.effort); sub.workdir = dirs[i]
        lane = (f"\nTo keep the attempts different, you have been assigned this starting bet; get a simple baseline working, then pursue it first and judge it by measurement (drop it if it does not pay):\n{lanes[i]}" if i < len(lanes) else "")
        legs = spec.get("relay", 1); per = turns // legs
        for leg in range(legs):
            note = ""
            if legs > 1:
                note = (f"\nYour session ends after {per} turns and a fresh engineer with no memory continues from your files, so keep NOTES.md current: what you tried, the measured score of each, what failed, what to try next. Keep your best version committed."
                        if leg == 0 else
                        "\nYou are building on top of a previous engineer's work: another engineer worked on this task before you, in this same private copy, and what it left is still here. Continue the task. "
                        "Read NOTES.md and `git log --stat | head -30` first. Its best version is saved; your job now is to BEAT it. If its last few measured scores did not improve, switch to a structurally different approach instead of tuning.")
            isys = ISO_SYS.format(turns=per, n=n, lane=lane) + note
            if spec.get("open"):
                isys = isys.replace(f"Budget: {per} tool-using turns.", NO_BUDGET); assert NO_BUDGET in isys
            Agent(sub, f"I{i + 1}" + (f"r{leg + 1}" if legs > 1 else ""), isys, max_turns=per).loop(task_prompt(ctx))
    _run_all(go, n)
    for i, d in enumerate(dirs):
        jail.run(d, "git add -A && git commit -qm 'end of attempt' 2>/dev/null; true")
        shutil.copytree(d, ctx.workdir / f"attempt{i + 1}", ignore=shutil.ignore_patterns(".git", "__pycache__", "target"))
    try:        # for the record only (never shown to any agent): the hidden score of every member, so "best member" can always be reported
        from .runner import evaluate
        hid = [evaluate(ctx.logdir.parent.parent.name, d).get("score", 0.0) for d in dirs]
        (ctx.logdir / "members.json").write_text(json.dumps(dict(hidden=hid, best=max(range(n), key=lambda j: hid[j]) + 1)))
        ctx.event(kind="members", hidden=hid)
    except Exception as e:
        ctx.event(kind="members_error", error=str(e)[:200])
    st = spec.get("select_turns", 10)
    if time.time() < ctx.deadline:
        sel = _As(ctx, ctx.model, ctx.effort); sel.no_countdown = False      # the selector is told its budget, so it also gets the countdown
        Agent(sel, "selector", SELECT_SYS.format(turns=st, n=n, dirs=", ".join(f"attempt{i + 1}/" for i in range(n))), max_turns=st).loop(task_prompt(ctx))

def swarm2(ctx, spec):
    """Shared-directory swarm variants: pre-assigned lanes and/or a mid-run fresh-context restart of every agent."""
    n, turns, phases = spec.get("n", 3), spec.get("turns", 25), spec.get("phases", 1)
    lanes = _lanes(ctx, n) if spec.get("lanes") else []
    board, cursors, block = [], {}, threading.Lock()
    (ctx.workdir / "SWARM").mkdir(exist_ok=True)
    (ctx.workdir / "SWARM" / "STATUS.md").write_text("# STATUS (shared wiki page - read first, keep current)\n\n## Best deliverable so far\n(none yet)\n\n## Lanes and owners\n"
        + "".join(f"- A{i + 1}: {l}\n" for i, l in enumerate(lanes)) + "\n## CONFIRMED (with evidence)\n\n## DEAD ENDS\n\n## NEXT ideas\n\n## Handoffs\n")
    TAGS = ["CLAIM", "RESULT", "WRONG", "DEAD_END", "PROPOSE", "NOTE"]
    def mk(name):
        def post(args, agent):
            tag = str(args.get("tag", "NOTE")).upper()
            if tag not in TAGS:
                return f"rejected: tag must be one of {TAGS}"
            with block:
                board.append(dict(t=time.time(), by=name, tag=tag, text=str(args.get("text", ""))[:600]))
            ctx.event(kind="board", by=name, tag=tag, text=str(args.get("text", ""))[:600])
            return "posted"
        def unread():
            with block:
                c = cursors.get(name, 0); new = [b for b in board[c:] if b["by"] != name]; cursors[name] = len(board)
            return "[board - new posts]\n" + "\n".join(f"{b['by']} {b['tag']}: {b['text']}" for b in new[-30:]) if new else None
        tool = fn("board_post", "Post one short tagged message to the shared board (visible to all peers).",
                  {"tag": {"type": "string", "enum": TAGS}, "text": {"type": "string", "description": "<= 600 chars"}}, ["tag", "text"])
        if spec.get("pull"):   # pull-only: nothing is pushed into anyone's context; agents read the board when they choose
            def read(args, agent):
                return unread() or "no new posts"
            rtool = fn("board_read", "Read the board posts you have not seen yet (titles and text). Nothing is pushed to you: read when it is worth a turn, e.g. before starting a new experiment.", {}, [])
            return {"board_post": (tool, post), "board_read": (rtool, read)}, None
        return {"board_post": (tool, post)}, unread
    per = turns // phases
    for ph in range(phases):
        def go(i, ph=ph):
            name = f"A{i + 1}" + (f"p{ph + 1}" if phases > 1 else "")
            time.sleep(i * 8)
            extra, unread = mk(name)
            sys = SWARM_SYS.format(name=name, n=n, turns=per, coord=COORD_TALK)
            if spec.get("pull"):
                sys = sys.replace("new posts from peers are shown to you automatically after each of your turns", "posts are NOT pushed to you: call `board_read` when it is worth it, for example before starting each new experiment, since a peer may already have tried your idea")
                sys += "\nPost only a clear WIN or a clear FAILURE, with the exact change and the measured number: a post a peer can act on beats a claim of progress, and a falsified idea saves the others turns. Posting and reading are your choice."
            if i < len(lanes):
                sys += f"\nYour lane is pre-assigned (it is listed in SWARM/STATUS.md; do not re-negotiate it): {lanes[i]}\nGet a baseline in place if nobody has, pursue your lane, judge it by measurement, and report the result on the board."
            if phases > 1:
                sys += (f"\nThis is work period {ph + 1} of {phases}. Every agent starts each period with a FRESH memory: SWARM/STATUS.md, the board and the repository are all that persist. "
                        + ("First read SWARM/STATUS.md and `git log --stat | head -40`, then continue from the best measured state instead of starting over. " if ph else "")
                        + "Before your turns run out, write what you learned, your measured numbers and the best next step into SWARM/STATUS.md.")
            Agent(ctx, name, sys, max_turns=per, extra_tools=extra, pre_turn=unread).loop(task_prompt(ctx))
        ths = [threading.Thread(target=go, args=(i,)) for i in range(n)]
        [t.start() for t in ths]; [t.join() for t in ths]
    (ctx.logdir / "board.json").write_text(json.dumps(board, indent=1))
    ct = spec.get("closer_turns", 8)
    sys = CORE.format(turns=ct) + f"\nA team of {n} agents has just finished working on this repository. You are the closer: do NOT start new research. Verify the deliverable obeys the interface contract and runs, pick the best-measured version if several exist, make REPORT.md accurate and complete, commit, call done."
    if time.time() < ctx.deadline:
        Agent(ctx, "closer", sys, max_turns=ct).loop(task_prompt(ctx))

ISLAND_SYS = CORE + """
You are one of {n} engineers attempting this task INDEPENDENTLY, each in a private copy of the repository; you cannot contact the others. From time to time the harness measures every attempt with the task's local scorer and shows you the standings; a read-only copy of the leading attempt is then placed in peers/leader/ inside your repository (do not edit it; take from it whatever measures better than yours). At the end the best measured deliverable is kept, so keep your own deliverable runnable and committed at all times."""

CHALLENGER = """
You are replacing an engineer whose attempt was behind. Your repository is a copy of the LEADING attempt (its measured standing is in the first message below). Others keep refining that line of work, so do not repeat it: read its notes and REPORT.md, then look for what it has NOT explained or exploited. Treat every statement in its notes that something is impossible, random, irreducible or a dead end as unverified, and re-examine the most valuable of them from scratch with a different method. Keep the inherited deliverable working; replace it only with something that measures better."""

def islands(ctx, spec):
    """Population search with measured selection: n isolated attempts, synchronised rounds; after each round the harness scores every
    attempt with the PUBLIC local scorer, shows standings, publishes the leader (per-item best where items are files) into peers/leader/,
    and restarts the worst attempt from the leader with a fresh context. The final deliverable is the best measured one."""
    import shutil
    from . import pubscore
    tid = ctx.logdir.parent.parent.name
    n, rounds, per = spec.get("n", 3), spec.get("rounds", 4), spec.get("per", 28)
    dirs, agents, gen, hist = [], [None] * n, [0] * n, []
    def isys(extra=""):
        s = ISLAND_SYS.format(turns=rounds * per, n=n).replace(f"Budget: {rounds * per} tool-using turns.", NO_BUDGET)
        assert NO_BUDGET in s
        return s + extra
    for i in range(n):
        d = ctx.workdir.parent / f"island{i + 1}"
        shutil.copytree(ctx.workdir, d, ignore=shutil.ignore_patterns(".git")); jail.git_init(d); dirs.append(d)
    def mk(i, extra=""):
        sub = _As(ctx, ctx.model, ctx.effort); sub.workdir = dirs[i]
        a = Agent(sub, f"I{i + 1}" + (f"g{gen[i]}" if gen[i] else ""), isys(extra), max_turns=0); a.quiet = True
        return a
    agents = [mk(i) for i in range(n)]
    msgs = [task_prompt(ctx)] * n
    def copy_tree(src, dst):
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "target", "peers"))
    def leader_tree(scores, best):
        """Leading attempt; where items are separate files, each file from the attempt that scores best on it."""
        lead = ctx.workdir.parent / "leader"; copy_tree(dirs[best], lead)
        pat = pubscore.item_file(tid)
        if pat:
            for k in set().union(*[set(s) for s in scores]):
                j = max(range(n), key=lambda j: scores[j].get(k, 0.0))
                if scores[j].get(k, 0.0) > scores[best].get(k, 0.0) and (dirs[j] / pat.format(item=k)).exists():
                    (lead / pat.format(item=k)).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(dirs[j] / pat.format(item=k), lead / pat.format(item=k))
        return lead
    def measure():
        out = []
        for d in dirs:
            try:
                out.append(pubscore.items(tid, d))
            except Exception as e:
                out.append({}); ctx.event(kind="pubscore_error", error=str(e)[:200])
        return out
    fmt = lambda s: ("no valid deliverable" if not s or max(s.values()) <= 0 else "mean %.4g over %d items [%s]" % (sum(s.values()) / len(s), len(s), ", ".join(f"{k}={v:.4g}" for k, v in sorted(s.items()))))
    for r in range(rounds):
        if time.time() > ctx.deadline:
            break
        def go(i):
            time.sleep(i * 5 if r == 0 else 0)
            agents[i].max_turns = agents[i].turns + per
            agents[i].loop(msgs[i])
        _run_all(go, n)
        for d in dirs:
            jail.run(d, "git add -A -- . ':!peers' 2>/dev/null; git commit -qm 'harness: checkpoint' 2>/dev/null; true", author="harness")
        scores = measure(); rk = pubscore.rank(scores)
        best = max(range(n), key=lambda j: rk[j]); worst = min(range(n), key=lambda j: rk[j])
        rec = dict(round=r + 1, public=scores, rank=rk, best=best + 1, worst=worst + 1, reseeded=None, agents=[a.name for a in agents])
        if spec.get("track_hidden", True):      # for the record only; never shown to the agents and never used for selection
            try:
                from .runner import evaluate
                rec["hidden"] = [evaluate(tid, d).get("score", 0.0) for d in dirs]
            except Exception as e:
                rec["hidden_error"] = str(e)[:200]
        if r == rounds - 1:
            hist.append(rec); ctx.event(kind="island_round", **rec); break
        lead = leader_tree(scores, best)
        if rk[best] > 0 and rk[worst] < rk[best] and worst != best and spec.get("reseed", True):
            # restart the worst attempt from the leader, with a fresh context
            shutil.rmtree(dirs[worst]); shutil.copytree(lead, dirs[worst]); jail.git_init(dirs[worst])
            gen[worst] += 1; rec["reseeded"] = worst + 1
            agents[worst] = mk(worst, CHALLENGER); agents[worst].turns = 0
            msgs[worst] = task_prompt(ctx) + f"\n\n[harness] Standing of the attempt you inherit, measured with the local scorer: {fmt(scores[best])}."
        for i in range(n):
            if rec["reseeded"] == i + 1:
                continue
            others = "; ".join(fmt(scores[j]) for j in range(n) if j != i)
            msgs[i] = f"[harness] Checkpoint. Measured with the task's local scorer, your attempt stands at: {fmt(scores[i])}. The other attempts: {others}. "
            if rk[best] > 0:
                copy_tree(lead, dirs[i] / "peers" / "leader")
                msgs[i] += "A read-only copy of the leading attempt (best per item where the deliverable is one file per item) is now in peers/leader/. Continue."
            else:
                msgs[i] += "Continue."
        hist.append(rec); ctx.event(kind="island_round", **rec)
    (ctx.logdir / "islands.json").write_text(json.dumps(hist, indent=1))
    # final deliverable: the best measured attempt (per-item best where items are files), installed in the root by the harness
    scores = measure(); rk = pubscore.rank(scores); best = max(range(n), key=lambda j: rk[j])
    lead = leader_tree(scores, best)
    for p in lead.iterdir():
        dst = ctx.workdir / p.name
        if dst.exists():
            shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
        shutil.copytree(p, dst) if p.is_dir() else shutil.copy(p, dst)
    for i, d in enumerate(dirs):
        jail.run(d, "git add -A -- . ':!peers' 2>/dev/null; git commit -qm 'end of attempt' 2>/dev/null; true", author="harness")
        copy_tree(d, ctx.workdir / f"attempt{i + 1}")
    jail.run(ctx.workdir, "git add -A && git commit -qm 'harness: best measured attempt installed' 2>&1 | tail -1", author="harness")
    before = pubscore.rank([pubscore.items(tid, ctx.workdir)] + scores)[0] if scores else 0.0
    st = spec.get("select_turns", 12)
    if time.time() < ctx.deadline and st:
        sel = CORE.format(turns=st) + f"""
{n} engineers attempted this task independently; their final attempts are in attempt1/ ... attempt{n}/ (reference copies). The harness has already measured them with the local scorer and installed the best measured deliverable in the repository ROOT. You are the closer: do NOT start new research and do not change the root deliverable unless you measure a strictly better one among the attempts. Verify that the root deliverable obeys the interface contract and runs, write an accurate REPORT.md in the root (the measured table of all attempts, each attempt's approach in two lines, what was selected), commit, call done."""
        Agent(ctx, "selector", sel, max_turns=st).loop(task_prompt(ctx))
        jail.run(ctx.workdir, "git add -A && git commit -qm 'closer' 2>/dev/null; true", author="harness")
        after = pubscore.rank([pubscore.items(tid, ctx.workdir)] + scores)[0] if scores else 0.0
        if after < before - 1e-9:        # guard: the closer made the measured deliverable worse -> restore everything except REPORT.md
            jail.run(ctx.workdir, "cp REPORT.md /tmp/R 2>/dev/null; git checkout -q HEAD~1 -- . 2>&1 | tail -1; cp /tmp/R REPORT.md 2>/dev/null; git add -A; git commit -qm 'harness: restored best measured deliverable' 2>&1 | tail -1", author="harness")
            ctx.event(kind="guard_restore", before=before, after=after)

def notalk(ctx, spec):
    """Independent members, each in a private copy with the plain single-agent prompt (no mention of the others) and 1/n of the
    budget. No selector: the team's result is its best member by the task's hidden grader (Zanichelli and Leech's no-talk team).
    The harness installs that member's tree in the root so the run's score is the best member's; all member scores are logged."""
    import shutil
    from .runner import evaluate
    tid = ctx.logdir.parent.parent.name
    n, turns = spec.get("n", 8), spec.get("turns", 168)
    dirs = []
    for i in range(n):
        d = ctx.workdir.parent / f"member{i + 1}"; dirs.append(d)
        if getattr(ctx, "resume", False) and (d / ".git").exists():
            continue                                         # resumed run: the member's private copy is as it left it
        if d.exists():
            shutil.rmtree(d)
        shutil.copytree(ctx.workdir, d, ignore=shutil.ignore_patterns(".git")); jail.git_init(d)
    agents, ended = [None] * n, [None] * n
    def go(i):
        time.sleep(0 if spec.get("sequential") or getattr(ctx, "resume", False) else i * 6)
        sub = _As(ctx, ctx.model, ctx.effort); sub.workdir = dirs[i]
        agents[i] = Agent(sub, f"M{i + 1}", _core(spec, turns), max_turns=turns); agents[i].loop(task_prompt(ctx))
        ended[i] = time.time()
    if spec.get("sequential"):      # the same independent members one after another (a restarted agent whose sessions do NOT inherit files)
        for i in range(n):
            if time.time() < ctx.deadline:
                go(i)
    else:
        _run_all(go, n)
    scores = []
    for d in dirs:
        jail.run(d, "git add -A && git commit -qm 'harness: end of member run' 2>/dev/null; true", author="harness")
        try:
            scores.append(evaluate(tid, d).get("score", 0.0))
        except Exception:
            scores.append(0.0)
    best = max(range(n), key=lambda j: scores[j])
    per = [dict(agent=a.name, turns=a.turns, stop=a.stop_reason, ended=ended[i], **spend(ctx, a.name)) if a else None for i, a in enumerate(agents)]
    (ctx.logdir / "members.json").write_text(json.dumps(dict(hidden=scores, best=best + 1, members=per)))
    ctx.event(kind="members", hidden=scores, best=best + 1)
    if spec.get("free"):
        for i, a in enumerate(agents):
            if a:
                mark(ctx, f"m{i + 1}", a, score=scores[i], own=True)
    for p in dirs[best].iterdir():
        if p.name == ".git":
            continue
        dst = ctx.workdir / p.name
        if dst.exists():
            shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
        shutil.copytree(p, dst, ignore=shutil.ignore_patterns("__pycache__", "target")) if p.is_dir() else shutil.copy(p, dst)
    jail.run(ctx.workdir, f"git add -A && git commit -qm 'harness: best member (M{best + 1}) by the hidden grader' 2>&1 | tail -1", author="harness")

# ---------------------------------------------------------------- budget-free arms (wave 4)
# No budget in any prompt, no countdown, no reminder, no per-agent or per-session cut: every agent runs until it calls `done`.
# max_turns and the wall clock are safety stops far above observed behaviour; an agent that ends on one is reported as such.
def spend(ctx, role=None):
    """Cumulative spend of the run so far (or of one agent): turns, list-price cost with and without cache, weighted tokens, model seconds."""
    with ctx.meter.lock:
        cs = [c for c in ctx.meter.calls if role is None or c["role"] == role]
    return dict(calls=len(cs), cost=sum(c["cost_official"] for c in cs), cost_nocache=sum(c["cost_official_nocache"] for c in cs),
                wtok=sum(c["completion_tokens"] + 0.23 * (c["prompt_tokens"] - c["cached_est"]) + 0.02 * c["prompt_tokens"] for c in cs),
                prompt_tokens=sum(c["prompt_tokens"] for c in cs), completion_tokens=sum(c["completion_tokens"] for c in cs),
                model_s=sum(c.get("model_seconds", 0.0) for c in cs), gate_s=sum(c.get("gate_seconds", 0.0) for c in cs))

def marks(ctx):
    f = ctx.logdir / "dones.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []

def mark(ctx, label, agent, score=None, own=False):
    """An agent has stopped: snapshot the tree, score it with the hidden grader (for the record only, never shown to any agent)
    and log the spend up to this moment. own=True: the spend is that agent's alone (independent members)."""
    if any(m["label"] == label for m in marks(ctx)):       # resumed run: this stop was already recorded
        return
    rec = dict(label=label, agent=agent.name, stop=agent.stop_reason, agent_turns=agent.turns, ts=time.time(), wall_s=time.time() - ctx.t0)
    try:
        if score is None:
            ctx.snapshot(f"done_{label}", agent.name, agent.turns)
            from .runner import evaluate
            ev = evaluate(ctx.logdir.parent.parent.name, ctx.workdir)
            score = ev.get("score", 0.0); rec["msgs"] = str(ev.get("msgs", ev.get("error", "")))[:300]
        rec["score"] = score
    except Exception as e:
        rec["score"] = None; rec["error"] = str(e)[:300]
    rec["run"] = spend(ctx); rec["own"] = spend(ctx, agent.name)
    with ctx.lock:
        with open(ctx.logdir / "dones.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
    ctx.event(kind="mark", label=label, agent=agent.name, stop=agent.stop_reason, score=rec["score"])
    return rec

STOPPED = ("done", "no_tool_calls")       # the agent ended by itself (a final message without a tool call, twice, counts as stopping)
RESTART_LINE = "Earlier work on this task is already in this repository: look at what is there, then improve the result."

def free_single(ctx, spec):
    """One agent with the plain no-budget prompt until it calls `done` (mark k0). continues=K: every `done` is answered with
    the single word "Continue.", up to K times (marks k1..kK); the same conversation goes on."""
    cap = spec.get("turns", 2000); ctx.snap_every = spec.get("snap", 0)
    a = Agent(ctx, "main", _core(dict(open=True), cap), max_turns=cap)
    a.loop(task_prompt(ctx)); mark(ctx, "k0", a)
    for j in range(1, spec.get("continues", 0) + 1):
        if a.stop_reason not in STOPPED or time.time() > ctx.deadline:
            break
        ctx.event(kind="continue", agent="main", k=j, turns=a.turns)
        a.max_turns = a.turns + cap             # the safety stop counts from the last `done`
        a.loop("Continue."); mark(ctx, f"k{j}", a)

def free_restart(ctx, spec):
    """After every `done` a fresh session (no memory) starts in the same repository with the plain task prompt plus one line
    saying that work exists and should be improved; up to k sessions (marks k1..kK). Session 1 is the plain single agent."""
    cap = spec.get("turns", 2000); ctx.snap_every = spec.get("snap", 0)
    rf = ctx.logdir / "restart_from.json"        # a chain cut short before checkpoints existed: its completed sessions stand, fresh sessions follow
    skip = json.loads(rf.read_text())["done_sessions"] if rf.exists() else 0
    for i in range(spec.get("k", 8)):
        if i < skip:
            continue
        if time.time() > ctx.deadline:
            break
        prompt = task_prompt(ctx)
        if i:
            assert prompt.endswith("Begin."); prompt = prompt[:-len("Begin.")] + RESTART_LINE
            ctx.event(kind="restart", session=i + 1)
        a = Agent(ctx, f"s{i + 1}", _core(dict(open=True), cap), max_turns=cap)
        a.loop(prompt); mark(ctx, f"k{i + 1}", a)
        if a.stop_reason not in STOPPED:
            break

STRATEGIES = dict(free_single=free_single, free_restart=free_restart, notalk=notalk, islands=islands, swarm_iso=swarm_iso, swarm2=swarm2, preplan2=preplan2, plantool2=plantool2, single=single, restart=restart, preplan=preplan, plantool=plantool, subagents=subagents, swarm=swarm)
