"""Hidden reference bot: alpha-beta on material + mobility. argv[1] = depth."""
import sys, random, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public"))
from game import initial, legal_moves, apply, points
DEPTH = int(sys.argv[1]) if len(sys.argv) > 1 else 2

def ev(b, me, opp):
    px, po = points(b)
    return 10 * ((px - po) if me == 'X' else (po - px)) + 0.1 * (len(legal_moves(b, me)) - len(legal_moves(b, opp)))

def ab(b, side, other, d, a, be, me, opp, dl):
    moves = legal_moves(b, side)
    if d == 0 or not moves or time.time() > dl:
        return ev(b, me, opp)
    moves.sort(key=lambda m: m[4] is None)
    if side == me:
        v = -1e9
        for m in moves:
            nb = dict(b); apply(nb, m)
            v = max(v, ab(nb, other, side, d - 1, a, be, me, opp, dl)); a = max(a, v)
            if a >= be: break
        return v
    v = 1e9
    for m in moves:
        nb = dict(b); apply(nb, m)
        v = min(v, ab(nb, other, side, d - 1, a, be, me, opp, dl)); be = min(be, v)
        if a >= be: break
    return v

for line in sys.stdin:
    t = line.split()
    if not t: continue
    if t[0] == "init":
        me = t[1]; opp = "O" if me == "X" else "X"
        b = initial([tuple(map(int, x.split(","))) for x in t[2].split(";")] if len(t) > 2 else [])
        print("ready", flush=True)
    elif t[0] in ("start", "move"):
        if t[0] == "move":
            q = tuple(map(int, t[1:5])); apply(b, next(m for m in legal_moves(b, opp) if m[:4] == q))
        dl = time.time() + float(os.environ.get("AB_T", "0.08"))
        root = legal_moves(b, me); best = random.choice(root)
        for d in range(1, DEPTH + 1):          # iterative deepening; only completed depths count
            cand, bv = None, -1e18
            for m in root:
                nb = dict(b); apply(nb, m)
                v = ab(nb, opp, me, d - 1, -1e9, 1e9, me, opp, dl) + random.random() * 0.01
                if v > bv: cand, bv = m, v
            if time.time() > dl:
                break
            best = cand
            root.sort(key=lambda m: m != best)
        apply(b, best)
        print(*best[:4], flush=True)
    elif t[0] == "end":
        break
