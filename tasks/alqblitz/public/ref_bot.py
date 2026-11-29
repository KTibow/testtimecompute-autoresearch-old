"""Reference bot. `python3 ref_bot.py random` plays random legal actions; `python3 ref_bot.py greedy` captures when
it can and otherwise avoids leaving a piece capturable when possible. Also an example of the protocol."""
import sys, random
from game import initial, legal_moves, apply, points
mode = sys.argv[1] if len(sys.argv) > 1 else "random"
for line in sys.stdin:
    t = line.split()
    if not t:
        continue
    if t[0] == "init":
        me = t[1]; opp = "O" if me == "X" else "X"
        removed = [tuple(map(int, x.split(","))) for x in t[2].split(";")] if len(t) > 2 else []
        b = initial(removed)
        print("ready", flush=True)
    elif t[0] in ("start", "move"):
        if t[0] == "move":
            q = tuple(map(int, t[1:5]))
            apply(b, next(m for m in legal_moves(b, opp) if m[:4] == q))
        moves = legal_moves(b, me)
        if mode == "greedy":
            def val(m):
                nb = dict(b); apply(nb, m)
                threat = any(x[4] for x in legal_moves(nb, opp))
                px, po = points(nb); adv = (px - po) if me == 'X' else (po - px)
                return adv - (2.5 if threat else 0) + random.random() * 0.1
            mv = max(moves, key=val)
        else:
            mv = random.choice(moves)
        apply(b, mv)
        print(*mv[:4], flush=True)
    elif t[0] == "end":
        break
