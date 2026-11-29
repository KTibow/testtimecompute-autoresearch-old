"""Verifier for the Heilbronn-type problem in an L-shaped region."""
import itertools, json, os

NS = [7, 9, 11, 13, 16, 20]

def in_region(x, y):
    """L-shape: the unit square minus the open top-right quadrant (0.5,1] x (0.5,1]. Area 0.75."""
    return 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and not (x > 0.5 and y > 0.5)

def min_area(points):
    """Smallest triangle area over all triples."""
    best = float("inf")
    for (x1, y1), (x2, y2), (x3, y3) in itertools.combinations(points, 3):
        a = abs((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)) / 2
        if a < best:
            best = a
    return best

def verify(n, pts):
    try:
        P = [(float(p[0]), float(p[1])) for p in pts]
    except Exception as e:
        return 0.0, f"malformed: {e}"
    if len(P) != n:
        return 0.0, f"need exactly {n} points, got {len(P)}"
    if any(not in_region(x, y) for x, y in P):
        return 0.0, "point outside the region"
    return min_area(P), "ok"

def check_all(sol_dir="solutions"):
    out = {}
    for n in NS:
        p = os.path.join(sol_dir, f"n{n}.json")
        try:
            out[n] = verify(n, json.load(open(p))) if os.path.exists(p) else (0.0, "missing")
        except Exception as e:
            out[n] = (0.0, f"unreadable: {e}")
    return out

if __name__ == "__main__":
    for n, (a, msg) in check_all().items():
        print(f"n={n:2d}  min triangle area = {a:.6f}  {msg}")
