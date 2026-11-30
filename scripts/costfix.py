"""Correct the ideal-cache cost of calls made after the harness compacted a long transcript.

Runs recorded before the fix in ttc/agent.py billed the whole prompt as uncached on every turn once a session passed
110k prompt tokens. That is right for the first compaction (every old tool output is rewritten) but wrong afterwards:
each later turn only rewrites the one message that has just left the 14-message tail, so a prefix cache survives up to
that message. Here the cached prefix of such a call is estimated as its prompt minus eight turns of typical growth
(the tail plus the new turn), where typical growth is the median per-turn prompt growth of that session before compaction."""
import sys, json, pathlib, tarfile, statistics as st
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ttc.config import MODELS, CACHE_READ_RATIO

def fix(calls):
    """Returns the calls (same order) with cost_official / cached_est corrected in place; adds c['refixed']=True where changed."""
    by = {}
    for c in sorted(calls, key=lambda c: c["ts"]):
        by.setdefault(c["role"], []).append(c)
    for role, cs in by.items():
        grow = [b["prompt_tokens"] - a["prompt_tokens"] for a, b in zip(cs, cs[1:]) if b["cached_est"] > 0 and b["prompt_tokens"] > a["prompt_tokens"]]
        g = st.median(grow) if grow else 3000
        streak = False
        for i, c in enumerate(cs):
            hit = i > 0 and c["cached_est"] == 0 and c["prompt_tokens"] >= 100_000 and not c.get("refixed")
            if hit and streak:
                pin, pout = MODELS[c["model"]]["official"]
                ce = max(0, int(c["prompt_tokens"] - 8 * g))
                c["cached_est"] = ce; c["refixed"] = True
                c["cost_official"] = ((c["prompt_tokens"] - ce) * pin + ce * pin * CACHE_READ_RATIO + c["completion_tokens"] * pout) / 1e6
            streak = hit or (streak and c.get("refixed", False))
    return calls

def load_calls(cell_dir):
    tp = pathlib.Path(cell_dir) / "logs.tar.gz"
    if not tp.exists():
        return None
    with tarfile.open(tp) as tf:
        for m in tf.getmembers():
            if m.name.endswith("llm_calls.jsonl"):
                return [json.loads(l) for l in tf.extractfile(m).read().decode().splitlines() if l.strip()]
    return None

if __name__ == "__main__":
    out = {}
    for d in sorted((ROOT / "results" / "raw").glob("*/*")):
        calls = load_calls(d)
        if not calls:
            continue
        before = sum(c["cost_official"] for c in calls); fix(calls); after = sum(c["cost_official"] for c in calls)
        n = sum(1 for c in calls if c.get("refixed"))
        if n:
            out[f"{d.parent.name}/{d.name}"] = dict(cost=after, before=before, calls_fixed=n,
                                                    wtok=sum(c["completion_tokens"] + 0.23 * (c["prompt_tokens"] - c["cached_est"]) + 0.02 * c["prompt_tokens"] for c in calls))
    (ROOT / "results" / "recost.json").write_text(json.dumps(out, indent=1))
    print(len(out), "cells corrected;", "total before", round(sum(v["before"] for v in out.values()), 2), "after", round(sum(v["cost"] for v in out.values()), 2))
    for k, v in sorted(out.items(), key=lambda kv: kv[1]["cost"] - kv[1]["before"])[:8]:
        print(f"  {k:60s} {v['before']:.3f} -> {v['cost']:.3f} ({v['calls_fixed']} calls)")
