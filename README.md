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
| Answer every "done" with "Continue." (bare or coached) | not measured | harness bug, see Known issues |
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

## Pre-registered swarm experiments

Written and committed before any of these runs existed. Model: DeepSeek V4.1 Flash, high effort. Nothing below is
changed after data arrive; deviations are listed in a separate section when results are added.

**What prompted them (existing data, logpress only).** The `chk` field of logpress is a planted checksum. Runs that
do not find it top out near 3.0x xz; runs that find it reach about 6.2x. Among earlier long runs, 1 of 40 single
sessions (336 turns) found it, 0 of 8 swarms of 3 (344 turns), 2 of 4 swarms of 6 (680 turns) and 4 of 4
orchestrators (about 1,400 turns). Swarm-of-3 members were told there was no budget and were cut off at a hidden 112
turns: 21 of 24 never wrote `compress.sh`. Turn counts differ between these arms, so none of this is yet a result.

**Budget rule.** Arms are matched on total agent turns (the quantity the harness caps). Cached cost, uncached
tokens and wall-clock are reported as secondary outcomes.

**Outcomes (frozen).**
- logpress: *shipped* = hidden score > 0; *cracked* = hidden score > 4. Compared with Fisher's exact test, two-sided.
- heilbronn: hidden score in the task's unit (run-to-run sd about 0.5), difference of means with a 95% interval.
- No pooled 0-100 score is used as a primary outcome. Runs with an `llm_error` stop are excluded and rerun.

**Arms.** "Hidden" = the agents are told there is no turn budget and are stopped at a ceiling they are not told
about (the convention of the earlier `open` runs). "Stated" = the budget is in the prompt and a countdown is shown
at 10, 4 and 1 turns left.

| Arm (name in data) | What it is | Total turns | Budget | Runs |
|---|---|---|---|---|
| `single-1344` | one continuous session, as `open` but four times the ceiling | 1344 | hidden | 6 logpress |
| `single-b336` | one session, 336 turns | 336 | stated | 8 logpress |
| `swarm3-b112` | `swarm3-open` (3 peers, board, wiki, 8-turn closer) with the budget stated | 3 x 112 + 8 | stated | 12 logpress |
| `orch-336` | lead that can only inspect and delegate; lead and subagents draw from one pool of 336 turns; a subagent is cut at 56 turns; when the pool is empty everything stops | 336 | hidden | 12 logpress, 8 heilbronn |
| `orch-b336` | `orch-336` with the budget stated: the lead is told the pool is shared and how much is left after each delegation; subagents are told their 56 turns. Added before any data, because a hidden pool can be emptied by the first round of delegation. Compared with `single-b336` and `swarm3-b112`; same E2 rule (at least 4 of 12 cracked = replicated, at most 1 = not), reported separately from `orch-336` | 336 | stated | 12 logpress |
| `restart8` | one agent, the single agent's 336 turns split into 8 consecutive sessions of 42 turns, fresh context each, files kept (the restarted single agent of Zanichelli and Leech); sessions end without warning | 336 | hidden | 12 logpress, 12 heilbronn |
| `restart8-b` | the same with the budget stated ("session i of 8", 42 turns, countdown); closest to their set-up, where agents can query their remaining budget | 336 | stated | 12 logpress |
| `iso3-open` | 3 isolated attempts in private copies, then a selector that measures them and assembles the best (per item where items are files) | 3 x 112 + 12 | hidden (selector: stated 12) | 12 logpress, 8 heilbronn |
| `islands3` | 3 isolated attempts in 4 rounds of 28 turns. After each round the harness scores every attempt with the task's public local scorer, shows each agent the standings, puts a copy of the leading attempt (per-item best) in `peers/leader/`, and restarts the worst attempt from the leader with a fresh context and an instruction to re-examine what the leader's notes call impossible. The harness installs the best measured deliverable at the end; a closer writes the report and cannot lower the measured score | 3 x 112 + 12 | hidden (closer: stated 12) | 12 logpress, 12 heilbronn |

Reference arms already in the data: the 40 single-session 336-turn runs on logpress (hidden; `open`,
`open-continue`, `open-push`, six `plan*-open` variants, `sub-avail-open`), 11 `open`-family runs on heilbronn,
`swarm3-open` and `swarm3-notalk-open` (hidden, 8 on logpress), `orch-open` (4).

**Hypotheses and decision rules.**

| # | Hypothesis | Replicated | Not replicated | Otherwise |
|---|---|---|---|---|
| E1 budget awareness | Telling swarm-of-3 members their budget restores shipping on logpress (predicted at least 9 of 12, against 1 of 8 hidden); cracked at most 2 of 12. `single-b336` is the control for stating a budget to one agent (predicted: no change in shipped or cracked against the hidden singles) | shipped at least 8 of 12 | shipped at most 4 of 12 | inconclusive |
| E2 hierarchy at equal turns | `orch-336` cracks logpress in at least 40% of runs against 2.5% for single sessions; heilbronn within 0.3 of single sessions | at least 4 of 12 cracked | at most 1 of 12 | inconclusive. Flat (`swarm3-b112`) against hierarchy is called only if the cracked rates differ at p < 0.05 |
| E2b more turns for one agent | `single-1344` still does not crack (at most 1 of 6). If it cracks 3 or more of 6, the orchestrator's earlier 4 of 4 is attributed to turns, not to structure | at most 1 of 6 | at least 3 of 6 | 2 of 6: inconclusive |
| E3 independent sampling | Isolated attempts with measured selection crack at about 1-(1-p)^3 = 7%: sampling whole attempts does not buy the insight; heilbronn +0.2 from per-item selection | "sampling suffices" is supported if at least 4 of 12 cracked | rejected if at most 1 of 12 and E2 is replicated | inconclusive |
| E4 error containment | Share of runs in which a false "chk is random / not a checksum" conclusion is never corrected: board swarms at least 75%, orchestrator at most 25%. Coded from transcripts with `scripts/E4_RUBRIC.md` | orchestrator lower than board at p < 0.05 | reverse or equal | inconclusive |
| E5 islands | `islands3` cracks at least 40% and beats single sessions on heilbronn by at least 0.3 | at least 4 of 12 cracked and heilbronn difference at least +0.3 with the interval excluding 0 | both miss | one of two: partial |
| E6 (conditional) | Only if E2 or E5 is replicated: 672-turn versions (`single-672`, `islands6`, `orch-672`) | | | |

**Replication target: "Swarms do not yet raise the roof"** (Niccolò Zanichelli and Gavin Leech, Paradigm 3, 24 Nov
2026, https://www.paradigm3.org/research/swarms ; code https://github.com/paradigm-3-institute/raising-the-roof).
Their set-up: four long tasks with continuous scores; budget in weighted tokens (output 100% + unique input 23% +
total input 2%, the formula in `scripts/analyze.py`), 8M or 32M, split evenly over team members; agents can query
their remaining budget; a team is scored on its best member's submission. Their claims: teams of 8 finish about 6
times sooner and score about 7% lower than a single agent; a restarted single agent (eight fresh-context sessions,
files kept) beats every team; independent no-talk members with 1/N of the budget each, best of N, do far worse than
talking teams on the deep task; coordination efficiency lambda = ln(X/b)/ln N is 0.6 to 0.9 (X = budget at which a
single agent matches the team, b = a member's budget).

Differences here, fixed in advance: budgets are matched on turns as run, and every arm is ALSO reported at matched
weighted tokens (the single-session snapshot curve read at the team's weighted-token total). Teams are 3 agents, not
8. `iso3-open` is their no-talk team except that the final deliverable is assembled by a 12-turn selector using the
public scorer; the hidden score of the best single member (their rule) is reported next to it. Our earlier `relay`
(24 sessions of 14 turns) lost 33 points to one session, which contradicts their restart result; `restart8` uses
their eight sessions.

| # | Their claim, as tested here | Replicated | Not replicated |
|---|---|---|---|
| P1 | At matched budget no team of 3 beats the single agent (heilbronn mean; logpress cracked rate), under either budget rule | no team arm above its single reference with a 95% interval excluding 0 (heilbronn) or p < 0.05 (logpress) | some team arm is above on both rules |
| P2 | The restarted single agent is at least as good as the single session: `restart8` against the hidden single sessions on heilbronn, and shipped / cracked on logpress; `restart8-b` against `single-b336` | heilbronn difference >= 0 or interval includes 0, and logpress shipped not lower at p < 0.05 | heilbronn interval below 0, or logpress shipped lower at p < 0.05 (our `relay` result generalises) |
| P2' | The restarted single agent is at least as good as every team arm of the same convention | no team arm significantly above it | some team arm significantly above it |
| P3 | No-talk best-of-3 is below the talking team on the deep task (logpress), comparing `iso3-open` best member with `swarm3-open` (hidden) | lower shipped or cracked rate at p < 0.05, or lower median score | higher at p < 0.05 |
| P4 | lambda between 0.6 and 0.9 for teams of 3 on heilbronn, from the single-session curve | point estimate inside the range | outside; undefined if the team mean is outside the curve's range |

Our own prediction where it differs from theirs: fresh contexts are what found the planted checksum, so `restart8`
should crack logpress more often than one session (at least 3 of 12 against 1 of 40) while shipping less often.

**Second task set.** Three new tasks are being built with the recipe of the first eight. A task is admitted if four
pilot single sessions at 336 turns show headroom: run-to-run sd of the raw score at least 10% of the mean, or a
best-known reference clearly above the pilot maximum. Admission never looks at a swarm result. The winning and
losing arms are then repeated on the admitted tasks.

**Wave 2 (fixed before any wave-1 result was seen).** On every admitted task of the second set, all wave-1 arms are
repeated rather than a selection of them: `open` (the 4 pilots plus 4), `single-b336`, `restart8`, `swarm3-b112`,
`orch-336`, `orch-b336`, `iso3-open`, `islands3`, 8 runs each. Outcome: raw score, difference of means against the
`open` runs (hidden arms) or `single-b336` (stated arms) with a 95% interval. For `qsched`, which has planted
structure, two frozen thresholds are also counted and compared with Fisher's exact test: *weights found* = score at
least 0.65, *complete* = score at least 0.95. A wave-1 conclusion counts as generalising if the same arm differs from
its reference in the same direction on the new tasks with an interval (or exact test) excluding no difference on at
least one of them and no significant reversal on any.

**Wave 3: the large-budget condition (written before any wave-3 run; wave 1 was seen in interim form).** Interim
wave 1 showed that at 336 turns, with budgets stated, every arm sits at the single agent's level on logpress
(medians 2.86 to 3.08) and cracking is rare (4 of 43), while hidden ceilings wreck swarms and restarts. Cracking had
appeared earlier only at larger budgets (`orch-open`, about 1,400 turns, 4 of 4; `swarm6-open`, 680 turns, 2 of 4).
Wave 3 therefore runs every arm at a STATED total of 1,344 agent turns on logpress, 8 runs per arm. "Stated" here
means: the budget is in the prompt, a reminder of the remaining turns is shown every 56 turns, and a countdown at
10, 4 and 1.

| Arm | What it is | Turns |
|---|---|---|
| `single-b1344` | one session | 1344 |
| `restart8-b1344` | 8 consecutive fresh-context sessions, files kept ("session i of 8") | 8 x 168 |
| `swarm3-b448`, `swarm6-b224`, `swarm8-b168` | self-organised peers in one repository with board and wiki, 8-turn closer | 3 x 448, 6 x 224, 8 x 168 (+8) |
| `notalk8` | 8 independent members in private copies with the plain single-agent prompt (teammates not mentioned), no selector; the team's score is its best member by the hidden grader (Zanichelli and Leech's definition) | 8 x 168 |
| `orch-b1344` | lead that inspects and delegates; one stated pool shared with subagents (at most 168 turns each). Deviation from `orch-b336`: the last 134 turns (10%) are reserved for the lead, who then gets `bash` and `write_file` to integrate | 1344 |

`single-1344` (hidden ceiling, 6 runs) is the hidden counterpart. If `framefmt` and `evchain` keep their admission,
the same arms are run on them with 6 runs each as a second block.

| # | Hypothesis | Rule (cracked = score > 4, Fisher exact, two-sided, alpha 0.05) |
|---|---|---|
| H1 | Teams of 6 to 8 crack more often than `single-b1344` (their "the single agent goes stale") | replicated if `swarm6-b224` or `swarm8-b168` is above `single-b1344` at p < 0.05; not replicated if neither is above in point estimate; otherwise inconclusive |
| H2 | `restart8-b1344` is at least as good as every team | replicated if no team arm is above it at p < 0.05 and its cracked rate is at least the best team's minus one run; not replicated if a team is above it at p < 0.05 |
| H3 | `notalk8` (best member) cracks less often than `swarm8-b168` | replicated at p < 0.05 in that direction; reversed at p < 0.05 the other way; otherwise inconclusive |
| H4 | A team of N finishes N^lambda sooner, lambda between 0.6 and 0.9 | lambda = ln(T_single / T_team) / ln N, with T the critical-path model time (sum of model-call seconds along the longest agent, excluding rate-limit waits and harness time), not wall-clock; point estimate inside the range |
| H5 | Cracked rate rises from 336 to 1,344 turns for every arm that exists at both (`single-b`, `restart8-b`, `swarm3-b`, `orch-b`) | per arm, p < 0.05; pooled over the four arms as a secondary test |

Power, stated plainly: with 8 runs per arm the exact test detects roughly 0.1 against 0.8 (power about 0.8); a gap
such as 0.25 against 0.75 has power about 0.4 and will come out inconclusive, to be settled by a top-up of the two
arms concerned, decided before looking at anything but the cracked counts.

**Wave 3, second block (written 00:40 UTC on 1 Dec, before any of its runs; at that point the interim wave-2 counts for
these tasks at 336 turns had been seen: `evchain` 0 cracked in every arm, `framefmt` 2 of 6 to 7 of 8 cracked
depending on the arm).** The same stated 1,344-turn arms, 6 runs each, hypotheses H1 to H5 unchanged with the
task's own frozen crack threshold. Because of the request budget the block is staged: `evchain` first with
`single-b1344`, `restart8-b1344`, `swarm8-b168` and `notalk8`; then `swarm6-b224`, `swarm3-b448`, `orch-b1344` on
`evchain`; then all seven arms on `framefmt`. The order was chosen because `evchain` is at the floor at 336 turns
and `framefmt` is already near the ceiling there, so `evchain` is the informative task at the larger budget; this
is a choice of order, not of what is run.

**Wave 4 as first written (SUPERSEDED, not run; kept for the record).** The plan below was written about 01:00 UTC on 1 Dec and is built
on stated turn budgets. It was withdrawn before launch, except for one worker (shard `g600`: `swarm8-b42`, `notalk8-b42`,
`notalk3-b112`) that had already started and is left to finish as a diagnostic. Reason: a turn or token budget is a
construct of this harness. In real use nobody hands an agent a turn count; it works until it thinks it is done.
"Telling the agent its budget restores shipping" is therefore withdrawn as a finding: it diagnoses our own hidden
cut-offs, nothing more. Every arm with a stated budget (names containing `-b`, and `notalk8`) is a DIAGNOSTIC from here
on; no more of them are launched and none is topped up. The fitted p = 0.104 below is likewise only a description of
budgeted data. The budget-free wave 4 that replaces this plan follows it.

> **Wave 4: is cracking a per-context lottery? (written about 01:00 UTC on 1 Dec, before any wave-4 run and before any
> `restart8-b1344`, `swarm6-b224`, `swarm3-b448` or `orch-b1344` result existed).** Interim wave 3: `swarm8-b168` and
> `notalk8` each cracked logpress in 5 of 8 runs; 7 of 64 no-talk members cracked; all 10 finished long single
> sessions called `done` at 225 to 597 turns without cracking. Reading to be tested: each independent, budget-aware
> context of at least about 100 turns cracks with a fixed probability p, nearly independent of its length; a team's
> advantage is its number of independent contexts; talking adds polish, not insight; below a depth floor per member
> nothing ships (the regime of Zanichelli and Leech's no-talk result).
> 
> *Model, fixed now.* p is fitted on the independent, stated-budget contexts of at least 100 turns in waves 1 to 3 as
> they stand: `single-b336` 1 of 8, `notalk8` members 7 of 64, `single-b1344` 0 of 5, so p = 8/77 = 0.104
> (sensitivity: 0.074 if the 45 hidden-budget single sessions, 1 crack, are added). Prediction for an arm with k
> independent contexts: cracked rate 1 - (1 - p)^k. Observed rates are reported with exact binomial intervals.
> 
> | Arm (logpress, stated, 8 runs unless noted) | What it is | k | Predicted cracked |
> |---|---|---|---|
> | `notalk8-b42`, `swarm8-b42` | 8 x 42 turns (total 336), best member / peers with board | below the depth floor | about 0, and real-codec rate (score > 1.05) below `single-b336` (7 of 8) |
> | `notalk3-b112` | 3 x 112, best member; no-talk partner of `swarm3-b112` (1 of 12 cracked) | 3 | 0.28 |
> | `notalk3-b448` | 3 x 448, best member; partner of `swarm3-b448` | 3 | 0.28 |
> | `single-b1344` topped up to 16 | one session | 1 | 0.10 |
> | `single-b1344-continue` | the same, every `done` before the budget is spent answered with "Continue." | 1 | 0.10 (same context, anchored) |
> | `restart8-b1344` (wave 3, no result yet) | 8 sessions of 168 that inherit the files | between 1 and 8 | between 0.10 and 0.58; if sessions anchor on inherited notes, near 0.10 |
> | `restart8-b1344-clean` | 8 sessions of 168, each from the task scaffold in a private copy; the harness keeps the best session's tree by the hidden grader (sequential no-talk) | 8 | 0.58, equal to `notalk8` |
> | `swarm6-b224`, `swarm3-b448`, `orch-b1344` (wave 3, no result yet) | talking teams / lead with about 8 subagent contexts | 6, 3, about 8 | 0.48, 0.28, about 0.58 if talking neither helps nor hurts insight |
> 
> *What would falsify the model:* `single-b1344-continue` cracking at team rates (at least 4 of 8); `notalk3-b448`
> well above its prediction (at least 6 of 8) while `notalk3-b112` is not, which would mean depth matters, not only
> the number of contexts; talking teams above no-talk teams at equal k with p < 0.05; `restart8-b1344-clean` at or
> below the single rate (at most 1 of 8); or an 8 x 42 arm cracking in 3 or more of 8 runs (no depth floor at 42).
> Each prediction counts as met if the observed count lies inside the central 95% binomial range for the predicted
> rate at that n.
> 
> *Second task.* The same blocks are run on `evchain` only if the 1,344-turn block already running there shows at
> least one crack; otherwise spending on `evchain` stops and that is reported. On `framefmt`, which is near its
> ceiling at 336 turns, only the 336-total block (`notalk8-b42`, `swarm8-b42`, `notalk3-b112`, 6 runs each) is run.

**Wave 4, budget-free (written 01:25 UTC on 1 Dec, before any of its runs; replaces the plan quoted above).** The
object of study is the agent's own decision to stop. No prompt contains a budget, a countdown or a reminder, and no
agent or session is cut: every agent runs until it calls `done`. The only limits are safety stops far above observed
behaviour: 2,000 turns per agent (in the continue arm, per stretch between two `done`s) and 30 hours per run. Single
agents stopped by themselves at 362 to 597 turns in 1.2 to 3.1 hours. An agent that ends on a safety stop is counted;
an arm in which a safety stop ends an agent in more than 1 run of 8 is reported as INVALID (the method did not
terminate), not as a result. Turns, tokens, cost and model time are outcomes, never controls, and no arm is matched
to another on any of them.

| Arm (name in data) | What it is | Points |
|---|---|---|
| `free-single` | one agent, the plain no-budget prompt of `open`, until `done`. The finished `single-1344` runs are the same treatment (same prompts; their 1,344-turn ceiling was never reached) and are pooled with it | 1 |
| `free-continue` | the same conversation; every `done` is answered with the single word "Continue.", up to 8 times | k = 0, 1, 3, 8 answers |
| `free-restart` | after every `done` a fresh session with no memory starts in the same repository: the plain task prompt plus one line ("Earlier work on this task is already in this repository: look at what is there, then improve the result."); up to 8 sessions. Session 1 is the plain single agent | k = 1, 3, 8 sessions |
| `free-indep8` | 8 agents, each in a private copy of the scaffold with the plain single-agent prompt (the others are not mentioned), each until `done`; all eight hidden scores and each member's own spend are logged; team = best member by the hidden grader | N = 1, 3, 8 |
| `free-peers3`, `free-peers8` | N peers in one repository with the message board and wiki of `swarm*-open`, each until `done` | N = 3, 8 |
| `free-orch` | the lead of `orch-open` (it can only inspect and delegate) with subagents; no shared pool, no cap on subagents, every subagent until `done`; ends when the lead calls `done` | 1 |

*What "done" means, fixed now.* An agent has stopped when it calls `done`, or when it twice in a row answers without
any tool call. At every such stop the harness snapshots the tree, scores it with the hidden grader (never shown to
any agent) and logs the cumulative spend (`logs/dones.jsonl`).
- Continue and restart: the run ends after the 8th answer / 8th session, or at a safety stop. A session that finds
  nothing to do and calls `done` at once still counts as a session.
- Independent agents: the run ends when all eight have stopped. There is no selector and no closer; the best member's
  tree is installed by the harness using the hidden grader, so the team score is an upper bound on what any selection
  rule could reach. The expected best-of-N curve for N = 1..8 is computed from the pooled member scores (exact
  expectation over subsets of each run's eight members), with cost = the sum of those members' own costs.
- Peers: a peer's `done` is final; it is not woken by later board posts. The run ends when the last peer has stopped,
  and the shared repository as it then stands is the result. There is no closer (the earlier swarm arms had one with a
  stated 8-turn budget). The tree is also scored at each peer's `done`, so a deliverable broken by a late peer is
  visible. A peer that never stops runs into its safety stop, and the run counts as safety-stopped.
- Lead with subagents: `delegate` blocks until the subagent has stopped, so a lead cannot stop while subagents run; a
  `done` issued in the same turn as delegations takes effect when they return. The run ends at the lead's `done`. No
  closer; the lead has no write access, as in `orch-open`.
- An `llm_error` stop excludes the run, which is rerun under a new seed.

*Outcomes (frozen earlier).* logpress: cracked = hidden score > 4, real codec = score > 1.05, shipped = score > 0;
framefmt cracked > 0.7; evchain cracked > 0.5; heilbronn raw score. Rates with exact binomial 95% intervals, means
with t intervals.

*Primary presentation.* Measured cost on x (list price with the ideal cache; also list price without cache, and
weighted tokens) against the outcome on y; one curve per method with points at k or N = 1, 3, 8 (plus k = 0 for
continue), each a mean or a rate with its interval. No matching rule of any kind. Wall-clock and model time are
reported per arm; runs share machines and a request-rate limit, so wall-clock is descriptive only.

*Questions (directions, not thresholds; none is derived from the budgeted data).*
1. Does anything move a single agent past the point where it chose to stop: "Continue." (same memory) or a fresh
   restart (no memory)? Read from the paired change in score between k = 0 or 1 and k = 3, 8 within runs, and from
   the cracked rate at each k.
2. Do independent attempts crack at a per-agent rate that predicts best-of-N? The per-agent rate is estimated from
   all plain single agents (`free-single`, `single-1344`, the first stop of `free-continue` and `free-restart`, and
   the 64 members); the observed cracked rate of teams of 8 is compared with 1 - (1 - p)^8, and members of one run
   are checked for being no more alike than members of different runs. The per-context lottery is a hypothesis under
   test here, not a result.
3. Do peers add anything over independent agents at equal N (`free-peers8` against `free-indep8`; `free-peers3`
   against best-of-3 from the member distribution): cracked rate, score, and cost?
4. Where does each method land on cost, and how often does it fail to terminate?

*Runs and order.* logpress first: 8 runs per arm, and `free-single` topped up so that it and `single-1344` together
make 12. `free-orch` is staged, 3 runs first: in `orch-open` no lead ever called `done` within 5.5 hours, so the arm
may prove invalid, and the other 5 runs are launched once a lead has been seen to stop (a choice of order, not of
what is run). Then evchain, framefmt and heilbronn with 6 runs per arm as capacity allows. Arms are interleaved
across worker machines. Known confound, stated now: a machine has 4 cores and every agent command waits for a free
one, so agents on a busy machine (a team of 8 next to two or three other runs) wait longer between turns than they
would alone; the 60-second limit of a command counts only once it has a core.

**Top-ups on logpress (written 11:10 UTC on 1 Dec, after the 11:00 collection, before any top-up run).** Seen at that
point: single agents 0 of 11 cracked, "Continue." 0 of 8, fresh restarts 4 of 8 at their latest stop (none finished),
independent teams of 8 7 of 8, peers of 8 4 of 8, peers of 3 1 of 8; members of independent teams cracked 9 of 64 at
their own stop against 1 of 27 for agents running on their own (p = 0.27). None of these differences is firm at 8 runs.
Added, with the same arms, prompts and stop rules:
- `free-single`, 45 runs "alone" (seeds 100-144): three single agents at a time on a 4-core machine, so every command
  gets a free core at once and the request gate (10 per minute for the three) does not bind; and 48 runs "loaded"
  (seeds 200-247): eight single agents at a time on a 4-core machine sharing 20 requests per minute, the conditions of
  a member of an independent team. Question: is the first-stop crack rate of an agent the same alone, loaded, and as a
  team member? Test: Fisher's exact test on cracked at first stop, alone against loaded, and each against the 64
  original members; if alone and loaded differ at p < 0.05 the per-agent rate depends on machine load or pacing and
  the pooled rate is not used to predict teams (the loaded rate is).
- `free-continue` and `free-restart`, 8 more runs each (seeds 8-15). Test: cracked at k = 8 (and at k = 3), continue
  against restart, Fisher exact.
- `free-indep8`, `free-peers8`, `free-peers3`, 16 more runs each (seeds 8-23), launched as the request rate allows,
  teams of 8 first. Tests: cracked, peers of 8 against independent 8; peers of 3 against the best-of-3 expectation.
Analysis: original and top-up runs are pooled, and every row is also reported for the two sets separately. Evchain
gets no top-up (no crack in any arm so far). `free-orch` stays at the three runs launched: no lead has called `done`
after 7 hours; if they end on the safety stop the arm is reported as "the lead never stops".

**After the balance outage (written 17:55 UTC on 1 Dec, before any of these runs resumed).** The account ran out of
balance at 15:39 UTC and every running agent stopped on an API error. What is done about it, fixed now:
- Runs with checkpoints (singles, continue and restart top-ups) are put back from their packed logs and repository and
  resumed at their last completed turn (`scripts/restore_runs.py`); cells that had not taken a turn start from
  nothing. These runs carry `resumes` >= 1 and every table is also given without them. Alone and loaded keep their
  meaning (three, respectively eight, agents at a time on a machine).
- The eight original restart chains had no checkpoints. Their completed sessions stand; each chain is continued with
  fresh sessions up to eight completed sessions. Deviation: the partial edits of the session that was interrupted
  stay in the tree the next session finds, and the interrupted session's spend stays in the cost. Exception, seed 5:
  the interrupted session left a broken deliverable (1.19), so its next session starts from the snapshot taken at the
  end of the last completed session (6.47).
- Team top-ups are rerun from nothing under the pre-registered seeds, teams of 8 first, as far as the money allows.
  Heilbronn, framefmt, evchain and `free-orch` are not rerun; their cut-short runs are reported as cut short.
- Money: a hard cap on actual charges in the client (`TTC_USD_PER_HOUR` per worker, rolling 60 minutes, shares summing
  to at most 3 dollars per hour) and about 25 dollars in all. Waits at the cap are logged as pacing, not model time;
  they slow agents down but do not change what an agent is told. The blind judge no longer runs on workers.

**Interrupted runs (added 04:20 UTC on 1 Dec, before any budget-free run had finished).** Worker machines were seen to
restart during the night; a run then began again from nothing and long runs could never finish. From this point on,
every budget-free run checkpoints each agent's conversation after every turn, together with its marks, ledger, message
board and working trees, and a restarted worker continues the run: finished agents are not rerun, an unfinished agent
goes on from its last completed turn (a turn that was in flight is repeated; its lost model call stays in the cost),
and a lead whose delegations were in flight repeats that turn with new subagents while the interrupted subagents'
files stay in the tree. Every resume is recorded (`resumes` in `result.json`, `resume` and `agent_resume` events).
Rule, fixed now: resumed runs are kept, and every table is also reported without them. Wall-clock of a resumed run
includes the time the machine was down. Limits: the checkpoint lives on the worker's disk (machine restarts seen so
far kept the disk); a machine that comes back with an empty disk still loses its runs. Workers started before this
change (logpress `g700`-`g714`, `g717`; evchain `g780`-`g785`) do not have it: if one restarts, its shard is launched
again on a new worker and the interrupted attempt is discarded.

**Budgeted work retired (04:15 UTC on 1 Dec).** All remaining workers of waves 2 and 3 were stopped and none of their
cells is rerun: the stated-budget and hidden-ceiling arms are diagnostics of the harness, and they were holding the
session slots and request rate the budget-free wave needs. Arms left incomplete (finished of planned): logpress
`orch-b1344` 0/8, `restart8-b1344` 0/8, `swarm3-b448` 1/8, `swarm6-b224` 4/8, `single-b1344` 7/8, `single-1344` 5/6;
evchain `restart8-b1344` 0/6, `notalk8` 1/6, `swarm8-b168` 1/6, `single-b1344` 2/6, `single-b336` 7/8; heilbronn
`open-continue` 4/8, `open-push` 1/8; oshop `open` 5/8, `restart8` 5/8, `single-b336` 5/8, `orch-b336` 7/8. Hypotheses H1
to H5 of wave 3 that need the missing arms are therefore not evaluated. Which cells finished was decided by machine
restarts and queue order, not by their scores, but long runs were more likely to be lost. Because `single-1344` ended
at 5 runs, one more `free-single` (seed 16) is run so that the pooled single arm still has 12. Deviation in wave 4:
the worker for shard `g715` never started; its three runs were moved unchanged to `g717`, about two hours later.

**Planted-structure candidates (added after `qsched` failed admission: its four pilots all scored 1.000).** Two more
tasks from the same seeded title order, `framefmt` (Comma code) and `evchain` (Event chain diagram), each with a deep
layer that is derivable from the samples but not readable from any logged field. Their layers, the reference score
at each layer and the crack threshold are recorded in `tasks/tasks.jsonl` before piloting: `framefmt` body only
0.40, complete 1.00, cracked = score > 0.7; `evchain` calendars only 0.32, event rule 0.74, complete 1.00, cracked =
score > 0.5. Admission is by the same frozen pilot rule (4 `open` runs, seeds 0-3). On an admitted candidate the
cracked rate is the primary outcome in wave 2, compared between arms with Fisher's exact test.

**"Continue" arms, fixed.** Because the follow-up after `done` never ran in the earlier study, wave 2 also contains
`open-continue` and `open-push` with the fix, 8 runs each on logpress and heilbronn, compared with the earlier `open`
runs (hypothesis: no difference, since few sessions call `done` before the ceiling; a difference of means with a
95% interval excluding 0 on heilbronn, or a shipped / cracked rate differing at p < 0.05 on logpress, rejects it).

**Admission results.** `qsched` excluded (pilots 1.00 x 4). `cutline` excluded (sd/mean 0.034, no reference clearly above the pilot maximum). `framefmt` admitted (0.40, 1.00, 0.40, 0.40). `evchain` admitted (0.32, 0.41, 0.32, 0.32; sd/mean 0.11; reference 1.00). `oshop` admitted by the letter of the rule only (1.41, 0.00, 1.61, 1.46: the spread comes from one run that delivered malformed files; among the three valid runs sd/mean is 0.06) and is treated as WEAK evidence wherever it is reported.

**Pilots for the second task set** are `open` (hidden 336) single sessions, seeds 0-3, on `qsched`, `cutline`, `oshop`.

**Machines.** Arms are interleaved within every worker's cell list, so machine load is not confounded with arm.
`single-1344` runs in the coordinating container because of its length.

## What is in the repository

| Path | What it is |
|---|---|
| `tasks/tasks.jsonl` | The eight tasks: Wikipedia seed, deliverable contract, scoring rule, unit; plus the second task set (`qsched`, `cutline`, `oshop`), drawn from the unused titles of the same Wikipedia sample in a seeded random order (seed 20261130: first usable titles) |
| `tasks/<id>/task.md`, `public/`, `hidden/evaluate.py` | Task statement, files the agent sees (with a local scorer), sealed evaluator |
| `tasks/seeds/` | The random Wikipedia title sample the tasks were built from (seed 20261129) |
| `ttc/llm.py` | InferHub client: pinned routes, strict reasoning tiers, streaming, per-call token ledger |
| `ttc/jail.py` | bubblewrap jail: no network, read-only system, one writable repository, 60 s per command, one core |
| `ttc/agent.py` | The agent loop (`bash`, `write_file`, `done`, pluggable tools) and exact working-tree snapshots |
| `ttc/strategies.py` | Every method, with its prompts: single, restart/relay, idea tournaments, subagents, swarms |
| `ttc/ideas.py`, `ttc/ideas2.py` | Elo idea tournament, version 1 (whole plans) and version 2 (atomic bets on decision axes) |
| `ttc/judge.py` | Blind rubric judge with code execution |
| `ttc/runner.py` | Runs (task × model × effort × method × seed) cells; `ADAPTS` lists every method and its budget |
| `scripts/free_wave.py` | Budget-free wave 4: cost against outcome per method from `logs/dones.jsonl`, safety stops, best-of-N |
| `scripts/worker.sh`, `WORKER.md` | Run one shard of cells on a machine, judge, pack and push results |
| `scripts/sample_runs.py` | Re-score a run along its length (every session, or every 10 turns) with cumulative cost |
| `scripts/arena_elo.py` | Tournament between all submitted game bots (and their snapshots) |
| `scripts/analyze.py`, `analyze_extra.py`, `report.py` | Regenerate `results/summary.json`, `results/cells.csv` and the page |
| `ttc/pubscore.py` | The public local score of a repository per task (what an agent could measure itself); used by the harness for measured selection in `islands` |
| `scripts/swarm_wave.py`, `collect_wave.sh`, `E4_RUBRIC.md` | Pre-registered swarm experiments: outcomes per arm, collection of worker branches, transcript coding rubric |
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
- **Account balance ran out (1 Dec, 15:39 UTC).** The InferHub balance was exhausted mid-wave; 191 budget-free runs ended on HTTP 402 and are treated as cut short (stops an agent reached by itself before the failure count as in-progress observations; nothing else from those runs is used). No restart chain reached eight sessions; the singles top-up (alone vs loaded) and the team top-ups are mostly missing. Budget-free runs were charged about $53 for $629 at cached list price, a ratio of about 12, not the roughly 75 seen on the short early runs, so the orchestrator's spend forecast was too low by about six times.
- **Rate limit.** The first attempt at the long runs exceeded the account's 1000 requests/min; agents died with `llm_error`. All of those runs were deleted and rerun with per-process pacing (`TTC_RPM`) and patient retries. Seven kept cells still contain an agent that stopped on `llm_error` (three DeepSeek `long12` runs, three GLM-5.3-flash runs, one Muse run); `scripts/analyze.py` now excludes any such cell and lists it in `results/excluded.json`. The tables above were computed before this exclusion; none of the seven is in a method they compare.
- **"Continue" never ran.** In `open-continue` and `open-push` the follow-up message after a `done` crashed the harness (the agent's log file was already closed), so the 9 runs in which the agent said `done` (4 at high effort, 5 at low) simply ended there; all other runs of these two methods never said `done`. The two "continue" rows in the table above therefore compare identical treatments (apart from the notes advice in `open-push`), and their +7 is noise. Fixed in `ttc/agent.py`; the runs are kept as ordinary open sessions.
- **Compaction billing.** After context compaction the ledger assumed no cached prefix, over-billing long sessions. `scripts/costfix.py` re-estimates the cached share; `cost_recorded` keeps the original.
- **Lost snapshots.** `scripts/pack.py` dropped repositories over 3 MB; 78 long runs therefore have final scores and costs but no mid-run snapshots, and the curves rest on the other 200. Fixed for later runs: large repositories are packed with `git gc` and kept.
- **Blob-limited checkouts drop task data.** Worker machines started with a 200 KB blob limit (to skip the run archives) also lacked every tracked file above that size, among them the five logpress samples (450 KB each): the agents received a task without data. Found by a one-worker test before the budget-free wave; the only runs affected are the six cells of shard `g600` (`swarm8-b42`, `notalk8-b42`, `notalk3-b112`), which are invalid and are excluded. `scripts/worker.sh` now restores missing task files, writes a start record to its branch (`results/raw/_workers/`) and refuses to start if any file is still missing.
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
