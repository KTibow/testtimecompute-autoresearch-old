"""Public scores: what an agent could measure itself with the task's provided local tool. Used by harness-side
measured selection (islands), never the hidden evaluator. items(tid, repo) -> {item: value}, higher is better."""
import re
from . import jail

# task id -> (command run in the repository root, regex with groups (item, value), per-item file pattern or None)
REG = {
    "logpress":  ("python3 check_local.py 2>&1 | tail -20", r"(samples/\S+?): .*?roundtrip \w+\s+ratio ([\d.]+)", None),
    "qsched":    ("python3 check_local.py 2>&1 | tail -20", r"(samples/\S+?): packets \d+\s+exact ([\d.]+)", None),
    "cutline":   ("python3 cut_common.py 2>&1 | tail -20", r"(\w+)\s+n=\s*\d+ m=\s*\d+\s+score = ([\d.]+)\s+ok", "solutions/{item}.json"),
    "oshop":     ("python3 oshop_common.py 2>&1 | tail -20", r"(\w+)\s+score = ([\d.]+)\s+ok", "solutions/{item}.json"),
    "framefmt":  ("python3 check_local.py 2>&1 | tail -20", r"(samples/\S+?): frames \d+ .*?score ([\d.]+)", None),
    "evchain":   ("python3 check_local.py 2>&1 | tail -20", r"(samples/\S+?): tasks \d+\s+exact ([\d.]+)", None),
    "heilbronn": ("python3 heil_common.py 2>&1 | tail -20", r"n=\s*(\d+)\s+min triangle area = ([\d.eE+-]+)\s+ok", "solutions/n{item}.json"),
}

def items(tid, repo):
    if tid not in REG:
        raise KeyError(f"no public scorer registered for {tid}")
    cmd, rx, _ = REG[tid]
    out = jail.run(repo, cmd, timeout=170, cap=170, max_out=20000)
    res = {}
    for m in re.finditer(rx, out):
        try:
            res[m.group(1)] = float(m.group(2))
        except ValueError:
            pass
    return res

def rank(scores):
    """scores: list of {item: value}. Returns one scalar per candidate: mean over items of value / best value for that item."""
    keys = sorted(set().union(*[set(s) for s in scores])) if scores else []
    out = []
    for s in scores:
        v = [(s.get(k, 0.0) / max(x.get(k, 0.0) for x in scores)) if max(x.get(k, 0.0) for x in scores) > 0 else 0.0 for k in keys]
        out.append(sum(v) / len(v) if v else 0.0)
    return out

def item_file(tid):
    return REG[tid][2]
