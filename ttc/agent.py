"""Generic tool-using agent loop (bash / write_file / done + pluggable extra tools)."""
import json, time, threading, pathlib, os
from .llm import Session
from . import jail

def fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required}}}

BASH = fn("bash", "Run a bash command in the repository root (/work). No network. Each call is a fresh shell; "
          "background processes are killed when the call returns. HARD LIMIT: 60 seconds of wall-clock per call (the command is killed after that), "
          "so split long computations into resumable chunks that save their state to files. Output is truncated to ~6000 chars.",
          {"command": {"type": "string"}, "timeout_s": {"type": "integer", "description": "default 60, max 60"}}, ["command"])
WRITE = fn("write_file", "Create or overwrite a file (path relative to the repository root).",
           {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"])
DONE = fn("done", "Call once when your work is finished and committed. Ends your session.",
          {"summary": {"type": "string", "description": "what you did, key results, anything unfinished"}}, ["summary"])

class Ctx:
    """Shared state of one benchmark run."""
    def __init__(self, workdir, meter, model, effort, logdir, deadline, task_text):
        self.workdir, self.meter, self.model, self.effort = pathlib.Path(workdir), meter, model, effort
        self.logdir, self.deadline, self.task_text = pathlib.Path(logdir), deadline, task_text
        self.events, self.lock = [], threading.Lock()
        self.agent_count = 0
        self.t0 = time.time()
    snap_every = 0          # >0: snapshot the working tree every N turns of an agent and when it ends (exact sampling)
    def snapshot(self, label, agent, turns):
        """Record the working tree as a git commit under refs/snaps/<label> without touching the agent's branch or index."""
        import subprocess, os
        env = dict(os.environ, GIT_INDEX_FILE=str(self.logdir / "snap.index"), GIT_AUTHOR_NAME="harness", GIT_AUTHOR_EMAIL="h@h", GIT_COMMITTER_NAME="harness", GIT_COMMITTER_EMAIL="h@h")
        g = lambda *a: subprocess.run(["git", "-c", "safe.directory=*", "-C", str(self.workdir), *a], env=env, capture_output=True, text=True, timeout=120).stdout.strip()
        try:
          with self.lock:
            g("read-tree", "--empty"); g("add", "-A"); tree = g("write-tree")
            commit = g("commit-tree", tree, "-m", label)
            if commit:
                g("update-ref", f"refs/snaps/{label}", commit)
          if commit:
                self.event(kind="snap", label=label, agent=agent, turns=turns, tree=tree[:12])
        except Exception as e:
            self.event(kind="snap_error", label=label, error=str(e)[:200])
    def event(self, **kw):
        kw["ts"] = time.time()
        with self.lock:
            self.events.append(kw)
            with open(self.logdir / "events.jsonl", "a") as f:
                f.write(json.dumps(kw) + "\n")

class Agent:
    def __init__(self, ctx, name, system, max_turns=50, extra_tools=None, base_tools=("bash", "write_file"),
                 pre_turn=None, model=None, effort=None):
        self.ctx, self.name, self.max_turns = ctx, name, max_turns
        self.sess = Session(model or ctx.model, effort or ctx.effort, ctx.meter, role=name)
        self.extra = extra_tools or {}          # name -> (schema, callable(args, agent) -> str)
        self.tools = [t for t in (BASH, WRITE) if t["function"]["name"] in base_tools] + [v[0] for v in self.extra.values()] + [DONE]
        self.msgs = [{"role": "system", "content": system}]
        self.pre_turn = pre_turn                # callable() -> str|None, text appended to the latest tool result
        self.turns, self.summary, self.stop_reason = 0, None, None
        with ctx.lock:
            ctx.agent_count += 1
        self.log = open(ctx.logdir / f"agent_{name}.jsonl", "a")
        # checkpointing (budget-free arms): the conversation is saved after every turn, so a run interrupted by a machine
        # restart continues at the turn it had reached. loop_results holds the loop() calls that had already returned.
        self.loops_started, self.loop_results, self._calls, self._idle = 0, [], 0, 0
        self.ckpt = ctx.logdir / f"ckpt_{name}.json"
        if getattr(ctx, "resume", False) and self.ckpt.exists():
            d = json.loads(self.ckpt.read_text())
            self.msgs, self.turns, self.max_turns, self._idle = d["msgs"], d["turns"], d["max_turns"], d["idle"]
            self.loops_started, self.loop_results = d["loops_started"], d["loop_results"]
            self.sess.sid, self.sess.prev_total, self.sess.last_prompt_tokens = d["sid"], d["prev_total"], d["last_prompt_tokens"]
            if self.loop_results:
                self.stop_reason, self.summary = self.loop_results[-1]["stop"], self.loop_results[-1]["summary"]

    def _save(self):
        if not getattr(self.ctx, "checkpoint", False):
            return
        d = dict(msgs=self.msgs, turns=self.turns, max_turns=self.max_turns, idle=self._idle, loops_started=self.loops_started, loop_results=self.loop_results,
                 sid=self.sess.sid, prev_total=self.sess.prev_total, last_prompt_tokens=self.sess.last_prompt_tokens, ts=time.time())
        tmp = self.ckpt.with_suffix(".tmp"); tmp.write_text(json.dumps(d)); os.replace(tmp, self.ckpt)

    def _log(self, m):
        self.log.write(json.dumps(m) + "\n"); self.log.flush()

    def _tool(self, name, args):
        ctx = self.ctx
        if name == "bash" and "bash" in [t["function"]["name"] for t in self.tools]:
            t0 = time.time()
            out = jail.run(ctx.workdir, str(args.get("command", "")), timeout=args.get("timeout_s") or 60, author=self.name)
            ctx.event(kind="bash", agent=self.name, cmd=str(args.get("command", ""))[:2000], dur=round(time.time() - t0, 2), timed_out="[killed: timeout" in out[-60:])
            return out
        if name == "write_file" and "write_file" in [t["function"]["name"] for t in self.tools]:
            rel = str(args.get("path", "")).lstrip("/")
            if rel.startswith("work/"):
                rel = rel[5:]
            p = (ctx.workdir / rel).resolve()
            if not str(p).startswith(str(ctx.workdir.resolve()) + "/"):
                return "error: path escapes repository"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(args.get("content", "")))
            ctx.event(kind="write", agent=self.name, path=rel, n=len(str(args.get("content", ""))))
            return f"wrote {rel} ({len(str(args.get('content', '')))} chars)"
        if name in self.extra:
            return self.extra[name][1](args, self)
        return f"error: unknown tool {name}"

    def _compact(self):
        if self.sess.last_prompt_tokens < 110_000:
            return
        first = None
        for i, m in enumerate(self.msgs[2:-14], 2):
            if m["role"] == "tool" and len(m["content"]) > 300:
                m["content"] = m["content"][:200] + "\n[older output elided by harness]"; first = i if first is None else first
            if m["role"] == "assistant" and m.pop("reasoning_content", None) is not None:
                first = i if first is None else first
        if first is not None:      # a prefix cache survives up to the first rewritten message
            size = lambda ms: sum(len(json.dumps(m)) for m in ms)
            self.sess.prev_total = int(self.sess.last_prompt_tokens * size(self.msgs[:first]) / max(1, size(self.msgs)))

    def loop(self, prompt):
        idx = self._calls; self._calls += 1
        if idx < len(self.loop_results):         # resumed run: this call had already returned before the interruption
            r = self.loop_results[idx]; self.stop_reason, self.summary = r["stop"], r["summary"]
            if not self.log.closed:
                self.log.close()
            return r["out"]
        if self.log.closed:                      # a later loop() call on the same agent (continue / next round)
            self.log = open(self.ctx.logdir / f"agent_{self.name}.jsonl", "a")
        if idx < self.loops_started:             # resumed run: this call was in progress; go on from the last completed turn
            self.stop_reason = None
            self.ctx.event(kind="agent_resume", agent=self.name, turns=self.turns)
            self._log({"role": "harness", "content": f"[resumed after an interruption at turn {self.turns}]"})
        else:
            self.msgs.append({"role": "user", "content": prompt})
            self.loops_started += 1; self._idle = 0
            if len(self.msgs) == 2:
                self._log(self.msgs[0]); self._log(self.msgs[1])
            else:
                self._log(self.msgs[-1])
            self._save()
        while True:
            if self.turns >= self.max_turns:
                self.stop_reason = "max_turns"; break
            pool = getattr(self.ctx, "pool", None)      # optional run-wide turn pool shared by all agents (equal-total-turn designs)
            if pool is not None:
                with self.ctx.lock:
                    ok = pool["left"] > (0 if self.name == pool.get("lead") else pool.get("reserve", 0))
                    if ok:
                        pool["left"] -= 1
                if not ok:
                    self.stop_reason = "max_turns:pool"; break
            if time.time() > self.ctx.deadline:
                self.stop_reason = "deadline"; break
            self._compact()
            try:
                msg = self.sess.chat(self.msgs, tools=self.tools)
            except Exception as e:
                self.stop_reason = f"llm_error: {str(e)[:200]}"; break
            self.turns += 1
            self.msgs.append(msg); self._log(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                self._idle += 1
                if self._idle >= 2:
                    self.stop_reason = "no_tool_calls"; self.summary = msg.get("content"); break
                self.msgs.append({"role": "user", "content": "[harness] Continue using the tools; when the work is finished and committed, call the done tool."})
                self._save()
                continue
            self._idle = 0
            parsed = []
            for tc in calls:
                try:
                    a = json.loads(tc["function"]["arguments"] or "{}")
                    if not isinstance(a, dict):
                        raise ValueError("arguments must be an object")
                except Exception as e:
                    a = {"__error__": f"error: could not parse tool arguments as JSON ({e})"}
                parsed.append((tc, a))
            results = [None] * len(parsed)
            def work(i):
                tc, a = parsed[i]
                n = tc["function"]["name"]
                try:
                    results[i] = a["__error__"] if "__error__" in a else ("__done__" if n == "done" else self._tool(n, a))
                except Exception as e:
                    results[i] = f"error: tool crashed: {type(e).__name__}: {e}"
            par = [i for i, (tc, _) in enumerate(parsed) if tc["function"]["name"] in ("delegate",)]
            ths = [threading.Thread(target=work, args=(i,)) for i in par]
            [t.start() for t in ths]
            for i in range(len(parsed)):
                if i not in par:
                    work(i)
            [t.join() for t in ths]
            finished = False
            for (tc, a), r in zip(parsed, results):
                if r == "__done__":
                    finished, self.summary, r = True, str(a.get("summary", "")), "ok"
                self.msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": str(r)})
            if finished:
                self.stop_reason = "done"; self._log(self.msgs[-1]); break
            note = []
            left = self.max_turns - self.turns
            if left in (10, 4, 1) and (self.max_turns < 300 or getattr(self.ctx, "force_countdown", False)) and not getattr(self, "quiet", False) and not getattr(self.ctx, "no_countdown", False):
                note.append(f"[harness] You have {left} turn(s) left. Make sure the deliverable works, commit, then call done.")
            be = getattr(self.ctx, "budget_every", 0)      # stated-budget runs: remind the agent of its remaining budget at regular intervals
            pl = getattr(self.ctx, "pool", None)
            if be and pl is not None and self.name == pl.get("lead"):          # the lead of a shared pool sees the pool, every turn
                note.append(f"[shared budget: {pl['left']} turns left for you and all subagents together]")
            elif be and left > 10 and left % be == 0 and not getattr(self, "quiet", False):
                note.append(f"[harness] Budget check: {left} of your {self.max_turns} turns are left.")
            if self.ctx.deadline - time.time() < 150:
                note.append("[harness] Time is almost up: commit now and call done.")
            if self.pre_turn:
                extra = self.pre_turn()
                if extra:
                    note.append(extra)
            if note:
                self.msgs[-1]["content"] += "\n\n" + "\n".join(note)
            for m in self.msgs[-len(parsed):]:
                self._log(m)
            self._save()
            if self.ctx.snap_every and self.turns % self.ctx.snap_every == 0:
                self.ctx.snapshot(f"{self.name}_t{self.turns:03d}", self.name, self.turns)
        if self.ctx.snap_every:
            self.ctx.snapshot(f"{self.name}_end", self.name, self.turns)
        self.ctx.event(kind="agent_end", agent=self.name, turns=self.turns, stop=self.stop_reason)
        self.log.close()
        out = self.summary or f"[agent stopped: {self.stop_reason}; no summary]"
        self.loop_results.append(dict(stop=self.stop_reason, summary=self.summary, out=out, turns=self.turns)); self._save()
        return out
