#!/bin/bash
# Block until the detached worker finishes (or ~110 minutes pass), pushing committed results every 4 minutes.
# usage: scripts/wait_and_push.sh <branch>
cd "$(dirname "$0")/.."
[ "$(git branch --show-current)" = "$1" ] || git checkout -q -B "$1"   # pushes only succeed from a local branch with this name
# the machine was restarted under the worker: start it again as it was; budget-free runs continue from their checkpoints
if ! grep -q "FINISHED" runs_worker.out 2>/dev/null && ! pgrep -f scripts/worker.sh >/dev/null && [ -f runs/worker.cmd ]; then
  echo "[wait] worker not running and not finished: restarting it" | tee -a runs_worker.out; bash runs/worker.cmd; sleep 20
fi
for k in $(seq 1 27); do
  if grep -q "FINISHED" runs_worker.out 2>/dev/null || ! pgrep -f scripts/worker.sh >/dev/null; then break; fi
  sleep 240
  git push -q origin "HEAD:$1" 2>>runs_push_errors.log
done
git add results/raw 2>/dev/null; git commit -qm "results" 2>/dev/null; git push -q origin "HEAD:$1" 2>/dev/null
if grep -q "FINISHED" runs_worker.out 2>/dev/null || ! pgrep -f scripts/worker.sh >/dev/null; then echo "WORKER DONE"; else echo "STILL RUNNING - run this command again"; fi
tail -2 runs_worker.out
