"""Helpers for hidden evaluators: copy the submitted repo, build it, run it on instances inside the jail."""
import json, shutil, tempfile, pathlib, subprocess, time, os
from . import jail

class Submission:
    def __init__(self, repo):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="eval_"))
        self.repo = self.tmp / "repo"
        shutil.copytree(repo, self.repo, ignore=shutil.ignore_patterns(".git"), symlinks=True)      # symlinks as links: a dangling one left by an agent must not abort the evaluation
        self.inst = self.tmp / "inst"; self.inst.mkdir()
        self.build_log = ""
        if (self.repo / "build.sh").exists():
            self.build_log = jail.run(self.repo, "bash build.sh 2>&1 | tail -c 1500", timeout=300, cap=300)
    def run(self, stdin_text, timeout, entry="run.sh"):
        """Returns (stdout or None, seconds). stderr is dropped."""
        if not (self.repo / entry).exists():
            return None, 0.0
        f = self.inst / "in.txt"; f.write_text(stdin_text)
        t = time.time()
        out = jail.run(self.repo, f"bash {entry} < /inst/in.txt 2>/dev/null", timeout=timeout, max_out=4_000_000, extra_ro=[(self.inst, "/inst")])
        dt = time.time() - t
        if out.rstrip().endswith("s]") and "[killed: timeout" in out[-60:]:
            return None, dt
        if "[exit code" in out[-30:]:
            out = out[: out.rfind("\n[exit code")]
        return out, dt
    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
