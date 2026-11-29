"""Hidden generator of the telemetry log format. python3 gen.py <seed> <n_lines> > file"""
import random, sys

STATES = ["IDLE", "RUN", "RUN_HI", "COOL", "FAULT"]
MEAN = {"IDLE": 21.0, "RUN": 48.0, "RUN_HI": 71.0, "COOL": 33.0, "FAULT": 90.0}
TRANS = {"IDLE": [("IDLE", .93), ("RUN", .07)], "RUN": [("RUN", .90), ("RUN_HI", .05), ("COOL", .04), ("FAULT", .01)],
         "RUN_HI": [("RUN_HI", .85), ("RUN", .10), ("FAULT", .05)], "COOL": [("COOL", .80), ("IDLE", .20)],
         "FAULT": [("FAULT", .70), ("COOL", .30)]}

def gen(seed, n):
    r = random.Random(seed)
    ndev = r.randint(12, 28)
    devs = []
    for d in r.sample(range(1, 100), ndev):
        devs.append(dict(id=f"n{d:02d}", period=r.choice([250, 500, 500, 1000, 1000, 2000, 5000]), jit=r.choice([0, 1, 3, 12]),
                         next=1_790_000_000_000 + r.randint(0, 5000), state="IDLE", v=MEAN["IDLE"], seq=r.randint(0, 9999),
                         fw=f"{r.randint(1,4)}.{r.randint(0,9)}.{r.randint(0,20)}"))
    lines = []
    for _ in range(n):
        d = min(devs, key=lambda x: (x["next"], x["id"]))
        ts = d["next"]
        x = r.random(); acc = 0
        for s, p in TRANS[d["state"]]:
            acc += p
            if x < acc:
                d["state"] = s; break
        d["v"] += 0.15 * (MEAN[d["state"]] - d["v"]) + r.gauss(0, 0.35)       # mean-reverting walk towards the state mean
        v1 = round(d["v"], 2)
        v2 = round(v1 * 1.8 + 32 + r.choice([-0.1, 0, 0, 0, 0.1]), 1)          # Fahrenheit copy with small rounding noise
        d["seq"] = (d["seq"] + 1) % 10000
        load = min(99, max(0, int((v1 - 15) * 1.2 + r.randint(-3, 3))))
        chk = (ts * 31 + int(round(v1 * 100)) * 17 + d["seq"] * 7 + int(d["id"][1:])) % 65521
        if d["state"] == "FAULT" and r.random() < 0.3:
            msg = f" err=E{r.choice([101, 101, 101, 204, 507])}"
        else:
            msg = ""
        lines.append(f"{ts} {d['id']} fw={d['fw']} seq={d['seq']:04d} {d['state']} t={v1:.2f}C/{v2:.1f}F load={load}% chk={chk:04x}{msg}")
        d["next"] = ts + d["period"] + r.randint(-d["jit"], d["jit"])
    return "\n".join(lines) + "\n"

if __name__ == "__main__":
    sys.stdout.write(gen(int(sys.argv[1]), int(sys.argv[2])))
