"""Hidden reference bots: lookahead on the potential. argv[1] = depth (2 or 3)."""
import sys, random
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "public"))
from game import N, placements
W = [0, 1, 4, 12, 40]
DEPTH = int(sys.argv[1]) if len(sys.argv) > 1 else 2

def gains(board, who, oth, P, by_cell, cells):
    out = []
    for cell in cells:
        v = 0.0
        for i in by_cell.get(cell, ()):
            own = 0; op = 0
            for x in P[i]:
                b = board.get(x)
                if b == who: own += 1
                elif b == oth: op += 1
            if op == 0: v += W[own + 1] - W[own]
            if own == 0: v += 0.8 * W[op]
        out.append((v, cell))
    out.sort(reverse=True)
    return out

for line in sys.stdin:
    t = line.split()
    if not t: continue
    if t[0] == "init":
        me = t[1]; opp = "O" if me == "X" else "X"
        blocked = set(tuple(map(int, x.split(","))) for x in t[2].split(";"))
        P = placements(blocked); board = {}; by_cell = {}
        for i, cells in enumerate(P):
            for c in cells: by_cell.setdefault(c, []).append(i)
        free = [(r, c) for r in range(N) for c in range(N) if (r, c) not in blocked]
        print("ready", flush=True)
    elif t[0] in ("start", "move"):
        if t[0] == "move":
            m = (int(t[1]), int(t[2])); board[m] = opp; free.remove(m)
        g1 = gains(board, me, opp, P, by_cell, free)
        best, bv = g1[0][1], -1e18
        for v1, c1 in g1[:6 if DEPTH == 2 else 5]:
            board[c1] = me
            rest = [c for c in free if c != c1]
            val = v1
            if rest:
                g2 = gains(board, opp, me, P, by_cell, rest)
                if DEPTH == 2 or len(rest) < 2:
                    val = v1 - 0.9 * g2[0][0]
                else:
                    worst = 1e18
                    for v2, c2 in g2[:4]:
                        board[c2] = opp
                        g3 = gains(board, me, opp, P, by_cell, [c for c in rest if c != c2])
                        worst = min(worst, v1 - v2 + 0.8 * g3[0][0])
                        del board[c2]
                    val = worst
            del board[c1]
            val += random.random() * 0.01
            if val > bv: best, bv = c1, val
        board[best] = me; free.remove(best)
        print(best[0], best[1], flush=True)
    elif t[0] == "end":
        break
