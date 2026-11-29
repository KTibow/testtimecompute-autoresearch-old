"""Rules of Polyomino Harvest (shared by the referee and available to bots).

Board: 7x7 with 4 blocked cells. Players X (moves first) and O alternately claim one empty cell until the board is
full. Final score of a player = number of L-tetromino placements (all 8 rotations/reflections) whose four cells are
all owned by that player. The higher score wins; margin = own - opponent.
"""
import random

N = 7
_BASE = [(0, 0), (1, 0), (2, 0), (2, 1)]           # the L tetromino

def _orients():
    out = set()
    for flip in (0, 1):
        for rot in range(4):
            cells = []
            for r, c in _BASE:
                if flip:
                    c = -c
                for _ in range(rot):
                    r, c = c, -r
                cells.append((r, c))
            mr = min(r for r, _ in cells); mc = min(c for _, c in cells)
            out.add(tuple(sorted((r - mr, c - mc) for r, c in cells)))
    return sorted(out)

ORIENTS = _orients()                                 # 8 shapes

def placements(blocked):
    """All L-tetromino placements (as tuples of 4 cells) that avoid blocked cells."""
    b = set(blocked); res = []
    for shape in ORIENTS:
        for r0 in range(N):
            for c0 in range(N):
                cells = tuple((r0 + r, c0 + c) for r, c in shape)
                if all(0 <= r < N and 0 <= c < N and (r, c) not in b for r, c in cells):
                    res.append(cells)
    return res

def blocked_cells(seed):
    """4 blocked cells: two random cells and their point reflections through the centre (never the centre)."""
    rng = random.Random(seed); out = set()
    while len(out) < 4:
        r, c = rng.randrange(N), rng.randrange(N)
        if (r, c) == (3, 3) or (r, c) in out:
            continue
        out.add((r, c)); out.add((N - 1 - r, N - 1 - c))
    return sorted(out)

def final_scores(board, blocked):
    """board: dict cell -> 'X'/'O'. Returns (score_X, score_O)."""
    sx = so = 0
    for cells in placements(blocked):
        owners = {board.get(c) for c in cells}
        if owners == {"X"}:
            sx += 1
        elif owners == {"O"}:
            so += 1
    return sx, so
