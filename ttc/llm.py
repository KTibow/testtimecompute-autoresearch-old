"""Thin InferHub chat client: pinned routes, strict reasoning tiers, streaming, full token ledger."""
import os, json, time, random, threading, urllib.request, urllib.error, uuid, pathlib
from .config import MODELS, CACHE_READ_RATIO, key

URL = "https://api.inferhub.dev/v1/chat/completions"

ERRORS = []
ERRLOG = os.environ.get('TTC_ERRLOG', '/home/user/testtimecompute-autoresearch/runs/llm_errors.jsonl')

class Meter:
    """Accumulates every LLM call of one run. Thread-safe."""
    def __init__(self, path=None):
        self.calls, self.lock, self.path = [], threading.Lock(), path
    def load(self):
        """Resumed run: take over the ledger written before the interruption."""
        if self.path and os.path.exists(self.path):
            self.calls = [json.loads(l) for l in open(self.path) if l.strip()]
    def add(self, rec):
        with self.lock:
            self.calls.append(rec)
            if self.path:
                with open(self.path, "a") as f:
                    f.write(json.dumps(rec) + "\n")
    def totals(self):
        with self.lock:
            return summarize(self.calls)

def summarize(calls):
    t = dict(calls=len(calls), prompt_tokens=0, completion_tokens=0, reasoning_tokens=0, cached_est=0,
             cost_discounted=0.0, cost_official=0.0, cost_official_nocache=0.0, llm_seconds=0.0)
    for c in calls:
        for k in t:
            if k != "calls":
                t[k] += c.get(k, 0)
    return t

# Process-wide pacing: the InferHub account allows 1000 requests per minute across everything that uses it, and failed
# requests count too. Every worker process keeps itself under TTC_RPM so that many workers together stay below the limit.
_RPM = float(os.environ.get("TTC_RPM") or "20")
# Optional ramp, for workers launched while older ones are still using the account: TTC_RPM_RAMP="45:12,150:24" raises the
# rate to 12 requests/min 45 minutes after this process started and to 24 after 150 minutes.
_RAMP = sorted((float(a), float(b)) for a, b in (x.split(":") for x in (os.environ.get("TTC_RPM_RAMP") or "").split(",") if x.strip()))
_T0 = float(os.environ.get("TTC_T0") or time.time())      # a restarted worker keeps its place on the ramp
def _rpm():
    r, age = _RPM, (time.time() - _T0) / 60
    for after, rate in _RAMP:
        if age >= after:
            r = rate
    return r
_gate_lock, _gate_next = threading.Lock(), [0.0]
def _gate():
    with _gate_lock:
        now = time.time(); t = max(now, _gate_next[0]); _gate_next[0] = t + 60.0 / _rpm()
    if t > now:
        time.sleep(t - now)

# Spend cap: TTC_USD_PER_HOUR is this process's share of the hourly cap on ACTUAL charges (the `cost` the API reports per
# call). A rolling 60-minute window of charges is kept, shared through a file with any other process of the same worker and
# kept across a worker restart. When the window (plus an allowance for calls in flight) reaches the share, new calls wait.
_USD_H = float(os.environ.get("TTC_USD_PER_HOUR") or 0)
_SPEND_FILE = os.environ.get("TTC_SPEND_FILE") or str(pathlib.Path(__file__).resolve().parents[1] / "runs" / "spend_window.jsonl")
_spend_lock, _spend, _inflight, _spend_read = threading.Lock(), [], [0], [0.0]
def _spend_reload(now):
    try:
        rows = [json.loads(l) for l in open(_SPEND_FILE) if l.strip()]
        _spend[:] = [r for r in rows if now - r[0] < 3600]
    except FileNotFoundError:
        if not _spend_read[0] and now - _T0 > 300:      # restarted worker with no record of the last hour: assume the share was used
            _spend[:] = [[now, _USD_H]]
    except Exception:
        pass
    _spend_read[0] = now
def _spend_gate():
    """Block until this process may spend again. Returns the seconds waited."""
    if not _USD_H:
        with _spend_lock:
            _inflight[0] += 1
        return 0.0
    waited, told = 0.0, False
    while True:
        with _spend_lock:
            now = time.time()
            if now - _spend_read[0] > 20:
                _spend_reload(now)
            _spend[:] = [r for r in _spend if now - r[0] < 3600]
            used = sum(r[1] for r in _spend); per_call = max(used / len(_spend), 0.0001) if _spend else 0.0005
            if used + _inflight[0] * per_call < _USD_H:
                _inflight[0] += 1; return waited
            w = min(60.0, max(5.0, (_spend[0][0] + 3600 - now) if _spend else 5.0))
        if not told:
            print(f"[spend] hourly share of ${_USD_H:.3f} reached (${used:.4f} in the last 60 min, {_inflight[0]} calls in flight); waiting", flush=True); told = True
        time.sleep(w); waited += w
def _spend_done(cost=None):
    """Record one request: its API-reported charge, or, for a failed request (cost None), a conservative default, since a
    failed or interrupted request may still be charged. Every request is written to the worker's charge record, cap or no cap."""
    with _spend_lock:
        _inflight[0] = max(0, _inflight[0] - 1)
        failed = cost is None
        if failed:
            recent = [r[1] for r in _spend[-50:] if len(r) < 3 or not r[2]]
            cost = max(0.0004, max(recent) if recent else 0.0)
        row = [time.time(), float(cost or 0), int(failed)]; _spend.append(row)
        try:
            os.makedirs(os.path.dirname(_SPEND_FILE), exist_ok=True)
            with open(_SPEND_FILE, "a") as f:
                f.write(json.dumps(row) + "\n")
        except Exception:
            pass

class Session:
    """One conversation thread: keeps a session id for cache affinity and estimates the cacheable prefix."""
    def __init__(self, model, effort, meter, role="main"):
        assert model in MODELS, model
        self.model, self.effort, self.meter, self.role = model, effort, meter, role
        self.sid = uuid.uuid4().hex
        self.prev_total = 0  # prompt+completion tokens of previous call == ideal cached prefix of the next
        self.last_prompt_tokens = 0

    def chat(self, messages, tools=None, max_tokens=32000, timeout=900):
        cfg = MODELS[self.model]
        body = {"model": None, "messages": messages, "max_tokens": max_tokens, "stream": True,
                "stream_options": {"include_usage": True}}
        if tools:
            body["tools"] = tools
        if self.effort:
            body["reasoning_effort"] = self.effort
        last_err = None
        t0 = time.time()
        ri, routes = 0, cfg["routes"]
        attempt, rl_wait = -1, 0.0
        while attempt < 39:
            attempt += 1
            route = routes[ri % len(routes)]
            body["model"] = route
            _tg = time.time(); _spend_gate(); _gate(); gate_s = locals().get("gate_s", 0.0) + time.time() - _tg
            try:
                _ts = time.time()
                try:
                    msg, usage, served = _stream(body, self.sid, timeout)
                except Exception:
                    _spend_done(); raise
                _spend_done(usage.get("cost", 0) or 0)
                stream_s = time.time() - _ts
                if not msg.get("content") and not msg.get("tool_calls"):
                    empties = locals().get("empties", 0) + 1
                    if empties < 3:
                        raise RuntimeError("empty completion")
                break
            except Exception as e:  # noqa
                last_err = f"{type(e).__name__}: {str(e)[:300]}"
                ERRORS.append((time.time(), route, last_err))
                try:
                    with open(ERRLOG, "a") as f:
                        f.write(json.dumps([time.time(), route, self.role, last_err[:200]]) + "\n")
                except Exception:
                    pass
                if os.environ.get("TTC_DEBUG"):
                    print("[llm]", route, last_err[:200], flush=True)
                if "unsupported_reasoning_effort" in last_err and ri == 0:
                    raise
                ri += 1  # rotate to the next same-model route, backing off (retries count against the shared account rpm limit)
                if "requests per minute" in last_err:      # the account-wide limit: wait it out (up to 45 minutes in total) without using up attempts
                    w = 30 + 45 * random.random(); time.sleep(w); rl_wait += w
                    if rl_wait < 2700:
                        attempt -= 1; ri -= 1
                else:
                    time.sleep(min(40, 2 + 1.5 * ri) * (0.6 + 0.8 * random.random()))
        else:
            raise RuntimeError(f"LLM failed after retries: {last_err}")
        pin, pout = cfg["official"]
        pt, ct = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        det = usage.get("completion_tokens_details") or {}
        cached_est = min(self.prev_total, pt)
        rec = dict(ts=time.time(), role=self.role, model=self.model, effort=self.effort, route=served or route,
                   prompt_tokens=pt, completion_tokens=ct, reasoning_tokens=det.get("reasoning_tokens", 0) or 0,
                   cached_reported=(usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0,
                   cached_est=cached_est, cost_discounted=usage.get("cost", 0) or 0,
                   cost_official=((pt - cached_est) * pin + cached_est * pin * CACHE_READ_RATIO + ct * pout) / 1e6,
                   cost_official_nocache=(pt * pin + ct * pout) / 1e6,
                   llm_seconds=time.time() - t0, attempts=attempt + 1,
                   gate_seconds=gate_s, model_seconds=stream_s)      # pacing wait, and the successful model call alone (for critical-path time)
        self.prev_total, self.last_prompt_tokens = pt + ct, pt
        self.meter.add(rec)
        return msg

def _stream(body, sid, timeout):
    req = urllib.request.Request(URL, json.dumps(body).encode(), {
        "Authorization": "Bearer " + key(), "Content-Type": "application/json",
        "X-Session-Id": sid, "X-InferHub-Reasoning-Mode": "strict", "X-InferHub-Sticky-Wait": "5"})
    content, reasoning, tcs, usage, served = [], [], {}, {}, None
    deadline = time.time() + timeout
    try:
        resp = urllib.request.urlopen(req, timeout=100)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read()[:300].decode('utf8', 'replace')}")
    with resp:
        served = resp.headers.get("X-Inferhub-Model")
        for raw in resp:
            if time.time() > deadline:
                raise TimeoutError("stream deadline")
            line = raw.decode("utf8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                ch = json.loads(data)
            except Exception:
                continue
            if ch.get("error"):
                raise RuntimeError("stream error: " + json.dumps(ch["error"])[:300])
            if ch.get("usage"):
                usage = ch["usage"]
            for c in ch.get("choices") or []:
                d = c.get("delta") or {}
                if d.get("content"):
                    content.append(d["content"])
                r = d.get("reasoning_content") or d.get("reasoning")
                if isinstance(r, str):
                    reasoning.append(r)
                for tc in d.get("tool_calls") or []:
                    slot = tcs.setdefault(tc.get("index", 0), {"id": None, "type": "function", "function": {"name": "", "arguments": ""}})
                    if tc.get("id"):
                        slot["id"] = tc["id"]
                    f = tc.get("function") or {}
                    if f.get("name"):
                        slot["function"]["name"] += f["name"]
                    if f.get("arguments"):
                        slot["function"]["arguments"] += f["arguments"]
    if not usage:
        raise RuntimeError("no usage in stream")
    msg = {"role": "assistant", "content": "".join(content)}
    if reasoning:
        msg["reasoning_content"] = "".join(reasoning)
    if tcs:
        msg["tool_calls"] = [tcs[i] for i in sorted(tcs)]
        for i, tc in enumerate(msg["tool_calls"]):
            tc["id"] = tc["id"] or f"call_{uuid.uuid4().hex[:12]}"
    return msg, usage, served
