"""Per-context crack table for logpress across all waves (the core figure of the lottery model).
A context = one agent conversation. For arms whose contexts are independent (singles, no-talk members, isolated
attempts) a context counts as cracked if its own deliverable scores > 4 on the hidden grader. For arms whose contexts
share files or a board, only the run-level result is known for certain; the table then gives cracked runs and the
number of contexts, and counts one discovery per cracked run, a lower bound on independent discovery. (A text search
for the formula in transcripts was tried and dropped: 65521 is also Adler-32's modulus and gave false positives.)
usage: python3 scripts/crack_table.py [task=logpress]"""
import json, pathlib, re, sys, tarfile, tempfile, shutil, collections
from scipy.stats import beta
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
TASK = sys.argv[1] if len(sys.argv) > 1 else "logpress"
THR = {"logpress": 4, "framefmt": 0.7, "evchain": 0.5}[TASK]
# arm -> (budget convention, turns per context, contexts per run, independent?)
ARMS = collections.OrderedDict([
    ("open", ("hidden", 336, 1, True)), ("open-continue", ("hidden", 336, 1, True)), ("open-push", ("hidden", 336, 1, True)),
    ("plan-open", ("hidden", 336, 1, True)), ("plan-s-open", ("hidden", 336, 1, True)), ("plan-tool-open", ("hidden", 336, 1, True)),
    ("plan2-l-open", ("hidden", 336, 1, True)), ("plan2-s-open", ("hidden", 336, 1, True)), ("plan2-tool-open", ("hidden", 336, 1, True)), ("sub-avail-open", ("hidden", 336, 1, True)),
    ("single-1344", ("hidden", 1344, 1, True)), ("single-b336", ("stated", 336, 1, True)), ("single-b1344", ("stated", 1344, 1, True)), ("single-b1344-continue", ("stated", 1344, 1, True)),
    ("iso3-open", ("hidden", 112, 3, True)), ("notalk3-b112", ("stated", 112, 3, True)), ("notalk3-b448", ("stated", 448, 3, True)),
    ("notalk8-b42", ("stated", 42, 8, True)), ("notalk8", ("stated", 168, 8, True)), ("restart8-b1344-clean", ("stated", 168, 8, True)),
    ("relay", ("hidden", 14, 24, False)), ("restart8", ("hidden", 42, 8, False)), ("restart8-b", ("stated", 42, 8, False)), ("restart8-b1344", ("stated", 168, 8, False)),
    ("swarm3-open", ("hidden", 112, 3, False)), ("swarm3-notalk-open", ("hidden", 112, 3, False)), ("swarm6-open", ("hidden", 112, 6, False)),
    ("swarm3-b112", ("stated", 112, 3, False)), ("swarm8-b42", ("stated", 42, 8, False)), ("swarm3-b448", ("stated", 448, 3, False)), ("swarm6-b224", ("stated", 224, 6, False)), ("swarm8-b168", ("stated", 168, 8, False)),
    ("islands3", ("hidden", 112, 3, False)), ("orch-open", ("hidden", 112, None, False)), ("orch-336", ("hidden", 56, None, False)), ("orch-b336", ("stated", 56, None, False)), ("orch-b1344", ("stated", 168, None, False)),
])
FORM = re.compile(r"65521")
COEF = re.compile(r"31\s*\*|\*\s*31|17\s*\*|\*\s*17")
def ci(k, n):
    return (beta.ppf(0.025, k, n - k + 1) if k else 0.0, beta.ppf(0.975, k + 1, n - k) if k < n else 1.0)
def members(d, r):
    """Hidden score per independent context of a run."""
    try:
        tf = tarfile.open(d / "logs.tar.gz")
        return json.loads(tf.extractfile("logs/members.json").read())["hidden"]
    except Exception:
        pass
    if (d / "repo.tar.gz").exists() and r["adapt"].startswith("iso"):
        from ttc.runner import evaluate
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="ct_"))
        try:
            tarfile.open(d / "repo.tar.gz").extractall(tmp, filter="data")
            return [evaluate(TASK, a).get("score", 0.0) for a in sorted((tmp / "repo").glob("attempt[0-9]*"))]
        except Exception:
            return None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return None
def contexts_and_discoverer(d):
    """(number of agent contexts in the run, 1 if some context's own messages state the formula with its coefficients)."""
    try:
        tf = tarfile.open(d / "logs.tar.gz")
    except Exception:
        return None, None
    n = 0; found = 0
    for mem in tf.getmembers():
        nm = mem.name.split("/")[-1]
        if not nm.startswith("agent_") or "judge" in nm or nm in ("agent_closer.jsonl", "agent_selector.jsonl"):
            continue
        n += 1
        if TASK == "logpress" and not found:
            for l in tf.extractfile(mem).read().decode("utf8", "replace").splitlines():
                if '"role": "assistant"' in l and FORM.search(l) and COEF.search(l):
                    found = 1; break
    return n, found
print(f"{'arm':24s} {'budget':7s} {'ctx turns':>9s} {'ctx/run':>7s} {'runs':>4s} {'runs cracked':>12s} {'contexts':>8s} {'ctx cracked':>11s}  per-context rate [95%]")
tot = collections.defaultdict(lambda: [0, 0])
for arm, (conv, turns, k, indep) in ARMS.items():
    runs = cr = nctx = cctx = 0
    for f in sorted((ROOT / "results" / "raw" / TASK).glob(f"deepseek-v4.1-flash__high__{arm}__s*/result.json")):
        r = json.loads(f.read_text())
        if any(str(x).startswith("llm_error") for x in r.get("stops", {})):
            continue
        if arm in ("open-continue", "open-push") and r["seed"] >= 10:
            pass                                             # the fixed "continue" runs are still one hidden 336-turn context
        runs += 1; c = r["score"] > THR; cr += c
        if indep and k == 1:
            nctx += 1; cctx += c
        elif indep:
            m = members(f.parent, r)
            if m is None:
                nctx += k; cctx += c                         # member scores unavailable: count the run's best only
            else:
                nctx += len(m); cctx += sum(x > THR for x in m)
        else:
            n, found = contexts_and_discoverer(f.parent)
            nctx += n or (k or 0); cctx += c                 # one discovery per cracked run: a lower bound
    if not runs:
        continue
    lo, hi = ci(cctx, nctx) if nctx else (0, 0)
    print(f"{arm:24s} {conv:7s} {turns:9d} {str(k or 'var'):>7s} {runs:4d} {cr:12d} {nctx:8d} {cctx:11d}  {cctx / max(nctx, 1):.3f} [{lo:.3f}, {hi:.3f}]" + ("" if indep else "  (shared files/board: one discovery per cracked run, lower bound)"))
    if indep:
        key = (conv, "< 100" if turns < 100 else ">= 100"); tot[key][0] += cctx; tot[key][1] += nctx
print()
for (conv, depth), (c, n) in sorted(tot.items()):
    lo, hi = ci(c, n); print(f"independent contexts, {conv}, {depth} turns: {c}/{n} = {c / max(n, 1):.3f} [{lo:.3f}, {hi:.3f}]")
