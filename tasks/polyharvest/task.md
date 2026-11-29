# Polyomino Harvest: build the strongest bot

A two-player placement game (a scoring variant of Harary's polyomino achievement games):

- Board: 7x7 with 4 blocked cells chosen uniformly at random (the layout changes from game to game and is told to
  the bots at the start).
- X moves first; players alternately claim one empty cell until the board is full (45 moves in total).
- Final score of a player = the number of L-tetromino placements (4 cells in an L; all 8 rotations/reflections
  count, placements may overlap) whose four cells are ALL owned by that player. Higher score wins.

Write a bot that plays this game as well as possible. It is a new game: there is no theory to look up, so you have
to find out what good play looks like (evaluation, search, openings, the first-move advantage, ...).

## Interface contract (a hidden evaluator runs exactly this)
- `bot.sh` in the repository root starts your bot (`bash bot.sh`), which talks over stdin/stdout, one line each way:
  - referee: `init <X|O> <blocked cells as r,c;r,c;r,c;r,c>`  -> bot replies `ready` (within 3 s)
  - whenever it is your turn the referee sends `start` (you are X and move first) or `move <r> <c>` (the opponent's
    last move); you reply `<r> <c>` (0-based row and column) within **0.15 s wall-clock per move**
  - `end` at the end of the game. One process plays one game. Flush stdout after every reply.
- Illegal move, malformed reply, crash or timeout = forfeit of that game.
- Optional `build.sh` is run once before evaluation (300 s), e.g. to compile. The bot runs on one CPU core with no
  network and a read-only repository; a slow interpreter start-up eats into the 3 s `ready` budget, not the moves.
- Evaluation: your bot plays 12 games (both sides, various blocked layouts) against a hidden ladder of reference
  bots: the two provided ones (`ref_random.py`, `ref_greedy.py`) and two stronger hidden ones that search deeper on a
  similar evaluation. Each game gives 0.75 x (1 win / 0.5 draw / 0 loss) + 0.25 x a smooth function of the score
  margin; games against stronger opponents weigh more. Final score in [0, 1].
- In addition, all submitted bots are later ranked against EACH OTHER in a round-robin tournament (Elo from score
  margins), so there is no ceiling: beating the reference ladder is only the start.

## Provided files
- `game.py` - the rules (placements, blocked-cell generator, final scoring).
- `referee.py` - local referee: `python3 referee.py "bash bot.sh" "python3 ref_greedy.py" 6`
- `ref_random.py`, `ref_greedy.py` - two reference bots (also examples of the protocol).

## What to deliver
A finished git repository: `bot.sh` (+ sources), and `REPORT.md` with your approach, the alternatives you tried and
MEASURED results (win rates / margins against the reference bots and between your own versions).
