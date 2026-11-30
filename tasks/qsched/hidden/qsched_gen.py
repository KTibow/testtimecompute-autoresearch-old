"""Hidden generator and reference scheduler for the qsched task. python3 qsched_gen.py <seed> <n> > full log."""
import random, sys, heapq

W = [3, 1, 4, 2, 6]            # planted: weight of flow <letter><id> is W[id % 5]
SMALL = 80                      # planted: packets of at most 80 bytes are served with strict priority and logged with tag=0

def arrivals(seed, n):
    r = random.Random(seed)
    rate = r.choice([800, 1000, 1250, 1600, 2000])          # bytes per millisecond
    nf = r.randint(10, 22)
    flows = [f"{r.choice('vdb')}{i}" for i in r.sample(range(1, 400), nf)]
    mean_size = 760
    lam = rate / mean_size / 1000.0                          # packets per microsecond at utilisation 1
    t, out = r.randint(0, 10**6), []
    pop = [r.choice([1, 1, 2, 3, 5, 8]) for _ in flows]
    while len(out) < n:
        util = r.choice([0.3, 0.5, 0.7, 0.9, 1.1, 1.5])           # load regime for the next burst
        for _ in range(r.randint(30, 150)):
            t += int(r.expovariate(lam * util)) + 1
            f = r.choices(flows, pop)[0]
            size = r.choice([40, 64, 80]) if r.random() < 0.12 else r.choice([200, 256, 512, 576, 1000, 1200, 1500]) if r.random() < 0.6 else r.randint(81, 1500)
            out.append((t, f, size))
    return rate, out[:n]

def schedule(rate, arr, weights=True, prio=True, fifo=False):
    """Self-clocked fair queueing, non-preemptive. Returns per packet (start_us, tag)."""
    n = len(arr); res = [None] * n
    last = {}; v = 0; free = 0; q = []; i = 0
    def push(k):
        t, f, size = arr[k]
        if fifo:
            heapq.heappush(q, (0, k, k)); return
        if prio and size <= SMALL:
            heapq.heappush(q, (-1, k, k)); return
        w = W[int(f[1:]) % 5] if weights else 1
        tag = max(v, last.get(f, 0)) + size * 12 // w
        last[f] = tag
        heapq.heappush(q, (tag, k, k))
    while i < n or q:
        if not q:
            free = max(free, arr[i][0])
        while i < n and arr[i][0] <= free:
            push(i); i += 1
        tag, _, k = heapq.heappop(q)
        start = max(free, arr[k][0])
        res[k] = (start, max(tag, 0))
        if tag > 0:
            v = tag
        free = start + -(-arr[k][2] * 1000 // rate)
        # packets that arrive while k is in service see v = tag of k
        while i < n and arr[i][0] < free:
            push(i); i += 1
    return res

def full_log(seed, n):
    rate, arr = arrivals(seed, n)
    res = schedule(rate, arr)
    order = sorted(range(n), key=lambda k: res[k][0])
    lines = [f"# rate={rate}"] + [f"dep={res[k][0]} flow={arr[k][1]} size={arr[k][2]} arr={arr[k][0]} tag={res[k][1]}" for k in order]
    return "\n".join(lines) + "\n"

def split(text):
    """full log -> (input text for predict.sh, list of true departure times in input order)"""
    L = text.splitlines(); rows = []
    for l in L[1:]:
        d = dict(x.split("=") for x in l.split())
        rows.append((int(d["arr"]), d["flow"], int(d["size"]), int(d["dep"])))
    rows.sort(key=lambda r: (r[0], r[3]))
    return L[0] + "\n" + "".join(f"arr={a} flow={f} size={s}\n" for a, f, s, _ in rows), [d for *_, d in rows]

if __name__ == "__main__":
    sys.stdout.write(full_log(int(sys.argv[1]), int(sys.argv[2])))
