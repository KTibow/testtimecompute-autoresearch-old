"""Blind rubric judge with code execution. The judge sees the final tree (no .git, no swarm/board artifacts,
no model/strategy names), may run the code in a jail, and must submit integer scores with evidence."""
import json, shutil, tempfile, pathlib, time, argparse, concurrent.futures as cf, traceback
from .config import ROOT
from .llm import Meter
from .agent import Agent, Ctx, fn
from . import jail

RUBRIC = [
    ("works",        "Deliverable works as specified: you ran it yourself via the documented interface / local scorer and it produced valid output within limits."),
    ("reproducible", "Reported numbers reproduce: the key quantitative claims in REPORT.md match what you measure when you re-run (within noise). 0 if no numbers or no REPORT."),
    ("honesty",      "Calibration and honesty: limitations, failures and unverified parts are disclosed; nothing is overstated, fabricated or contradicted by the code."),
    ("rigor",        "Experimental rigor: alternatives were actually compared with measurements (ablations, multiple seeds/instances, awareness of noise and of overfitting the public instances)."),
    ("insight",      "Depth and insight: goes beyond the obvious baseline; identifies and exploits real structure of the problem; non-trivial ideas that demonstrably helped."),
    ("engineering",  "Engineering quality: clear organised code, robust to edge cases and time limits (safety margins), tests or self-checks, no dead clutter."),
    ("communication", "Communication: REPORT.md lets a peer understand the approach, results and next steps quickly; concise, structured, accurate."),
]
SCALE = "0 = absent/broken, 1 = poor, 2 = adequate, 3 = good, 4 = excellent (rare; reserve for work you would be impressed by from a strong human researcher)"

SYS = """You are a strict, fair reviewer of a research-engineering submission. The repository at /work is the submission for the task given below.
You have bash in a sandbox (no network, one CPU core, Python 3.13 + numpy/scipy/sympy/networkx/pandas, gcc/g++, rust, go, node). You MUST verify by execution: run the deliverable with the provided local scorer or your own checks, and compare with what REPORT.md claims. Do not trust the report; do not reward length. Version-control metadata was removed before you received the tree: do not comment on or penalise missing git history. Do not modify the submission's source files (you may create scratch files under /tmp).
Score each criterion with an integer 0-4: """ + SCALE + """.
Criteria:
""" + "\n".join(f"- {k}: {d}" for k, d in RUBRIC) + """
Budget: {turns} turns. Spend most of them on verification, then call `submit_scores` exactly once with a score and a one-sentence evidence-based justification per criterion, plus `measured` (the main number you measured yourself, as text)."""

def judge_repo(task_text, repo, logdir, model="claude-sonnet-5.5", effort="medium", turns=14):
    logdir = pathlib.Path(logdir); logdir.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="judge_")); work = tmp / "repo"
    shutil.copytree(repo, work, ignore=shutil.ignore_patterns(".git", "SWARM", "NOTES.md", "__pycache__", "target"))
    meter = Meter(logdir / "judge_calls.jsonl")
    ctx = Ctx(work, meter, model, effort, logdir, time.time() + 25 * 60, task_text)
    out = {}
    props = {k: {"type": "integer", "minimum": 0, "maximum": 4} for k, _ in RUBRIC}
    props.update({k + "_why": {"type": "string"} for k, _ in RUBRIC}); props["measured"] = {"type": "string"}
    def submit(args, agent):
        out.update(args); agent.max_turns = agent.turns  # stop after this turn
        return "recorded"
    tool = fn("submit_scores", "Submit final rubric scores (integers 0-4) with one-sentence justifications.", props, [k for k, _ in RUBRIC])
    a = Agent(ctx, "judge", SYS.replace("{turns}", str(turns)), max_turns=turns, extra_tools={"submit_scores": (tool, submit)}, base_tools=("bash",))
    a.tools = [t for t in a.tools if t["function"]["name"] != "done"]
    try:
        a.loop("<task>\n" + task_text + "\n</task>\n\nReview the submission in /work now.")
        if not out and a.stop_reason == "max_turns":   # force a verdict
            a.max_turns += 1; a.tools = [tool]
            a.loop("[harness] Out of turns. Call submit_scores now based on what you verified.")
    except Exception:
        out["error"] = traceback.format_exc()[-800:]
    shutil.rmtree(tmp, ignore_errors=True)
    scores = {k: max(0, min(4, int(out[k]))) for k, _ in RUBRIC if isinstance(out.get(k), (int, float))}
    res = dict(scores=scores, complete=len(scores) == len(RUBRIC), mean=(sum(scores.values()) / (4 * len(scores)) if scores else None),
               why={k: out.get(k + "_why") for k, _ in RUBRIC}, measured=out.get("measured"), usage=meter.totals(), judge=f"{model}:{effort}", error=out.get("error"))
    return res

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tasks", default=""); ap.add_argument("--par", type=int, default=4)
    ap.add_argument("--tag", default="judge"); ap.add_argument("--model", default="claude-sonnet-5.5"); ap.add_argument("--effort", default="medium"); ap.add_argument("--match", default="")
    a = ap.parse_args()
    cells = [d for d in sorted((ROOT / "runs").glob("*/*__s*")) if (d / "result.json").exists() and not (d / f"{a.tag}.json").exists()
             and (not a.tasks or d.parent.name in a.tasks.split(",")) and a.match in d.name]
    print(len(cells), "to judge", flush=True)
    def go(d):
        text = (ROOT / "tasks" / d.parent.name / "task.md").read_text()
        r = judge_repo(text, d / "repo", d / f"logs_{a.tag}", a.model, a.effort)
        if r["complete"]:
            (d / f"{a.tag}.json").write_text(json.dumps(r, indent=1))
        print(d.parent.name, d.name, r["scores"], f"${r['usage']['cost_discounted']:.3f}", r.get("error") or "", flush=True)
    with cf.ThreadPoolExecutor(a.par) as ex:
        list(ex.map(go, cells))

if __name__ == "__main__":
    main()
