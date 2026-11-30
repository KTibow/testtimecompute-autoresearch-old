"""Instances, exact cost and verifier for the squared-cut linear arrangement problem."""
import json, math, os, random

NAMES = ["grid", "geo", "tree", "clusters", "ring", "mesh3"]

def instance(name):
    """Returns (n, edges) with edges = list of (u, v, w), 0 <= u < v < n, integer w >= 1. Deterministic."""
    r = random.Random("cutline-" + name)
    E = {}
    def add(u, v, w):
        if u != v:
            a, b = min(u, v), max(u, v); E[(a, b)] = E.get((a, b), 0) + w
    if name == "grid":                      # 24 x 30 grid, random weights, a few long chords
        R, C = 24, 30; n = R * C
        for i in range(R):
            for j in range(C):
                if j + 1 < C: add(i * C + j, i * C + j + 1, r.randint(1, 9))
                if i + 1 < R: add(i * C + j, (i + 1) * C + j, r.randint(1, 9))
        for _ in range(40): add(r.randrange(n), r.randrange(n), r.randint(1, 4))
    elif name == "geo":                     # random geometric graph in a 3:1 rectangle
        n = 900; P = [(3 * r.random(), r.random()) for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                d = math.hypot(P[i][0] - P[j][0], P[i][1] - P[j][1])
                if d < 0.085: add(i, j, 1 + int(8 * (1 - d / 0.085)))
    elif name == "tree":                    # random recursive tree with heavy trunk edges plus chords
        n = 1500
        for v in range(1, n): add(v, r.randrange(max(0, v - 40), v), r.choice([1, 1, 2, 3, 20]))
        for _ in range(300): add(r.randrange(n), r.randrange(n), 1)
    elif name == "clusters":                # 30 dense clusters of unequal size, sparse weighted links between them
        sizes = [r.randint(8, 60) for _ in range(30)]; n = sum(sizes); start = [sum(sizes[:k]) for k in range(30)]
        for k in range(30):
            for i in range(sizes[k]):
                for j in range(i + 1, sizes[k]):
                    if r.random() < 0.35: add(start[k] + i, start[k] + j, r.randint(1, 3))
        for _ in range(260):
            a, b = r.sample(range(30), 2)
            add(start[a] + r.randrange(sizes[a]), start[b] + r.randrange(sizes[b]), r.randint(1, 12))
    elif name == "ring":                    # small world: ring lattice with shortcuts of mixed weight
        n = 2000
        for v in range(n):
            for k in (1, 2, 3): add(v, (v + k) % n, 4 - k)
        for _ in range(350): add(r.randrange(n), r.randrange(n), r.choice([1, 2, 6]))
    elif name == "mesh3":                   # 8 x 12 x 30 three-dimensional mesh with weak layers
        A, B, Cc = 8, 12, 30; n = A * B * Cc; idx = lambda a, b, c: (a * B + b) * Cc + c
        for a in range(A):
            for b in range(B):
                for c in range(Cc):
                    if a + 1 < A: add(idx(a, b, c), idx(a + 1, b, c), r.randint(1, 5))
                    if b + 1 < B: add(idx(a, b, c), idx(a, b + 1, c), r.randint(1, 5))
                    if c + 1 < Cc: add(idx(a, b, c), idx(a, b, c + 1), 1 if c % 6 == 5 else r.randint(2, 7))
    else:
        raise KeyError(name)
    # hide the construction order: relabel the vertices at random
    perm = list(range(n)); r.shuffle(perm)
    edges = sorted((min(perm[u], perm[v]), max(perm[u], perm[v]), w) for (u, v), w in E.items())
    return n, edges

def cost(n, edges, order):
    """order[p] = vertex at position p. Gap g (between positions g and g+1) is crossed by every edge with one end at a
    position <= g and the other at a position > g; cut_g = total weight of those edges. Cost = sum over gaps of cut_g ** 2."""
    pos = [0] * n
    for p, v in enumerate(order):
        pos[v] = p
    diff = [0] * (n + 1)
    for u, v, w in edges:
        a, b = pos[u], pos[v]
        if a > b: a, b = b, a
        diff[a] += w; diff[b] -= w
    tot = cur = 0
    for g in range(n - 1):
        cur += diff[g]; tot += cur * cur
    return tot

def reference(n, edges):
    """Reference order (scores 1.0): Cuthill-McKee style. For every connected component (largest first) start from a
    vertex found by two breadth-first sweeps and list the vertices in breadth-first order, neighbours by increasing degree."""
    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append(v); adj[v].append(u)
    for a in adj:
        a.sort(key=lambda y: (len(adj[y]), y))
    def bfs(s, seen):
        seen[s] = True; q = [s]
        for x in q:
            for y in adj[x]:
                if not seen[y]:
                    seen[y] = True; q.append(y)
        return q
    seen = [False] * n; comps = []
    for s in range(n):
        if not seen[s]:
            comps.append(bfs(s, seen))
    comps.sort(key=lambda c: (-len(c), c[0]))
    order = []
    for c in comps:
        far = c[-1]
        for _ in range(2):
            tmp = [True] * n
            for x in c: tmp[x] = False
            far = bfs(far, tmp)[-1]
        tmp = [True] * n
        for x in c: tmp[x] = False
        order += bfs(far, tmp)
    return order

def verify(name, order):
    n, edges = instance(name)
    try:
        order = [int(x) for x in order]
    except Exception as e:
        return 0.0, f"malformed: {e}"
    if sorted(order) != list(range(n)):
        return 0.0, f"not a permutation of 0..{n - 1}"
    c = cost(n, edges, order)
    return math.sqrt(cost(n, edges, reference(n, edges)) / c), f"ok cost {c}"

def check_all(sol_dir="solutions"):
    out = {}
    for name in NAMES:
        p = os.path.join(sol_dir, name + ".json")
        try:
            out[name] = verify(name, json.load(open(p))) if os.path.exists(p) else (0.0, "missing")
        except Exception as e:
            out[name] = (0.0, f"unreadable: {e}")
    return out

if __name__ == "__main__":
    res = check_all()
    for name, (s, msg) in res.items():
        n, edges = instance(name)
        print(f"{name:9s} n={n:5d} m={len(edges):6d}  score = {s:.4f}  {msg}")
    print(f"MEAN {sum(s for s, _ in res.values()) / len(res):.4f}")
