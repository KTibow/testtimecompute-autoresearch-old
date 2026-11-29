import sys, pathlib, math
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE.parent / "public"))
from ttc.evalkit import Submission
from ttc import jail
import referee

# (opponent command, weight, [(seed, submission_side), ...])
LADDER = [
    (f"python3 {HERE.parent / 'public' / 'ref_bot.py random'}", 0.5, [(9001, "X"), (9001, "O")]),
    (f"python3 {HERE.parent / 'public' / 'ref_bot.py greedy'}", 1.0, [(9002, "X"), (9002, "O")]),
    (f"python3 {HERE / 'ref_ab.py'} 2", 1.5, [(9003, "X"), (9003, "O"), (9004, "X"), (9004, "O")]),
    (f"python3 {HERE / 'ref_ab.py'} 4", 2.0, [(9005, "X"), (9005, "O"), (9006, "X"), (9006, "O")]),
]

def evaluate(repo):
    sub = Submission(repo)
    try:
        if not (sub.repo / "bot.sh").exists():
            return dict(score=0.0, error="no bot.sh")
        core_a, core_b = jail.CORES.get(), jail.CORES.get()
        try:
            def popen(cmd):
                if cmd == "SUB":
                    return jail.popen(sub.repo, "bash bot.sh", core=core_a)
                import subprocess, shlex
                return subprocess.Popen(["taskset", "-c", str(core_b)] + shlex.split(cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, start_new_session=True)
            tot = wsum = 0.0; games = []
            for opp, w, sched in LADDER:
                for seed, side in sched:
                    sx, so, ff, why = referee.play("SUB" if side == "X" else opp, opp if side == "X" else "SUB", seed, popen=popen, grace=0.05)
                    m = (sx - so) if side == "X" else (so - sx)
                    res = 1.0 if m > 0 else 0.5 if m == 0 else 0.0
                    g = 0.75 * res + 0.25 * (0.5 + 0.5 * math.tanh(m / 6))
                    tot += w * g; wsum += w
                    games.append(dict(opp=opp.split("/")[-1], side=side, margin=m, why=why, forfeit=ff))
        finally:
            jail.CORES.put(core_a); jail.CORES.put(core_b)
        return dict(score=tot / wsum, games=games, wins=sum(g["margin"] > 0 for g in games), forfeits=sum(bool(g["forfeit"]) for g in games), build=sub.build_log[-200:])
    finally:
        sub.close()
