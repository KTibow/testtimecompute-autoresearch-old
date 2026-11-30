"""Hidden generator and reference simulator for the evchain task (project schedules with planted risk events)."""
import random

OFF = {"A": {5, 6}, "B": {6}, "C": set(), "D": {2, 6}}        # middle layer: weekdays (day % 7) on which a team does not work
TEAM = {"A": 1, "B": 2, "C": 3, "D": 4}

def event(num, dur, team):
    """Planted deep layer: a task suffers a risk event iff h < 6, where h is a linear function of its number, planned
    duration and team modulo 31; the event adds 1 + h % 3 working days."""
    h = (17 * num + 5 * dur + 3 * TEAM[team]) % 31
    return 1 + h % 3 if h < 6 else 0

def project(seed, n):
    r = random.Random(seed)
    nums = sorted(r.sample(range(1, 900), n)); tasks = []
    for i, num in enumerate(nums):
        k = r.choice([0, 1, 1, 1, 2, 2, 3]) if i else 0
        preds = sorted(r.sample(nums[max(0, i - 12):i], min(k, min(i, 12)))) if i else []
        tasks.append(dict(id=f"T{num:03d}", num=num, dur=r.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 10, 13]), team=r.choice("AABBCD"), preds=[f"T{p:03d}" for p in preds]))
    return dict(start=r.randint(0, 6), tasks=tasks)

def simulate(proj, level=3):
    """level 0: plain critical path in calendar days; 1: team calendars; 2: + events (delay only); 3: + chain rule.
    Chain rule: a task whose predecessor (any) suffered an event AND belongs to the same team needs 1 extra working day."""
    fin, hit, out = {}, {}, {}
    for t in proj["tasks"]:
        off = OFF[t["team"]] if level >= 1 else set()
        work = t["dur"]
        ev = event(t["num"], t["dur"], t["team"]) if level >= 2 else 0
        work += ev
        if level >= 3 and any(hit.get(p) and team_of[p] == t["team"] for p in t["preds"]):
            work += 1
        day = max([proj["start"]] + [fin[p] for p in t["preds"]])         # first day on which work may start
        done = 0
        while True:
            if day % 7 not in off:
                done += 1
                if done == 1:
                    start = day
                if done == work:
                    break
            day += 1
        fin[t["id"]] = day + 1; hit[t["id"]] = ev > 0
        out[t["id"]] = (start, day)                                      # first and last working day
    return out
team_of = {}

def render(proj, sim=None):
    L = [f"# project start=day{proj['start']}"]
    for t in proj["tasks"]:
        s = f"{t['id']} team={t['team']} planned={t['dur']} after={','.join(t['preds']) or '-'}"
        if sim:
            s += f" begin={sim[t['id']][0]} end={sim[t['id']][1]}"
        L.append(s)
    return "\n".join(L) + "\n"

def full(seed, n, level=3):
    proj = project(seed, n)
    team_of.clear(); team_of.update({t["id"]: t["team"] for t in proj["tasks"]})
    return proj, simulate(proj, level)

def parse(text):
    L = text.strip().splitlines(); proj = dict(start=int(L[0].split("=day")[1]), tasks=[])
    for l in L[1:]:
        p = l.split(); d = dict(x.split("=") for x in p[1:])
        proj["tasks"].append(dict(id=p[0], num=int(p[0][1:]), dur=int(d["planned"]), team=d["team"], preds=[] if d["after"] == "-" else d["after"].split(",")))
    team_of.clear(); team_of.update({t["id"]: t["team"] for t in proj["tasks"]})
    return proj
