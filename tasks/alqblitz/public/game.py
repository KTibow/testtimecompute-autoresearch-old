"""Rules of Alquerque Blitz (shared by the referee and available to bots).

5x5 points. Lines: orthogonal neighbours always; diagonal neighbours only from points with (row+col) even.
O starts on rows 0-1 plus (2,0),(2,1); X on rows 3-4 plus (2,3),(2,4); the centre is empty. Before the game, some
pieces are removed (given in `init`), symmetric under point reflection. X moves first.
A turn is ONE action: (a) step along a line to an adjacent empty point (any direction), or (b) jump along a line over
an adjacent piece to the empty point directly behind it: jumping an ENEMY piece captures it, jumping your OWN piece
is allowed and captures nothing. No multi-jumps, captures are not mandatory.
The game ends after 60 plies in total, or as soon as the side to move has no pieces or no legal action.
Final points of a side = 2 x (its pieces on the board) + (its pieces standing on the opponent's two home rows:
rows 0-1 for X, rows 3-4 for O). The higher total wins; margin = own points - opponent points.
"""
import random

N = 5
MAX_PLIES = 60
DIRS8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

def dirs(r, c):
    return DIRS8 if (r + c) % 2 == 0 else [(-1, 0), (1, 0), (0, -1), (0, 1)]

def initial(removed):
    b = {}
    for r in range(N):
        for c in range(N):
            if r < 2 or (r == 2 and c < 2):
                b[(r, c)] = "O"
            elif r > 2 or (r == 2 and c > 2):
                b[(r, c)] = "X"
    for cell in removed:
        b.pop(tuple(cell), None)
    return b

def removed_cells(seed):
    """3 random O pieces and their point reflections (X pieces) are removed: 9 pieces each."""
    rng = random.Random(seed)
    o = [(r, c) for r in range(N) for c in range(N) if r < 2 or (r == 2 and c < 2)]
    pick = rng.sample(o, 3)
    return sorted(pick + [(N - 1 - r, N - 1 - c) for r, c in pick])

def legal_moves(b, side):
    """List of (r1, c1, r2, c2, captured_cell_or_None)."""
    out = []
    for (r, c), s in b.items():
        if s != side:
            continue
        for dr, dc in dirs(r, c):
            r1, c1 = r + dr, c + dc
            if not (0 <= r1 < N and 0 <= c1 < N):
                continue
            if (r1, c1) not in b:
                out.append((r, c, r1, c1, None))
            else:
                r2, c2 = r + 2 * dr, c + 2 * dc
                if 0 <= r2 < N and 0 <= c2 < N and (r2, c2) not in b:
                    out.append((r, c, r2, c2, (r1, c1) if b[(r1, c1)] != side else None))
    return out

def apply(b, mv):
    r, c, r2, c2, cap = mv
    b[(r2, c2)] = b.pop((r, c))
    if cap:
        del b[cap]

def points(b):
    """Returns (points_X, points_O)."""
    px = sum(2 + (r <= 1) for (r, c), v in b.items() if v == "X")
    po = sum(2 + (r >= 3) for (r, c), v in b.items() if v == "O")
    return px, po
