# Test-time compute for cheap research agents

A benchmark of ways to spend more compute on one open-ended research task: more reasoning effort, more turns,
fresh-memory restarts, Elo idea tournaments, subagents and swarms. Everything is measured against cost at official
list prices.

**Results page:** `docs/index.html` (self-contained; serve it with GitHub Pages from `/docs`).
**Raw data:** `results/raw/<task>/<model>__<effort>__<method>__s<seed>/` holds, for every run, `result.json`
(score, tokens, cost), `judge.json`, `logs.tar.gz` (every model call, every agent transcript, the swarm board) and
`repo.tar.gz` (the final git repository the agents produced, with history).

## Results (DeepSeek V4.1 Flash, high effort, all eight tasks)

Long runs are told no turn budget but are cut off at a hidden ceiling of 336 turns, which ended 15 of 17 single-session
runs; about half were still improving in their last 86 turns. These are 336-turn results, not uncapped ones. Differences are in points on a 0-100 normal-fit score, from
a least-squares fit with a term per task, with 95% intervals; 15-17 runs per method. Run-to-run spread is about 20
points, so differences under roughly 10-15 points are not detectable. Numbers: `results/effects.json`
(`python3 scripts/compare.py`).

| Comparison | Difference | 95% interval |
|---|---|---|
| One session, no budget, vs 40-turn cap (13x the cost) | +27 | +14 to +41 |
| Answer every "done" with "Continue." vs not | +7 | -7 to +20 |
| Coaching on top of "continue" | +7 | -7 to +20 |
| Fresh memory every 14 turns vs coached session (half the cost) | -36 | -50 to -23 |
| Idea tournaments (6 variants) vs keep-going sessions | -2 | -10 to +6 |
| Subagents (3 variants, 1.5x the cost) vs keep-going sessions | +4 | -5 to +13 |
| Swarm of 3 vs keep-going sessions (same cost) | -15 | -25 to -6 |
| ...the same without logpress, where no swarm of 3 delivered the scripts | -4 | -14 to +5 |
| Message board and wiki vs none, swarm of 3 | -0 | -14 to +13 |
| Swarm of 6 vs keep-going sessions (1.8x the cost) | +6 | -7 to +18 |

- With no budget stated the agent rarely stops: 2 of 17 high-effort runs (4 of 8 at low effort) said "done" before the
  ceiling, so "continue" has little to act on.
- Fresh-memory restarts never produced a working compressor on logpress in 3 of 4 runs; at an equal spend of $0.20
  the difference to one session is not detectable.
- The blind judge agrees that restarts (-33) and swarms of 3 (-24) do worse, but rates a 40-turn run the
  same as a 336-turn one (+1, -10 to +13): the gain from running longer is in the measured outcome only.
- Game ratings for the long runs come from a tournament with 6 games per bot and are noisy.

## What is in the repository

| Path | What it is |
|---|---|
| `tasks/tasks.jsonl` | The eight tasks: Wikipedia seed, deliverable contract, scoring rule, unit |
| `tasks/<id>/task.md`, `public/`, `hidden/evaluate.py` | Task statement, files the agent sees (with a local scorer), sealed evaluator |
| `tasks/seeds/` | The random Wikipedia title sample the tasks were built from (seed 20261129) |
| `ttc/llm.py` | InferHub client: pinned routes, strict reasoning tiers, streaming, per-call token ledger |
| `ttc/jail.py` | bubblewrap jail: no network, read-only system, one writable repository, 60 s per command, one core |
| `ttc/agent.py` | The agent loop (`bash`, `write_file`, `done`, pluggable tools) and exact working-tree snapshots |
| `ttc/strategies.py` | Every method, with its prompts: single, restart/relay, idea tournaments, subagents, swarms |
| `ttc/ideas.py`, `ttc/ideas2.py` | Elo idea tournament, version 1 (whole plans) and version 2 (atomic bets on decision axes) |
| `ttc/judge.py` | Blind rubric judge with code execution |
| `ttc/runner.py` | Runs (task × model × effort × method × seed) cells; `ADAPTS` lists every method and its budget |
| `scripts/worker.sh`, `WORKER.md` | Run one shard of cells on a machine, judge, pack and push results |
| `scripts/sample_runs.py` | Re-score a run along its length (every session, or every 10 turns) with cumulative cost |
| `scripts/arena_elo.py` | Tournament between all submitted game bots (and their snapshots) |
| `scripts/analyze.py`, `analyze_extra.py`, `report.py` | Regenerate `results/summary.json`, `results/cells.csv` and the page |
| `scripts/checks.py` | Judge repeatability and ladder re-scoring |

## Running it

```bash
export INFERHUB_KEY=...            # an InferHub key; routes and list prices are in ttc/config.py
apt-get install -y bubblewrap && pip install numpy scipy sympy networkx pandas
python3 -m ttc.runner --tasks heilbronn --models deepseek-v4.1-flash --efforts high --adapts single,relay,swarm3 --par 3
python3 -m ttc.judge --par 3                                   # blind judge on finished runs
python3 scripts/pack.py && python3 scripts/sample_runs.py      # pack results, sample runs along their length
python3 scripts/analyze.py && python3 scripts/analyze_extra.py && python3 scripts/report.py
```

A run needs about one CPU core per concurrently active agent. The grid here was spread over many 4-core machines
with `scripts/worker.sh`; each machine pushes its results to its own branch and `scripts/collect.sh` merges them.

## Methods (names as used in the data)

| Name | What it does |
|---|---|
| `single` | One agent, 40 turns (a cap chosen for throughput; see Known issues) |
| `open-continue`, `open-push` | `open`, but every `done` is answered with "Continue." (bare) or with a coached nudge plus the relay's advice on notes |
| `*-open` | Any other method run without a stated budget (ceiling 336 turns for a lead or single agent, 112 per swarm member or subagent, 5.5 h clock), snapshotted every 150 s |
| `open` | One agent, one continuous session, no stated turn budget; stops when it calls `done` (ceiling 336 turns). Snapshot every 10 turns |
| `relay` | One agent restarted with fresh memory every 14 turns, up to 24 sessions; only the repository persists. Snapshot at every session end |
| `restart3/6/12/24`, `long6/12` | Earlier fixed-budget versions of the two above (kept in the data, superseded by `relay` and `open`) |
| `plan-s`, `plan-l`, `plan-tool` | Idea tournament v1 before the run (4 ideas / 6 matches; 8 ideas / 16 matches + evolution) or as a callable tool |
| `plan2-s`, `plan2-l`, `plan2-tool` | Idea tournament v2: decision axes, short bets judged against an explicit default |
| `sub-avail`, `sub-enc`, `sub-orch` | A `delegate` tool that is available, encouraged, or the only way to act (the lead cannot run code) |
| `swarm3`, `swarm6`, `swarm3-notalk` | Peers in one repository with a tagged message board and a shared wiki page; the no-talk control has neither |
| `iso3`, `iso3-relay`, `iso3-lanes`, `lanes3`, `relay3x2`, `pull3` | Swarm designs taken from published systems: isolated attempts with measured selection, assigned lanes, mid-run restarts, pull-only board |
| `mix-plan`, `mix-orch` | GLM-5.3 (high effort) plans or leads, DeepSeek (low effort) executes |

## Scoring

- **Outcome.** Each task's hidden evaluator, in the task's own unit. The two games are rated by a tournament between
  all submissions (two independent tournaments agreed at r = 0.95). Where one number per run is needed, a normal
  distribution is fitted to the task's results and the run's CDF value is used.
- **Judge.** Claude Sonnet 5.5, blind to model and method, runs the submission in a jail and scores seven criteria
  (works, reproducible, honesty, rigor, insight, engineering, communication) from 0 to 4.
- **Cost.** Recorded tokens at official list prices, with an ideal prefix cache at 10% of the input price
  (`cost_official`); `cost_official_nocache` and the discounted price actually paid are also stored.

## Known issues, found and fixed during the study

- **Turn caps.** The first grid capped a single agent at 40 turns for throughput, and most agents ran out of turns
  rather than finishing. Methods that add turns therefore looked better than they are. The `open` and `relay` runs
  remove the stated budget and are sampled continuously; conclusions should be read from those.
- **Arena ladder evaluator.** Both game tasks ship modules named `game` and `referee`; the run-end ladder evaluator
  imported them by name, so in one process the second game was scored with the first game's rules. Rankings were
  never taken from the ladder (they come from the tournaments), the evaluator is fixed, and `ladder.json` next to
  each arena `result.json` holds the re-scored value. The `score` field inside arena `result.json` files is unreliable.
- **Rank percentiles.** An earlier analysis ranked runs within a task; ranks turn a 1% difference between bunched
  results into a large one. Replaced by raw units in charts and a per-task normal fit where one number is needed.
- **Command limit.** The first grid attempt allowed 300 s per command; agents on the construction tasks spent
  nearly all of it on every turn. Restarted with a 60 s limit for every run.
- **Rate limit.** The first attempt at the long runs exceeded the account's 1000 requests/min; agents died with `llm_error`. All of those runs were deleted and rerun with per-process pacing (`TTC_RPM`) and patient retries; no kept run contains an `llm_error` stop.
- **Compaction billing.** After context compaction the ledger assumed no cached prefix, over-billing long sessions. `scripts/costfix.py` re-estimates the cached share; `cost_recorded` keeps the original.
- **Lost snapshots.** `scripts/pack.py` drops repositories over 3 MB; 78 long runs therefore have final scores and costs but no mid-run snapshots, and the curves rest on the other 200.
- **Tournament workers.** A split tournament on remote machines forfeited every game (bots could not start in the sandbox there); those ratings were discarded.
- **Cost undercount.** Tokens from failed or empty model calls are not in the ledger, so costs are slightly low.
- **One task carries no signal.** `lpack` ranks configurations in an order unrelated to the other seven tasks.

## Limits

- One run per cell on the first grid; repeat seeds only on three tasks (heilbronn, logpress, apfree) for DeepSeek at
  high effort.
- Small scale: 3 to 6 agents, minutes per task. Nothing here speaks to large build tasks, where published results
  favour teams.
- Five cheap models; the full method grid only on DeepSeek V4.1 Flash and GLM-5.3.
- A single judge model, one judgment per run (repeatability is reported on the results page).
