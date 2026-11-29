"""Reference bot: one-ply greedy on a simple potential (own live placements weighted by fill, minus opponent's)."""
import sys, random
from game import N, placements
W = [0, 1, 4, 12, 40]
for line in sys.stdin:
    t = line.split()
    if not t:
        continue
    if t[0] == "init":
        me = t[1]; opp = "O" if me == "X" else "X"
        blocked = [tuple(map(int, x.split(","))) for x in t[2].split(";")]
        P = placements(blocked); board = {}
        by_cell = {}
        for i, cells in enumerate(P):
            for c in cells:
                by_cell.setdefault(c, []).append(i)
        print("ready", flush=True)
    elif t[0] in ("start", "move"):
        if t[0] == "move":
            board[(int(t[1]), int(t[2]))] = opp
        best, bv = None, -1e9
        for r in range(N):
            for c in range(N):
                if (r, c) in board or (r, c) in blocked:
                    continue
                v = random.random() * 0.01
                for i in by_cell.get((r, c), []):
                    own = sum(board.get(x) == me for x in P[i]); oth = sum(board.get(x) == opp for x in P[i])
                    if oth == 0:
                        v += W[own + 1] - W[own]      # progress on my live placement
                    if own == 0:
                        v += 0.8 * W[oth]             # killing an opponent's live placement
                if v > bv:
                    best, bv = (r, c), v
        board[best] = me
        print(best[0], best[1], flush=True)
    elif t[0] == "end":
        break
