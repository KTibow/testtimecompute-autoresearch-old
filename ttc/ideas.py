"""Elo idea tournament (after Google's AI co-scientist): generate -> pairwise debate matches -> evolve -> rank."""
import random, re, concurrent.futures as cf
from .llm import Session

LENSES = [
    "the most reliable route: a simple correct baseline first, then the highest-leverage improvements",
    "the strongest known algorithmic technique for this problem family, adapted to this variant",
    "an unconventional or contrarian angle that most people would overlook",
    "exploiting the exact scoring rule and constraints (time limits, instance distribution) as hard as possible",
    "search / metaheuristics that convert compute into score, with a fast inner loop",
    "mathematical or structural insight first: what does theory say the optimum looks like?",
    "a portfolio: several cheap methods, measured against each other, keep the best per instance",
    "risk control: what usually goes wrong on tasks like this, and a plan organised around avoiding it",
]

GEN = """You are proposing an approach for the task below. You cannot run code now; an engineer agent with a sandbox (bash, Python, compilers, limited turns) will execute the chosen plan.

<task>
{task}
</task>
{extra}
Propose ONE concrete approach, taking this angle: {lens}.
Write at most 350 words: (1) core idea, (2) key implementation steps in order, (3) how to verify and measure progress locally, (4) main risk and fallback. Be specific (algorithms, data structures, parameters), not generic."""

MATCH = """Two candidate plans for the task below. An engineer agent with limited turns and a sandbox will execute exactly one.

<task>
{task}
</task>

<plan_1>
{a}
</plan_1>

<plan_2>
{b}
</plan_2>

Debate briefly: the strongest case for each, the most likely failure of each, and which would yield the better FINAL result within the constraints (expected score, not elegance). Then end with a line of the exact form:
WINNER: 1   or   WINNER: 2"""

EVOLVE = """Task:
<task>
{task}
</task>

The two top-ranked plans so far, with reviewer critiques:

<plan_A>
{a}
</plan_A>
<plan_B>
{b}
</plan_B>
<critiques>
{crit}
</critiques>

{mode} Write the resulting single plan in at most 350 words, same structure (core idea, ordered steps, local verification, risk and fallback)."""

def _ask(ctx, role, prompt, max_tokens=6000):
    return Session(ctx.model, ctx.effort, ctx.meter, role=role).chat([{"role": "user", "content": prompt}], max_tokens=max_tokens)["content"]

def tournament(ctx, task, n_ideas=4, n_matches=6, evolve=0, extra="", role="planner", seed=0):
    """Returns ideas sorted by Elo: [{'text','elo','games','origin'}], plus a match log."""
    rng = random.Random(seed)
    lenses = [LENSES[i % len(LENSES)] for i in range(n_ideas)]
    with cf.ThreadPoolExecutor(8) as ex:
        texts = list(ex.map(lambda l: _safe(lambda: _ask(ctx, role + ":gen", GEN.format(task=task, extra=extra, lens=l))), lenses))
    ideas = [dict(text=t, elo=1200.0, games=0, origin=f"gen:{i}") for i, t in enumerate(texts) if t]
    log = []
    if len(ideas) <= 1:
        return ideas, log

    def play(pairs):
        def one(p):
            i, j = p
            flip = rng.random() < 0.5
            a, b = (ideas[j], ideas[i]) if flip else (ideas[i], ideas[j])
            out = _safe(lambda: _ask(ctx, role + ":match", MATCH.format(task=task, a=a["text"], b=b["text"]), 4000)) or ""
            m = re.findall(r"WINNER:\s*([12])", out)
            if not m:
                return None
            w = (m[-1] == "1") != flip  # True if i won
            return i, j, w, out
        with cf.ThreadPoolExecutor(8) as ex:
            res = list(ex.map(one, pairs))
        for r in res:   # Elo updates applied in order (K=32)
            if not r:
                continue
            i, j, w, out = r
            ei = 1 / (1 + 10 ** ((ideas[j]["elo"] - ideas[i]["elo"]) / 400))
            ideas[i]["elo"] += 32 * ((1 if w else 0) - ei); ideas[j]["elo"] -= 32 * ((1 if w else 0) - ei)
            ideas[i]["games"] += 1; ideas[j]["games"] += 1
            log.append(dict(i=i, j=j, i_won=w, debate=out[-1500:]))

    def schedule(k, focus=None):
        """Round 1 style: everyone plays; later: pair nearest-Elo, least-played first (proximity + novelty priority)."""
        pairs, used = [], set()
        order = sorted(range(len(ideas)), key=lambda x: (ideas[x]["games"], rng.random()))
        if focus:
            order = focus + [x for x in order if x not in focus]
        for i in order:
            if len(pairs) >= k:
                break
            if i in used:
                continue
            cands = [j for j in range(len(ideas)) if j != i and j not in used]
            if not cands:
                break
            j = min(cands, key=lambda x: (abs(ideas[x]["elo"] - ideas[i]["elo"]), ideas[x]["games"], rng.random()))
            pairs.append((i, j)); used |= {i, j}
        return pairs

    left = n_matches
    while left > 0:
        pairs = schedule(left)
        if not pairs:
            break
        play(pairs); left -= len(pairs)

    for _ in range(evolve):
        top = sorted(range(len(ideas)), key=lambda x: -ideas[x]["elo"])[:2]
        crit = "\n---\n".join(l["debate"][-700:] for l in log if l["i"] in top or l["j"] in top)[-3500:]
        modes = ["Combine the strengths of both into one coherent plan and remove the weaknesses the critiques identify.",
                 "Improve plan A: keep its core, fix every weakness the critiques identify, and simplify anything not pulling its weight."]
        with cf.ThreadPoolExecutor(4) as ex:
            new = list(ex.map(lambda m: _safe(lambda: _ask(ctx, role + ":evolve", EVOLVE.format(task=task, a=ideas[top[0]]["text"], b=ideas[top[1]]["text"], crit=crit, mode=m))), modes))
        fresh = []
        for k, t in enumerate(new):
            if t:
                ideas.append(dict(text=t, elo=1200.0, games=0, origin=f"evolve:{k}")); fresh.append(len(ideas) - 1)
        for _r in range(3):  # each new idea plays 3 matches against the current leaders
            leaders = [x for x in sorted(range(len(ideas)), key=lambda x: -ideas[x]["elo"]) if x not in fresh][: len(fresh)]
            play([(f, leaders[(k + _r) % len(leaders)]) for k, f in enumerate(fresh)])
    ranked = sorted(ideas, key=lambda d: -d["elo"])
    ctx.event(kind="tournament", role=role, n_ideas=len(ideas), matches=len(log), elos=[round(d["elo"]) for d in ranked], origins=[d["origin"] for d in ranked])
    return ranked, log

def _safe(f):
    try:
        return f()
    except Exception:
        return None

def render(ranked, top=2):
    out = []
    for k, d in enumerate(ranked[:top]):
        out.append(f"### Rank {k + 1} (Elo {d['elo']:.0f}, {d['games']} matches)\n{d['text']}")
    return "\n\n".join(out)
