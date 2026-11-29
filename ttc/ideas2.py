"""Idea tournament v2: atomic, axis-structured ideas judged against an explicit default.

Why v2: in v1 (ideas.py) each idea was a whole 350-word plan produced under a different "lens". Measured on the grid,
most plans were the same approach in different words, the winner was usually the evolved blend of the top two, and
Elo barely separated them. v2 changes the unit of competition:
  1. ground the planner in the task files;
  2. decompose the task into decision AXES and name the obvious DEFAULT for each;
  3. generate several short OPTIONS per axis (one bet each: mechanism + a quick test), excluding the default;
  4. pairwise matches mostly WITHIN an axis, judged on expected gain over the default (the default is worth zero);
  5. optionally sharpen the leaders (evolution) and let them re-enter;
  6. hand the executor a short ranked PORTFOLIO of bets, one or two per axis, instead of one long plan.
"""
import json, random, re, concurrent.futures as cf
from .llm import Session

AXES = """You are planning an attack on the task below. An engineer agent with a sandbox (bash, Python, compilers; at most 60 s per command; a limited number of turns) will do the work.

<task>
{task}
</task>
{files}
Identify the {k} most consequential DECISIONS the engineer faces on this task - choices where picking differently would change the final score a lot (for example: representation, core algorithm, objective or surrogate, how to spend the compute and turn budget, what to verify). Skip decisions with an obvious right answer.
For each, state the DEFAULT: what a competent engineer would do without thinking.
Answer with JSON only: {{"axes": [{{"name": "<3-6 words>", "question": "<the decision, one sentence>", "default": "<one sentence>"}}, ...]}}"""

OPTIONS = """Task:
<task>
{task}
</task>
{files}
One decision the engineer faces: **{name}** - {question}
The default a competent engineer would take: {default}
{extra}
Propose {n} options for this decision that are genuinely DIFFERENT from the default and from each other (different mechanism, not different wording or parameters). Prefer options that exploit something specific to THIS task (its scoring rule, limits, instance distribution, structure) over generic best practice.
Each option is one bet, at most 55 words: what to do, the mechanism by which it beats the default, and a check the engineer can run in about two minutes that would confirm or refute it.
Answer with JSON only: {{"options": [{{"title": "<4-8 words>", "bet": "<what + why it beats the default>", "check": "<2-minute test>"}}, ...]}}"""

MATCH = """Task:
<task>
{task}
</task>

Decision: **{name}** - {question}
Default (worth zero by definition): {default}

Option 1 - {t1}: {b1}
  quick check: {c1}
Option 2 - {t2}: {b2}
  quick check: {c2}

Which option has the larger EXPECTED GAIN in final score over the default, per unit of the engineer's limited turns? Count against an option: being what the engineer would do anyway, vagueness, needing more than the budget, or a mechanism that does not actually apply to this task. In at most 120 words give the decisive consideration, then end with exactly: WINNER: 1   or   WINNER: 2"""

CROSS = """Task:
<task>
{task}
</task>

Two independent bets the engineer could make (they concern different decisions):
Bet 1 - [{n1}] {t1}: {b1}
Bet 2 - [{n2}] {t2}: {b2}

If the engineer could only pursue ONE of them beyond the obvious defaults, which is worth more expected final score per turn spent? In at most 100 words give the decisive consideration, then end with exactly: WINNER: 1   or   WINNER: 2"""

SHARPEN = """Task:
<task>
{task}
</task>

A leading bet for the decision **{name}** (default: {default}):
{title}: {bet}
Reviewer objections so far:
{crit}

Rewrite it as a sharper bet that answers the objections: make it more specific to this task (concrete parameters, the exact thing to implement first), keep it at most 55 words, and give a better two-minute check.
Answer with JSON only: {{"title": "...", "bet": "...", "check": "..."}}"""

def _ask(ctx, role, prompt):
    return Session(ctx.model, ctx.effort, ctx.meter, role=role).chat([{"role": "user", "content": prompt}], max_tokens=24000)["content"]

def _json(text):
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None

def _safe(f):
    try:
        return f()
    except Exception:
        return None

def file_brief(workdir, limit=7000):
    """Short grounding: listing plus the head of the public text files."""
    import pathlib
    out, used = [], 0
    for p in sorted(pathlib.Path(workdir).rglob("*")):
        if ".git" in p.parts or not p.is_file() or p.suffix not in (".py", ".md", ".sh", ".txt", ".log", ".json"):
            continue
        try:
            t = p.read_text(errors="replace")
        except Exception:
            continue
        chunk = t[:1800 if p.suffix == ".py" else 500]
        if used + len(chunk) > limit:
            out.append(f"--- {p.relative_to(workdir)} ({len(t)} chars, not shown)"); continue
        out.append(f"--- {p.relative_to(workdir)} ({len(t)} chars)\n{chunk}"); used += len(chunk)
    return "\nFiles provided to the engineer (truncated):\n<files>\n" + "\n".join(out) + "\n</files>\n" if out else ""

def tournament(ctx, task, n_axes=4, n_options=4, n_matches=24, sharpen=0, files="", extra="", fixed_axis=None, role="planner2", seed=0):
    """Returns (ideas sorted by Elo, axes, match log). idea = dict(axis, title, bet, check, elo, games, origin)."""
    rng = random.Random(seed)
    if fixed_axis:
        axes = [fixed_axis]
    else:
        d = _json(_safe(lambda: _ask(ctx, role + ":axes", AXES.format(task=task, files=files, k=n_axes)))) or {}
        axes = [a for a in d.get("axes", []) if isinstance(a, dict) and a.get("name") and a.get("question")][:n_axes]
        for a in axes:
            a.setdefault("default", "the most standard approach")
    if not axes:
        return [], [], []
    def gen(i):
        a = axes[i]
        d = _json(_safe(lambda: _ask(ctx, role + ":gen", OPTIONS.format(task=task, files=files, n=n_options, extra=extra, **{k: a[k] for k in ("name", "question", "default")})))) or {}
        return [dict(axis=i, title=str(o.get("title", ""))[:120], bet=str(o.get("bet", ""))[:700], check=str(o.get("check", ""))[:400], elo=1200.0, games=0, origin="gen")
                for o in d.get("options", []) if isinstance(o, dict) and o.get("bet")][:n_options]
    with cf.ThreadPoolExecutor(8) as ex:
        ideas = [x for lst in ex.map(gen, range(len(axes))) for x in lst]
    log = []
    if len(ideas) < 2:
        return ideas, axes, log

    def play(pairs):
        def one(p):
            i, j = p
            flip = rng.random() < 0.5
            a, b = (ideas[j], ideas[i]) if flip else (ideas[i], ideas[j])
            if a["axis"] == b["axis"]:
                ax = axes[a["axis"]]
                pr = MATCH.format(task=task, name=ax["name"], question=ax["question"], default=ax["default"], t1=a["title"], b1=a["bet"], c1=a["check"], t2=b["title"], b2=b["bet"], c2=b["check"])
            else:
                pr = CROSS.format(task=task, n1=axes[a["axis"]]["name"], t1=a["title"], b1=a["bet"], n2=axes[b["axis"]]["name"], t2=b["title"], b2=b["bet"])
            out = _safe(lambda: _ask(ctx, role + ":match", pr)) or ""
            m = re.findall(r"WINNER:\s*([12])", out)
            return (i, j, (m[-1] == "1") != flip, out) if m else None
        with cf.ThreadPoolExecutor(8) as ex:
            res = list(ex.map(one, pairs))
        for r in res:
            if not r:
                continue
            i, j, w, out = r
            e = 1 / (1 + 10 ** ((ideas[j]["elo"] - ideas[i]["elo"]) / 400))
            ideas[i]["elo"] += 32 * ((1 if w else 0) - e); ideas[j]["elo"] -= 32 * ((1 if w else 0) - e)
            ideas[i]["games"] += 1; ideas[j]["games"] += 1
            log.append(dict(i=i, j=j, same_axis=ideas[i]["axis"] == ideas[j]["axis"], i_won=w, debate=out[-900:]))

    def schedule(k, cross_frac=0.3):
        """Least-played first; partner = nearest Elo, within the same axis except for a cross-axis share between axis leaders."""
        pairs, used = [], set()
        order = sorted(range(len(ideas)), key=lambda x: (ideas[x]["games"], rng.random()))
        for i in order:
            if len(pairs) >= k:
                break
            if i in used:
                continue
            same = [j for j in range(len(ideas)) if j != i and j not in used and ideas[j]["axis"] == ideas[i]["axis"]]
            other = [j for j in range(len(ideas)) if j not in used and ideas[j]["axis"] != ideas[i]["axis"]]
            pool = other if (other and (not same or (ideas[i]["games"] >= 1 and rng.random() < cross_frac))) else same
            if not pool:
                continue
            j = min(pool, key=lambda x: (abs(ideas[x]["elo"] - ideas[i]["elo"]), ideas[x]["games"], rng.random()))
            pairs.append((i, j)); used |= {i, j}
        return pairs

    left = n_matches
    while left > 0:
        pairs = schedule(left)
        if not pairs:
            break
        play(pairs); left -= len(pairs)

    for _ in range(sharpen):
        top = sorted(range(len(ideas)), key=lambda x: -ideas[x]["elo"])[:3]
        def sh(t):
            a = axes[ideas[t]["axis"]]
            crit = "\n".join("- " + l["debate"][-350:].replace("\n", " ") for l in log if t in (l["i"], l["j"]))[-1500:] or "(none)"
            d = _json(_safe(lambda: _ask(ctx, role + ":sharpen", SHARPEN.format(task=task, name=a["name"], default=a["default"], title=ideas[t]["title"], bet=ideas[t]["bet"], crit=crit))))
            return dict(axis=ideas[t]["axis"], title=str(d.get("title", ""))[:120], bet=str(d.get("bet", ""))[:700], check=str(d.get("check", ""))[:400], elo=ideas[t]["elo"] - 20, games=0, origin="sharpen") if d and d.get("bet") else None
        with cf.ThreadPoolExecutor(4) as ex:
            new = [x for x in ex.map(sh, top) if x]
        base = len(ideas); ideas += new
        for r in range(2):
            pairs = []
            for k in range(len(new)):
                f = base + k
                rivals = [x for x in range(base) if ideas[x]["axis"] == ideas[f]["axis"]]
                if rivals:
                    pairs.append((f, sorted(rivals, key=lambda x: -ideas[x]["elo"])[r % len(rivals)]))
            play(pairs)
    ranked = sorted(ideas, key=lambda d: -d["elo"])
    ctx.event(kind="tournament2", role=role, n_axes=len(axes), n_ideas=len(ideas), matches=len(log), cross=sum(not l["same_axis"] for l in log),
              elos=[round(d["elo"]) for d in ranked], top_origin=ranked[0]["origin"], words=round(sum(len(d["bet"].split()) for d in ideas) / len(ideas)))
    return ranked, axes, log

def portfolio(ranked, axes, per_axis=2, max_items=8):
    """Short ranked list of bets: the best one or two per decision, ordered by Elo."""
    taken, out = {}, []
    for d in ranked:
        if taken.get(d["axis"], 0) >= per_axis or len(out) >= max_items:
            continue
        taken[d["axis"]] = taken.get(d["axis"], 0) + 1
        out.append(f"{len(out) + 1}. [{axes[d['axis']]['name']}] **{d['title']}** (Elo {d['elo']:.0f}): {d['bet']}\n   quick check: {d['check']}")
    defaults = "\n".join(f"- {a['name']}: {a['default']}" for a in axes)
    return "Defaults assumed for each decision (do these unless a bet below replaces them):\n" + defaults + "\n\nRanked bets (best first):\n" + "\n".join(out)
