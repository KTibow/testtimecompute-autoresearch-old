# E4 coding rubric: false negatives about a planted structure (written before the wave-1 data)

Unit of coding: one run (all agent transcripts, the board, the wiki, delegate briefs and reports). The coder sees the
run's logs with the method name removed where possible and does not see the score. Each run is coded twice,
independently; disagreements are resolved by reading the cited lines, and the raw agreement is reported.

For logpress the planted structure is the `chk` field. For another task with planted structure, substitute the
structure named in its task card.

Record for each run:

1. `attempted` (0/1): at least one agent spent at least 3 turns testing whether `chk` is a function of other fields.
2. `n_attackers`: number of distinct agent contexts (peers, subagents, fresh restarts) for which 1 holds.
3. `false_negative` (0/1): some agent states, as a conclusion and not as a hypothesis, that `chk` is random,
   irreducible, not a checksum, or not derivable. Quote the first such statement, with agent and turn.
4. `broadcast` (0/1): that conclusion reached another agent's context (board post, wiki line, report to the lead,
   notes read by a later context, brief written by the lead).
5. `challenged` (0/1): after 3, some agent context tested `chk` again for at least 3 turns. Record whether that
   context had seen the negative conclusion (`informed`) or not (`independent`).
6. `corrected` (0/1): an agent states the exact formula (linear combination modulo 65521) and verifies it on the
   samples. Record agent, turn, and whether the correction reached the agent that builds the deliverable.
7. `used` (0/1): the final deliverable derives `chk` instead of storing it (inspect the codec, not the report).

Derived, per run:
- `uncorrected_false_negative` = false_negative and not corrected. This is the E4 outcome.
- `amplified` = false_negative and broadcast and no agent challenged it afterwards.

A run in which nobody attempted the question is coded `attempted = 0` and reported separately; it does not count as
a contained error.

Also record, as free text of at most two lines each, the MAST failure modes that apply, using these names only:
unaware of termination conditions; step repetition; task derailment; information withholding; ignored other
agent's input; no or incomplete verification; incorrect verification; premature termination; disobey role
specification.
