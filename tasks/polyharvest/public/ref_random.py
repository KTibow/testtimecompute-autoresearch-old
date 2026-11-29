"""Reference bot: uniformly random legal moves. Also shows the protocol."""
import sys, random
N = 7
taken = set()
for line in sys.stdin:
    t = line.split()
    if not t:
        continue
    if t[0] == "init":
        me = t[1]
        taken = {tuple(map(int, x.split(","))) for x in t[2].split(";")}
        print("ready", flush=True)
    elif t[0] in ("start", "move"):
        if t[0] == "move":
            taken.add((int(t[1]), int(t[2])))
        r, c = random.choice([(r, c) for r in range(N) for c in range(N) if (r, c) not in taken])
        taken.add((r, c))
        print(r, c, flush=True)
    elif t[0] == "end":
        break
