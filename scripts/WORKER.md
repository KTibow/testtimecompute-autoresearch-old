# Worker instructions (for compute-worker sessions)

You are a compute worker for a benchmark. Your prompt gives you a shard number N, an API key, the number of parallel runs P (default 6) and optionally extra environment settings to put in front of the command. Do exactly the
following and nothing else. Do not modify source files. Never print, echo or commit the key.
If the prompt gives the key as `proxy-injected`, use that literal word: the environment's network proxy adds the real key to requests.

1. Start the worker detached from the repository root (it runs for a few hours and commits results under results/raw):

       git checkout -B claude/ttc-gN        # required: pushes only succeed from a local branch with this name
       echo runs_worker.out >> .git/info/exclude
       INFERHUB_KEY=<key> nohup setsid bash scripts/worker.sh shards/gN.txt P claude/ttc-gN > runs_worker.out 2>&1 &

   If `runs_worker.out` shows an immediate error, report it and stop.

2. Wait by running this single blocking command as a background task with the maximum timeout (7200000 ms), and wait
   for its completion notification:

       bash scripts/wait_and_push.sh claude/ttc-gN

   It pushes results every few minutes. When it prints "STILL RUNNING", run exactly the same command again. Repeat
   until it prints "WORKER DONE". Do not poll in any other way and keep your messages to one short line.

3. If a hook asks you to commit files while the worker runs, the only thing to commit is `results/raw`
   (`git add results/raw; git commit -m results; git push origin HEAD:claude/ttc-gN`).

   If your machine is restarted (your background task disappears, or you are told the session resumed), do not start
   the worker by hand: run the same wait command again. It restarts the worker itself if needed, and unfinished runs
   continue from where they were.

4. After "WORKER DONE", reply with the last two lines it printed and stop.
