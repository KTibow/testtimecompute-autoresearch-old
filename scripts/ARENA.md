# Arena ranking worker instructions

You rank game-playing bots for a benchmark. Your prompt gives you a branch name and a game name. Do exactly this and nothing else;
do not modify source files.

1. Run this single command from the repository root as a background task with the maximum timeout (7200000 ms) and
   wait for its completion notification (it takes 1-2 hours; if the task times out, run the same command again; do not poll):

       bash scripts/arena_worker.sh <branch> 12 <game>

   It switches to your branch, plays a tournament between all submitted bots for one game (each bot plays 12 games
   against random opponents, both sides), fits Elo ratings, and pushes results/arena_<game>.json to your branch.

2. When it prints "ARENA DONE", reply with the top-14 table it printed and stop. If a hook asks you to commit
   files, commit only `results/arena_*.json` and `arena_*.log` and push to your branch.

If your prompt also gives a shard such as `3/8`, put `ARENA_SHARD=3/8` in front of the command
(`ARENA_SHARD=3/8 bash scripts/arena_worker.sh <branch> 12 <game>`): the tournament is split over machines and you
play only your share of the games. It then prints "shard done" before "ARENA DONE"; reply with that line and stop.
