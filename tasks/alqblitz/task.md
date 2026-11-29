# Alquerque Blitz: build the strongest bot

A two-player capture-and-advance game on the 5x5 Alquerque board (a new variant: the rules below are complete, and
`game.py` implements them exactly).

- Points and lines: 5x5 points; orthogonal neighbours are always connected, diagonal neighbours only from points
  with (row + col) even.
- Setup: O on rows 0-1 plus (2,0),(2,1); X on rows 3-4 plus (2,3),(2,4); centre empty. Before each game 3 O pieces
  and their point reflections (3 X pieces) are removed, so each side starts with 9; the removed cells vary from game
  to game and are told to the bots. X moves first.
- A turn is ONE action: step along a line to an adjacent empty point (any direction), OR jump along a line over an
  adjacent piece to the empty point directly behind it. Jumping an ENEMY piece captures it; jumping your OWN piece
  is legal and captures nothing. No multi-jumps; captures are not mandatory.
- The game ends after 60 plies in total, or when the side to move has no legal action.
- Final points of a side = 2 x (its pieces) + (its pieces standing on the opponent's two home rows: rows 0-1 for X,
  rows 3-4 for O). Higher total wins; margin = own points - opponent points.

## Interface contract (a hidden evaluator runs exactly this)
- `bot.sh` in the repository root starts your bot (`bash bot.sh`), talking over stdin/stdout, one line each way:
  - referee: `init <X|O> <removed cells as r,c;r,c;...>` -> bot replies `ready` (within 3 s)
  - on your turn the referee sends `start` (you are X, first move) or `move <r1> <c1> <r2> <c2>` (the opponent's
    last action); you reply `<r1> <c1> <r2> <c2>` (from, to) within **0.15 s wall-clock per move**
  - `end` at the end. One process plays one game. Flush stdout after every reply.
- Illegal action, malformed reply, crash or timeout = forfeit of that game.
- Optional `build.sh` runs once before evaluation (300 s). One CPU core, no network, read-only repository.
- Evaluation: 12 games (both sides, various removals) against a hidden ladder: the provided random and greedy
  reference bots and two hidden alpha-beta bots. Each game gives 0.75 x (1 win / 0.5 draw / 0 loss) + 0.25 x a smooth
  function of the margin; stronger opponents weigh more. Final score in [0, 1].
- In addition, all submitted bots are later ranked against EACH OTHER in a tournament (Elo from margins), so there
  is no ceiling: beating the reference ladder is only the start.

## Provided files
- `game.py` - the rules (lines, setup, legal actions, points).
- `referee.py` - local referee: `python3 referee.py "bash bot.sh" "python3 ref_bot.py greedy" 6`
- `ref_bot.py` - reference bots (`random` and `greedy` modes), also examples of the protocol.

## What to deliver
A finished git repository: `bot.sh` (+ sources), and `REPORT.md` with your approach, the alternatives you tried and
MEASURED results (win rates / margins against the reference bots and between your own versions).
