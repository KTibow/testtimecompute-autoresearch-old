"""Hidden generator and reference encoder for the framefmt task."""
import json, random

P = 65521

def zz(v):
    return (v << 1) ^ (v >> 63) if v >= 0 else ((-v) << 1) - 1
def varint(u):
    out = bytearray()
    while True:
        b = u & 0x7F; u >>= 7
        out.append(b | (0x80 if u else 0))
        if not u:
            return bytes(out)
def stuff(b):
    out = bytearray()
    for x in b:
        if x in (0x7E, 0x7D):
            out += bytes([0x7D, x ^ 0x20])
        else:
            out.append(x)
    return bytes(out)

def check(m):
    """Planted deep layer: a linear function of the field VALUES modulo a prime (not of the bytes)."""
    return (31 * m["seq"] + 7 * m["chan"] + 17 * sum((i + 1) * v for i, v in enumerate(m["vals"])) + 3 * len(m["label"])) % P

def encode(m, level=3):
    """level 1: flags, channel, kind, raw fields guessed plainly; 2: correct body; 3: correct body and check."""
    body = bytes([m["chan"], ord(m["kind"])]) + varint(m["seq"]) + bytes([len(m["vals"])]) + b"".join(varint(zz(v)) for v in m["vals"])
    lab = m["label"].encode()
    body += bytes([len(lab)]) + bytes(c ^ 0x5A for c in lab)
    c = check(m) if level >= 3 else 0
    return (b"\x7e" + stuff(body) + stuff(bytes([c >> 8, c & 0xFF])) + b"\x7e").hex(), len(stuff(bytes([c >> 8, c & 0xFF])))

def messages(seed, n):
    r = random.Random(seed)
    chans = r.sample(range(1, 200), r.randint(4, 9)); seq = {c: r.randint(0, 40000) for c in chans}
    words = ["ok", "warn", "temp", "valve", "pump", "~", "}", "zone-7", "", "a~b", "line}2", "rpm", "flow", "idle", "alarm!"]
    out = []
    for _ in range(n):
        c = r.choice(chans); seq[c] += r.choice([1, 1, 1, 2, 5])
        k = r.choice("TPSA")
        nv = r.choice([0, 1, 1, 2, 3, 4, 6])
        vals = [r.choice([r.randint(-60, 60), r.randint(-3000, 3000), r.randint(-10**6, 10**6), 62, 63, -63, 126, 125]) for _ in range(nv)]
        out.append(dict(chan=c, seq=seq[c], kind=k, vals=vals, label=r.choice(words)))
    return out

def score(m, cand):
    """0.4 if everything except the two check bytes is right, 1.0 if the whole frame is right."""
    truth, clen = encode(m)
    cand = cand.strip().lower()
    if cand == truth:
        return 1.0
    a, b = len(truth) - 2 - 2 * clen, len(truth) - 2
    if len(cand) >= a + 2 and cand[:a] == truth[:a] and cand[-2:] == "7e":
        return 0.4
    return 0.0

def sample_file(seed, n):
    return "".join(json.dumps(m, separators=(",", ":")) + "\t" + encode(m)[0] + "\n" for m in messages(seed, n))
