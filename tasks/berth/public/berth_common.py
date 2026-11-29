"""Instance generator, validator and cost function for the tidal berth allocation task."""
import json, math, random

def gen_instance(seed):
    r = random.Random(seed)
    L = r.choice([60, 80, 100])                     # quay length (integer positions 0..L)
    n = r.randint(40, 80)
    T = r.choice([24, 36, 48])                      # tide period; high tide during [k*T, k*T + T/2)
    ships, t = [], 0
    for i in range(n):
        t += r.choice([0, 0, 1, 1, 2, 3, 5])
        ln = r.randint(6, 30)
        ships.append(dict(arrival=t, length=ln, proc=r.randint(3, 16), weight=r.randint(1, 9),
                          pref=r.randint(0, L - ln), deep=r.random() < 0.3))
    return dict(L=L, T=T, ships=ships)

def duration(ship, x):
    """Handling time depends on the distance from the ship's preferred position."""
    return math.ceil(ship["proc"] * (1 + 0.03 * abs(x - ship["pref"])))

def cost(inst, schedule):
    """schedule: list of [start_time, position] per ship (integers). Returns (total weighted flow time, 'ok') or (None, reason).
    Rules: start >= arrival; 0 <= position <= L - length; a DEEP ship may only START during high tide
    (start mod T < T/2); two ships may not overlap in both time [start, start+duration) and space [x, x+length)."""
    S = inst["ships"]
    try:
        if len(schedule) != len(S):
            return None, "wrong number of ships"
        rects, total = [], 0
        for sh, (s, x) in zip(S, schedule):
            if s != int(s) or x != int(x):
                return None, "non-integer value"
            s, x = int(s), int(x)
            if s < sh["arrival"] or x < 0 or x + sh["length"] > inst["L"]:
                return None, "start before arrival or position off the quay"
            if sh["deep"] and (s % inst["T"]) >= inst["T"] / 2:
                return None, "deep ship starts at low tide"
            d = duration(sh, x)
            rects.append((s, s + d, x, x + sh["length"]))
            total += sh["weight"] * (s + d - sh["arrival"])
    except Exception as e:
        return None, f"malformed: {e}"
    order = sorted(range(len(rects)), key=lambda i: rects[i][0])
    for a in range(len(order)):
        s1, e1, x1, y1 = rects[order[a]]
        for b in range(a + 1, len(order)):
            s2, e2, x2, y2 = rects[order[b]]
            if s2 >= e1:
                break
            if x1 < y2 and x2 < y1:
                return None, f"ships {order[a]} and {order[b]} overlap"
    return total, "ok"

def greedy(inst):
    """Reference: first-come-first-served, each ship at its preferred position at the earliest feasible time."""
    placed, out = [], []
    for sh in inst["ships"]:
        s, x = sh["arrival"], sh["pref"]
        d = duration(sh, x)
        while True:
            if sh["deep"] and (s % inst["T"]) >= inst["T"] / 2:
                s = (s // inst["T"] + 1) * inst["T"]; continue
            clash = [e for (s2, e, x2, y2) in placed if s < e and s2 < s + d and x < y2 and x2 < x + sh["length"]]
            if not clash:
                break
            s = min(clash)
        placed.append((s, s + d, x, x + sh["length"])); out.append([s, x])
    return out
