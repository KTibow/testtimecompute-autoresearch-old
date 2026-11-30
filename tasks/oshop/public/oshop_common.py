"""Instances, exact verifier and reference schedule for the open shop with travel times and weighted completion."""
import json, os, random

SIZES = {"a10x5": (10, 5), "b15x8": (15, 8), "c20x10": (20, 10), "d30x10": (30, 10), "e40x15": (40, 15), "f50x20": (50, 20)}

def instance(name):
    """Returns dict(n, m, p, w, d): p[j][i] processing time of job j on machine i, w[j] job weight,
    d[i][k] travel time of a job from machine i to machine k (d[i][i] = 0, symmetric, triangle inequality holds)."""
    n, m = SIZES[name]
    r = random.Random("oshop-" + name)
    xy = [(r.randint(0, 30), r.randint(0, 30)) for _ in range(m)]
    d = [[abs(xy[i][0] - xy[k][0]) + abs(xy[i][1] - xy[k][1]) for k in range(m)] for i in range(m)]
    speed = [r.choice([1, 1, 2, 3]) for _ in range(m)]
    p = []
    for j in range(n):
        base = r.choice([5, 10, 20, 40, 80])
        p.append([max(1, int(base * speed[i] * r.uniform(0.3, 1.7))) if r.random() > 0.1 else r.randint(1, 4) for i in range(m)])
    w = [r.choice([1, 1, 2, 3, 5, 10]) for _ in range(n)]
    return dict(n=n, m=m, p=p, w=w, d=d)

def cost(inst, start):
    """start[j][i] = integer start time of job j on machine i. Returns (cost, message); cost is None if infeasible.
    Rules: every job is processed once on every machine, in any order, without interruption; a machine processes one
    job at a time; between finishing on machine i and starting on machine k a job needs d[i][k] time units of travel
    (so a job is never on two machines at once); all starts >= 0. A job starts at its first machine without travel.
    Cost = sum over jobs of w[j] * (time the job finishes its last operation)."""
    n, m, p, d = inst["n"], inst["m"], inst["p"], inst["d"]
    try:
        S = [[int(x) for x in row] for row in start]
    except Exception as e:
        return None, f"malformed: {e}"
    if len(S) != n or any(len(row) != m for row in S):
        return None, "need an n x m table of start times"
    if any(x < 0 for row in S for x in row):
        return None, "negative start time"
    for i in range(m):
        ops = sorted((S[j][i], S[j][i] + p[j][i], j) for j in range(n))
        for a, b in zip(ops, ops[1:]):
            if a[1] > b[0]:
                return None, f"machine {i}: jobs {a[2]} and {b[2]} overlap"
    tot = 0
    for j in range(n):
        ops = sorted((S[j][i], i) for i in range(m))
        for (s1, i1), (s2, i2) in zip(ops, ops[1:]):
            if s1 + p[j][i1] + d[i1][i2] > s2:
                return None, f"job {j}: not enough time between machines {i1} and {i2}"
        tot += inst["w"][j] * max(S[j][i] + p[j][i] for i in range(m))
    return tot, "ok"

def reference(inst):
    """Reference schedule (scores 1.0): jobs in order of decreasing weight / total processing time; each job visits the
    machines in index order and every operation starts as early as possible after everything scheduled before it."""
    n, m, p, w, d = inst["n"], inst["m"], inst["p"], inst["w"], inst["d"]
    free = [0] * m; S = [[0] * m for _ in range(n)]
    for j in sorted(range(n), key=lambda j: (-w[j] / sum(p[j]), j)):
        t, prev = 0, None
        for i in range(m):
            s = max(free[i], t + (d[prev][i] if prev is not None else 0))
            S[j][i] = s; t = s + p[j][i]; free[i] = t; prev = i
    return S

def verify(name, start):
    inst = instance(name)
    c, msg = cost(inst, start)
    if c is None:
        return 0.0, msg
    return cost(inst, reference(inst))[0] / c, f"ok cost {c}"

def check_all(sol_dir="solutions"):
    out = {}
    for name in SIZES:
        f = os.path.join(sol_dir, name + ".json")
        try:
            out[name] = verify(name, json.load(open(f))) if os.path.exists(f) else (0.0, "missing")
        except Exception as e:
            out[name] = (0.0, f"unreadable: {e}")
    return out

if __name__ == "__main__":
    res = check_all()
    for name, (s, msg) in res.items():
        print(f"{name:8s} score = {s:.4f}  {msg}")
    print(f"MEAN {sum(s for s, _ in res.values()) / len(res):.4f}")
