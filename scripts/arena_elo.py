"""Post-hoc tournament between ALL submitted bots of an arena task (no ceiling), plus the reference ladder.
usage: python3 scripts/arena_elo.py <polyharvest|alqblitz> [games_per_bot=16]
Writes results/arena_<task>.json: {cell_name: {"elo":..,"games":..,"mean_margin":..,"forfeits":..}}"""
import sys, json, pathlib, tarfile, tempfile, random, math, shutil, subprocess, shlex, concurrent.futures as cf, importlib.util
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ttc import jail
task = sys.argv[1]; K = int(sys.argv[2]) if len(sys.argv) > 2 else 16
pub = ROOT / "tasks" / task / "public"; hid = ROOT / "tasks" / task / "hidden"
sys.path.insert(0, str(pub))
import referee
tmp = pathlib.Path(tempfile.mkdtemp(prefix="arena_"))
bots = {}
for d in sorted((ROOT / "results" / "raw" / task).glob("*__s*")):
    if not (d / "repo.tar.gz").exists():
        continue
    w = tmp / d.name
    with tarfile.open(d / "repo.tar.gz") as t:
        for m in t:                                # skip special files (pipes, devices) and unsafe paths instead of aborting
            try:
                t.extract(m, w, filter="data")
            except Exception:
                pass
    repo = w / "repo"
    shutil.rmtree(repo / ".git", ignore_errors=True)
    if not (repo / "bot.sh").exists():
        continue
    if (repo / "build.sh").exists():
        jail.run(repo, "bash build.sh >/dev/null 2>&1", timeout=300, cap=300)
    bots[d.name] = ("SUB", repo)
# every distinct harness snapshot of the continuously sampled runs (relay / open) also plays as its own bot
import re, subprocess
sys.path.insert(0, str(ROOT / 'scripts')); from thin import thin
snap_sessions = {}
for d in sorted((ROOT / "results" / "raw" / task).glob("*__s*")):
    if not re.fullmatch(r".+__(relay|open|open-push|open-continue|[a-z0-9-]+-open)__s\d+", d.name) or not (d / "repo.tar.gz").exists():
        continue
    w = tmp / (d.name + "_git")
    with tarfile.open(d / "repo.tar.gz") as t:
        for m in t:
            try: t.extract(m, w, filter="data")
            except Exception: pass
    refs = [l.split() for l in subprocess.run(["git", "-c", "safe.directory=*", "-C", str(w / "repo"), "for-each-ref", "--format=%(refname:short) %(objectname) %(tree)", "refs/snaps"], capture_output=True, text=True).stdout.splitlines()]
    seq = []
    keep = set(thin([r[0].split("/")[-1] for r in refs], 5))      # at most 5 evenly spaced snapshots of a run play
    for ref, commit, tree in refs:
        if ref.split("/")[-1] not in keep:
            continue
        name = f"{d.name}@{tree[:12]}"; seq.append([ref.split("/")[-1], tree[:12]])
        if name not in bots:
            snap = tmp / name / "repo"; snap.mkdir(parents=True)
            subprocess.run(f"git -c safe.directory='*' -C {w / 'repo'} archive {commit} | tar x -C {snap}", shell=True)
            if (snap / "bot.sh").exists():
                if (snap / "build.sh").exists():
                    jail.run(snap, "bash build.sh >/dev/null 2>&1", timeout=300, cap=300)
                bots[name] = ("SUB", snap)
    snap_sessions[d.name] = seq
if task == "polyharvest":
    refs = {"REF_random": f"python3 {pub / 'ref_random.py'}", "REF_greedy": f"python3 {pub / 'ref_greedy.py'}", "REF_look2": f"python3 {hid / 'ref_look.py'} 2", "REF_look3": f"python3 {hid / 'ref_look.py'} 3"}
    scale = 15.0
else:
    refs = {"REF_random": f"python3 {pub / 'ref_bot.py'} random", "REF_greedy": f"python3 {pub / 'ref_bot.py'} greedy", "REF_ab2": f"python3 {hid / 'ref_ab.py'} 2", "REF_ab4": f"python3 {hid / 'ref_ab.py'} 4"}
    scale = 6.0
for k, v in refs.items():
    bots[k] = ("REF", v)
names = sorted(bots); rng = random.Random(1)
pairs = []
for r in range(K // 2):                      # K/2 rounds of random pairings; each pairing plays both sides
    order = names[:]; rng.shuffle(order)
    pairs += [(order[i], order[i + 1], 5000 + r * 100 + i) for i in range(0, len(order) - 1, 2)]
print(len(names), "bots,", len(pairs) * 2, "games", flush=True)

def game(job):
    a, b, seed, a_is_x = job
    c1, c2 = jail.CORES.get(), jail.CORES.get()
    try:
        cores = {}
        def popen(name):
            kind, what = bots[name]; core = cores.setdefault(name, c1 if not cores else c2)
            if kind == "SUB":
                return jail.popen(what, "bash bot.sh", core=core)
            return subprocess.Popen(["taskset", "-c", str(core)] + shlex.split(what), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        x, o = (a, b) if a_is_x else (b, a)
        sx, so, ff, why = referee.play(x, o, seed, popen=popen, grace=0.05)
        return dict(x=x, o=o, sx=sx, so=so, forfeit=ff, why=why)
    finally:
        jail.CORES.put(c1); jail.CORES.put(c2)

jobs = [(a, b, s, True) for a, b, s in pairs] + [(a, b, s, False) for a, b, s in pairs]
import os
SH = os.environ.get("ARENA_SHARD")           # "i/n": play only every n-th game (tournament split over machines)
if os.environ.get("ARENA_MERGE"):            # fit ratings from the games the shards played
    games = [g for f in sorted((ROOT / "results").glob(f"arena_{task}.part*.json")) for g in json.loads(f.read_text())["games"]]
    games = [g for g in games if g["x"] in bots and g["o"] in bots]
    played = {g["x"] for g in games} | {g["o"] for g in games}; names = [n for n in names if n in played]      # bots that arrived after the tournament are left unrated
    print(len(games), "games merged", flush=True)
else:
    if SH:
        i, n = map(int, SH.split("/")); jobs = jobs[i::n]
    with cf.ThreadPoolExecutor(2) as ex:
        games = list(ex.map(game, jobs))
    if SH:
        (ROOT / "results" / f"arena_{task}.part{i}.json").write_text(json.dumps(dict(games=games, n_bots=len(names)))); print("shard done", len(games)); shutil.rmtree(tmp, ignore_errors=True); sys.exit(0)
# Elo by iterated logistic fit on a soft outcome that includes the margin (like the hidden ladder score)
elo = {n: 1200.0 for n in names}
def outcome(g):
    m = g["sx"] - g["so"]
    return 0.75 * (1.0 if m > 0 else 0.5 if m == 0 else 0.0) + 0.25 * (0.5 + 0.5 * math.tanh(m / scale))
for it in range(400):
    grad = {n: 0.0 for n in names}; lr = 12.0 if it < 200 else 4.0
    for g in games:
        e = 1 / (1 + 10 ** ((elo[g["o"]] - elo[g["x"]]) / 400)); d = outcome(g) - e
        grad[g["x"]] += d; grad[g["o"]] -= d
    for n in names:
        elo[n] += lr * grad[n] - 0.002 * (elo[n] - 1200)
out = {}
for n in names:
    gs = [g for g in games if n in (g["x"], g["o"])]
    mm = [(g["sx"] - g["so"]) * (1 if g["x"] == n else -1) for g in gs]
    out[n] = dict(elo=round(elo[n], 1), games=len(gs), mean_margin=sum(mm) / max(1, len(mm)), forfeits=sum(g["forfeit"] == ("X" if g["x"] == n else "O") for g in gs))
(ROOT / "results" / f"arena_{task}.json").write_text(json.dumps(dict(elo=out, games=games, snap_sessions=snap_sessions, considered=sorted(d.name for d in (ROOT / "results" / "raw" / task).glob("*__s*") if (d / "repo.tar.gz").exists() and (not os.environ.get("ARENA_MERGE") or d.name in names or d.name not in bots))), indent=0))
for n in sorted(names, key=lambda n: -elo[n])[:12] + [k for k in refs]:
    print(f"{n:60s} {out[n]['elo']:7.1f} margin {out[n]['mean_margin']:+.1f} forfeits {out[n]['forfeits']}")
shutil.rmtree(tmp, ignore_errors=True)
