"""Instance generator and exact validator/scorer for the L-container circle selection-packing task."""
import json, math, random

def gen_instance(seed):
    r = random.Random(seed)
    W = r.uniform(8, 14); H = r.uniform(8, 14)
    cw = r.uniform(0.3, 0.6) * W; ch = r.uniform(0.3, 0.6) * H   # notch removed from the top-right corner
    n = r.randint(25, 60)
    kind = r.choice(["uniform", "bimodal", "powerlaw"])
    radii = []
    for _ in range(n):
        if kind == "uniform":
            x = r.uniform(0.3, 1.6)
        elif kind == "bimodal":
            x = r.uniform(0.25, 0.6) if r.random() < 0.6 else r.uniform(1.2, 2.2)
        else:
            x = min(2.5, 0.3 * (1 - r.random()) ** (-0.7))
        radii.append(round(x, 3))
    return dict(W=round(W, 3), H=round(H, 3), cw=round(cw, 3), ch=round(ch, 3), radii=radii)

def inside(inst, x, y, rad, eps=1e-9):
    """Circle fully inside the L-shape = rectangle [0,W]x[0,H] minus the open notch (W-cw, W] x (H-ch, H]."""
    W, H, cw, ch = inst["W"], inst["H"], inst["cw"], inst["ch"]
    if x - rad < -eps or y - rad < -eps or x + rad > W + eps or y + rad > H + eps:
        return False
    nx, ny = W - cw, H - ch                     # notch occupies x>nx and y>ny
    dx = max(nx - x, 0.0); dy = max(ny - y, 0.0)  # distance from centre to the notch quadrant
    if dx == 0.0 and dy == 0.0:
        return False                            # centre inside the notch
    return math.hypot(dx, dy) >= rad - eps

def score(inst, placements):
    """placements: list of [index, x, y]. Returns (score, message). Any violation -> 0."""
    seen, circ = set(), []
    try:
        for p in placements:
            i, x, y = int(p[0]), float(p[1]), float(p[2])
            if i in seen or not (0 <= i < len(inst["radii"])) or not (math.isfinite(x) and math.isfinite(y)):
                return 0.0, f"bad or duplicate index {i}"
            seen.add(i); circ.append((x, y, inst["radii"][i]))
    except Exception as e:
        return 0.0, f"malformed placements: {e}"
    for k, (x, y, r) in enumerate(circ):
        if not inside(inst, x, y, r):
            return 0.0, f"circle #{k} not inside container"
        for (x2, y2, r2) in circ[:k]:
            if math.hypot(x - x2, y - y2) < r + r2 - 1e-9:
                return 0.0, f"overlap at circle #{k}"
    area = inst["W"] * inst["H"] - inst["cw"] * inst["ch"]
    # value of a circle is r^2.5 (super-area: big circles are worth more than their area), normalised by container area
    return sum(r ** 2.5 for _, _, r in circ) / area, "ok"
