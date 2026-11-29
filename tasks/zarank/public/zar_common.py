"""Weighted Zarankiewicz problem: instances and exact verifier."""
import json, os, random

SIZES = {"Z12": (12, 12, 1), "Z16": (16, 16, 2), "Z20": (20, 20, 3), "Z25": (25, 25, 4), "Z24x36": (24, 36, 5), "Z40": (40, 40, 6)}

def weights(name):
    """Deterministic integer weights 1..9 for the m x n grid of instance `name`."""
    m, n, seed = SIZES[name]
    r = random.Random(1000 + seed)
    return [[r.choice([1, 1, 1, 2, 2, 3, 4, 5, 7, 9]) for _ in range(n)] for _ in range(m)]

def verify(name, cells):
    """cells: list of [row, col] that are set to 1. Valid iff no four selected cells form a rectangle
    (no rows r1 != r2 and columns c1 != c2 with all four of (r1,c1),(r1,c2),(r2,c1),(r2,c2) selected).
    Returns (total weight, 'ok') or (0, reason)."""
    m, n, _ = SIZES[name]; W = weights(name)
    try:
        S = set()
        for c in cells:
            r, k = int(c[0]), int(c[1])
            if not (0 <= r < m and 0 <= k < n):
                return 0, f"cell {c} out of range"
            if (r, k) in S:
                return 0, f"duplicate cell {c}"
            S.add((r, k))
    except Exception as e:
        return 0, f"malformed: {e}"
    rows = [sorted(k for (r, k) in S if r == i) for i in range(m)]
    seen = {}
    for i, cols in enumerate(rows):
        for a in range(len(cols)):
            for b in range(a + 1, len(cols)):
                key = (cols[a], cols[b])
                if key in seen:
                    return 0, f"rectangle: rows {seen[key]} and {i}, columns {key}"
                seen[key] = i
    return sum(W[r][k] for r, k in S), "ok"

def check_all(sol_dir="solutions"):
    out = {}
    for name in SIZES:
        p = os.path.join(sol_dir, name + ".json")
        try:
            out[name] = verify(name, json.load(open(p))) if os.path.exists(p) else (0, "missing")
        except Exception as e:
            out[name] = (0, f"unreadable: {e}")
    return out

if __name__ == "__main__":
    for k, v in check_all().items():
        print(f"{k:8s} weight={v[0]:5d}  {v[1]}")
