"""Local referee. Usage: python3 referee.py "<cmd A>" "<cmd B>" [n_games] [seed]
Protocol (one line each way, flush after every reply):
  referee -> bot : init <X|O> <removed cells as r,c;r,c;...>          bot -> referee : ready      (within 3 s)
  referee -> bot : "start" (you are X, first move) or "move <r1> <c1> <r2> <c2>" (opponent's last action)
  bot -> referee : <r1> <c1> <r2> <c2>                                 (within the move time limit)
  referee -> bot : end
Illegal action, malformed reply, crash or timeout = immediate forfeit (loss with margin -20).
"""
import subprocess, sys, time, shlex, select, os, signal
from game import N, MAX_PLIES, initial, removed_cells, legal_moves, apply, points

MOVE_LIMIT = 0.15

class Bot:
    def __init__(self, cmd, popen=None):
        self.p = popen(cmd) if popen else subprocess.Popen(shlex.split(cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        self.buf = b""
    def send(self, line):
        try:
            self.p.stdin.write((line + "\n").encode()); self.p.stdin.flush()
        except Exception:
            pass
    def recv(self, limit):
        end = time.time() + limit; fd = self.p.stdout.fileno()
        while b"\n" not in self.buf:
            left = end - time.time()
            if left <= 0:
                return None
            r, _, _ = select.select([fd], [], [], left)
            if not r:
                return None
            chunk = os.read(fd, 4096)
            if not chunk:
                return None
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode("utf8", "replace").strip()
    def kill(self):
        try:
            os.killpg(self.p.pid, signal.SIGKILL)
        except Exception:
            pass

def play(cmd_x, cmd_o, seed, popen=None, move_limit=MOVE_LIMIT, grace=0.0):
    """Returns (points_x, points_o, forfeit_by or None, reason)."""
    removed = removed_cells(seed)
    bots = {"X": Bot(cmd_x, popen), "O": Bot(cmd_o, popen)}
    try:
        rs = ";".join(f"{r},{c}" for r, c in removed)
        for s in "XO":
            bots[s].send(f"init {s} {rs}")
        for s in "XO":
            if bots[s].recv(3.0 + grace) != "ready":
                return (0, 20, s, "no ready") if s == "X" else (20, 0, s, "no ready")
        b, last, turn = initial(removed), None, "X"
        for ply in range(MAX_PLIES):
            moves = legal_moves(b, turn)
            if not moves:
                break
            bots[turn].send("start" if last is None else "move %d %d %d %d" % last)
            rep = bots[turn].recv(move_limit + grace)
            mv = None
            if rep is not None:
                try:
                    t = tuple(map(int, rep.split()))
                    mv = next((m for m in moves if m[:4] == t), None)
                except Exception:
                    mv = None
            if mv is None:
                why = "timeout" if rep is None else f"illegal reply {rep!r}"
                return (0, 20, turn, why) if turn == "X" else (20, 0, turn, why)
            apply(b, mv); last = mv[:4]; turn = "O" if turn == "X" else "X"
        return (*points(b), None, "ok")
    finally:
        for bot in bots.values():
            bot.send("end"); bot.kill()

if __name__ == "__main__":
    a, bcmd = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    seed0 = int(sys.argv[4]) if len(sys.argv) > 4 else 100
    wins = draws = 0; margin = 0
    for g in range(n):
        seed = seed0 + g // 2
        if g % 2 == 0:
            sx, so, ff, why = play(a, bcmd, seed); ma = sx - so; side = "X"
        else:
            sx, so, ff, why = play(bcmd, a, seed); ma = so - sx; side = "O"
        wins += ma > 0; draws += ma == 0; margin += ma
        print(f"game {g} (A plays {side}, seed {seed}): X {sx} - O {so}  [{why}{' forfeit by ' + ff if ff else ''}]  A margin {ma:+d}")
    print(f"A: {wins} wins, {draws} draws, {n - wins - draws} losses, mean margin {margin / n:+.2f}")
