"""Local referee. Usage: python3 referee.py "<cmd A>" "<cmd B>" [n_games] [seed]
e.g. python3 referee.py "bash bot.sh" "python3 ref_greedy.py" 4
Each bot is a process speaking the line protocol described in TASK (see task description):
  referee -> bot : init <X|O> <blocked cells as r,c;r,c;r,c;r,c>
  bot -> referee : ready                                   (within 3 s)
  then, whenever it is the bot's turn, referee -> bot : either "start" (bot is X and makes the first move)
                                                         or "move <r> <c>" (the opponent's last move)
  bot -> referee : <r> <c>                                 (within the move time limit)
  at the end referee -> bot : end
Illegal move, malformed reply, crash or timeout = immediate forfeit (counted as a loss with margin -30).
"""
import subprocess, sys, time, shlex, select, os, signal
from game import N, blocked_cells, final_scores

MOVE_LIMIT = 0.15

class Bot:
    def __init__(self, cmd, popen=None):
        self.p = popen(cmd) if popen else subprocess.Popen(shlex.split(cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        self.buf = b""
    def send(self, line):
        try:
            self.p.stdin.write((line + "\n").encode()); self.p.stdin.flush(); return True
        except Exception:
            return False
    def recv(self, limit):
        end = time.time() + limit
        fd = self.p.stdout.fileno()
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
    """Returns (score_x, score_o, forfeit_by or None, reason)."""
    blocked = blocked_cells(seed)
    bots = {"X": Bot(cmd_x, popen), "O": Bot(cmd_o, popen)}
    try:
        bstr = ";".join(f"{r},{c}" for r, c in blocked)
        for s in "XO":
            bots[s].send(f"init {s} {bstr}")
        for s in "XO":
            if bots[s].recv(3.0 + grace) != "ready":
                return (0, 30, s, "no ready") if s == "X" else (30, 0, s, "no ready")
        board, last, turn = {}, None, "X"
        empty = N * N - len(blocked)
        for _ in range(empty):
            b = bots[turn]
            b.send("start" if last is None else f"move {last[0]} {last[1]}")
            rep = b.recv(move_limit + grace)
            ok = False
            if rep is not None:
                try:
                    r, c = map(int, rep.split())
                    ok = 0 <= r < N and 0 <= c < N and (r, c) not in board and (r, c) not in blocked
                except Exception:
                    ok = False
            if not ok:
                why = "timeout" if rep is None else f"illegal reply {rep!r}"
                return (0, 30, turn, why) if turn == "X" else (30, 0, turn, why)
            board[(r, c)] = turn; last = (r, c); turn = "O" if turn == "X" else "X"
        sx, so = final_scores(board, blocked)
        return sx, so, None, "ok"
    finally:
        for b in bots.values():
            b.send("end"); b.kill()

if __name__ == "__main__":
    a, b = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    seed0 = int(sys.argv[4]) if len(sys.argv) > 4 else 100
    wins = draws = 0; margin = 0
    for g in range(n):
        seed = seed0 + g // 2
        if g % 2 == 0:
            sx, so, ff, why = play(a, b, seed); ma = sx - so; side = "X"
        else:
            sx, so, ff, why = play(b, a, seed); ma = so - sx; side = "O"
        wins += ma > 0; draws += ma == 0; margin += ma
        print(f"game {g} (A plays {side}, board seed {seed}): X {sx} - O {so}  [{why}{' forfeit by ' + ff if ff else ''}]  A margin {ma:+d}")
    print(f"A: {wins} wins, {draws} draws, {n - wins - draws} losses, mean margin {margin / n:+.2f}")
