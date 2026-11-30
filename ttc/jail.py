"""bubblewrap jail: no network, read-only system, only the run's workdir is writable (at /work)."""
import subprocess, threading, os, signal, queue

CORES = queue.Queue()
for _c in range(os.cpu_count() or 4):
    CORES.put(_c)

def run(workdir, cmd, timeout=120, max_out=6000, mem_kb=5_000_000, extra_ro=(), readonly=False, author="agent", extra_rw=(), cap=60):
    """Run `cmd` (bash) inside the jail, pinned to one core. Returns text (stdout+stderr, truncated)."""
    timeout = max(1, min(int(timeout or 60), cap))
    core = CORES.get()
    try:
        args = ["taskset", "-c", str(core), "bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
                "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib",
                "--ro-bind", "/lib64", "/lib64", "--ro-bind", "/etc", "/etc", "--ro-bind", "/opt", "/opt",
                "--ro-bind", "/root/.cargo", "/root/.cargo", "--ro-bind", "/root/.rustup", "/root/.rustup",
                "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind" if readonly else "--bind", str(workdir), "/work", "--chdir", "/work"]
        for src, dst in extra_ro:
            args += ["--ro-bind", str(src), dst]
        for src, dst in extra_rw:
            args += ["--bind", str(src), dst]
        env = {"HOME": "/tmp", "PATH": "/usr/local/bin:/usr/bin:/bin:/opt/node22/bin:/usr/local/go/bin:/root/.cargo/bin",
               "GIT_AUTHOR_NAME": author, "GIT_AUTHOR_EMAIL": "agent@jail", "GIT_COMMITTER_NAME": author,
               "GIT_COMMITTER_EMAIL": "agent@jail", "PYTHONUNBUFFERED": "1", "LANG": "C.UTF-8",
               "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "RUSTUP_HOME": "/root/.rustup", "CARGO_HOME": "/tmp/cargo",
               "GOCACHE": "/tmp/gocache", "GOFLAGS": "-mod=mod", "TERM": "dumb"}
        for k, v in env.items():
            args += ["--setenv", k, v]
        args += ["bash", "-c", f"ulimit -v {mem_kb}; ulimit -f 2000000; " + cmd]
        p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            out, _ = p.communicate(timeout=timeout)
            tail = "" if p.returncode == 0 else f"\n[exit code {p.returncode}]"
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = p.communicate()
            tail = f"\n[killed: timeout after {timeout}s]"
        text = out.decode("utf8", "replace")
        if len(text) > max_out:
            text = text[: max_out // 2] + f"\n...[{len(text) - max_out} chars truncated]...\n" + text[-max_out // 2:]
        return (text + tail) or "[no output]"
    finally:
        CORES.put(core)

def git_init(workdir):
    return run(workdir, "git init -q -b main . 2>&1; git config gc.auto 0; git add -A; git commit -qm 'task scaffold' 2>&1 | tail -1")

def popen(workdir, cmd, core=None, mem_kb=3_000_000, readonly=True):
    """Start a long-lived jailed process with pipes (for arena referees). Caller must kill()."""
    args = (["taskset", "-c", str(core)] if core is not None else []) + [
        "bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
        "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
        "--ro-bind", "/etc", "/etc", "--ro-bind", "/opt", "/opt", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--ro-bind" if readonly else "--bind", str(workdir), "/work", "--chdir", "/work",
        "--setenv", "HOME", "/tmp", "--setenv", "PATH", "/usr/local/bin:/usr/bin:/bin:/opt/node22/bin:/usr/local/go/bin",
        "--setenv", "PYTHONUNBUFFERED", "1", "--setenv", "OMP_NUM_THREADS", "1", "--setenv", "OPENBLAS_NUM_THREADS", "1",
        "bash", "-c", f"ulimit -v {mem_kb}; exec " + cmd]
    return subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)

def kill(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        p.wait(timeout=5)
    except Exception:
        pass
