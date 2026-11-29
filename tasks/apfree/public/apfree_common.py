"""Groups and exact verifier for the 3-AP-free set task."""
import itertools, json, os

GROUPS = {            # name -> moduli (the group is Z_m1 x Z_m2 x ...)
    "A_4x4x4x4": [4, 4, 4, 4],
    "D_7x7x7": [7, 7, 7],
    "E_6x6x6": [6, 6, 6],
    "F_3x3x3x4x4": [3, 3, 3, 4, 4],
    "G_8x8x8": [8, 8, 8],
    "I_5x5x5x5": [5, 5, 5, 5],
    "J_6x6x6x6": [6, 6, 6, 6],
    "K_4x4x4x4x4x4": [4, 4, 4, 4, 4, 4],
}

def verify(mods, elems):
    """elems: list of coordinate lists. Returns (size, 'ok') or (0, reason).
    Forbidden: three DISTINCT elements x, y, z of the set with x + z = 2y (coordinatewise, mod the moduli)."""
    try:
        S = set()
        for e in elems:
            t = tuple(int(c) for c in e)
            if len(t) != len(mods) or any(not (0 <= c < m) for c, m in zip(t, mods)):
                return 0, f"element {e} not in group"
            if t in S:
                return 0, f"duplicate element {e}"
            S.add(t)
    except Exception as ex:
        return 0, f"malformed: {ex}"
    L = sorted(S)
    for i, x in enumerate(L):
        for z in L[i + 1:]:
            s = tuple((a + b) % m for a, b, m in zip(x, z, mods))
            # all y with 2y = x+z
            opts = []
            for c, m in zip(s, mods):
                o = [y for y in range(m) if (2 * y) % m == c]
                if not o:
                    break
                opts.append(o)
            else:
                for y in itertools.product(*opts):
                    if y in S and y != x and y != z:
                        return 0, f"3-AP found: {x}, {y}, {z}"
    return len(S), "ok"

def check_all(sol_dir="solutions"):
    out = {}
    for name, mods in GROUPS.items():
        p = os.path.join(sol_dir, name + ".json")
        if not os.path.exists(p):
            out[name] = (0, "missing"); continue
        try:
            out[name] = verify(mods, json.load(open(p)))
        except Exception as ex:
            out[name] = (0, f"unreadable: {ex}")
    return out

if __name__ == "__main__":
    for k, v in check_all().items():
        print(f"{k:14s} size={v[0]:4d}  {v[1]}")
