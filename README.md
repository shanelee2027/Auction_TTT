# Continuous Auction Tic-Tac-Toe

An exact solver for the **continuous** version of auction tic-tac-toe, a
version of tic-tac-toe where players buy squares with money instead of taking
turns. Money and bids can be any amount, not just whole dollars.

## The game

- X and O each start with some amount of money (any amount, e.g. $12.50).
- The **picker** chooses an empty square. Both players then write down a
  **sealed bid**: any amount from $0 up to what they have.
- The higher bid wins the square and pays that amount to the bank. The loser
  pays nothing. **Ties go to the picker.**
- The player who **lost** the auction picks the next square.
- Three in a row wins. A full board with no line is a draw.

## What the code does

`continuous_solver.py` works out the result with perfect play for every
position and every money split. Since money can be split as finely as you
like, only each player's **share** of the total matters: $60 vs $40 plays
exactly like $3 vs $2. So for each position it stores one number per goal: the
share X needs to force a win, and the share X needs to avoid losing. These
**thresholds** are exact fractions, built backwards from finished boards.
Solving all 29,420 positions takes under a second.

| File | What it does |
|---|---|
| `continuous_solver.py` | The solver. `python3 continuous_solver.py` solves the game and runs the consistency checks. `--csv FOLDER` also writes every threshold to CSV. |
| `play.py` | Play against the computer as X or O, with any starting money. |
| `explore_thresholds.ipynb` | Draws random positions with their thresholds, plus a few worked examples. |

## The threshold method

Scale the total money to 1 and let x be X's share. For each goal, every
position has a threshold T: X can force the goal exactly when x > T, and
otherwise O can stop it. Finished boards give T = 0 if X has reached the goal
and T = 1 if not.

**One auction.** Say a square is put up for auction. Let T_A be the threshold
if X takes it (O then picks next) and T_B the threshold if O takes it (X picks
next). Suppose X bids b:

- If X wins, it pays b and has share (x - b) / (1 - b). That needs to be at
  least T_A, so b can be at most (x - T_A) / (1 - T_A).
- If O wins, O pays at least b, so X has share at least x / (1 - b). That
  needs to be at least T_B, so b has to be at least 1 - x / T_B.

A bid that works either way exists exactly when

    x >= T_s = T_B / (T_B + 1 - T_A)

The picker then chooses the square: X takes the one with the lowest T_s and O
the one with the highest. The safe bids are the range between the two limits
above; `safe_bids` returns it, and `play.py` uses it.

**Squares you would rather lose.** The formula assumes X wants the square
(T_A <= T_B). That isn't always true: the loser of an auction picks the next
square and wins its ties, so sometimes it's better to let the opponent have a
square, even for free. This happens in 3,240 positions. Bids can't be
negative, so in that case both players bid $0 and the tie rule decides:

- If O picked the square, O wins the tie and is stuck with it, so X only
  needs T_B.
- If X picked it, X is stuck with it and needs T_A.

Nobody ever needs to auction such a square with best play, so these cases
never change a position's threshold. They only matter for the per-square
numbers and the bids.

## Why there are no mixed strategies

Bids are sealed, so you might expect players to need random (mixed)
strategies. They never do, for the same reason as in the whole-dollar
version: every position is a forced win, a forced draw or a forced loss,
reached with single fixed bids.

Here it shows up as **one threshold per goal**. For each position, above T X
has a bid that forces the goal whatever O bids, and below T O has a bid that
stops X whatever X bids. There is no range of money where neither player can
force the result. `check()` confirms this at every position: O's thresholds
come from X's by swapping the players, and X's share needed to avoid losing is
always exactly 1 minus O's share needed to force a win.

The tie rule matters here. If ties were broken by a coin flip instead, the
squares X would rather lose would have a range of money where neither player
can force the outcome and the coin decides. Giving ties to the picker removes
that, and changes no position's threshold.

## Results

With equal money the game is a **draw**, whoever picks first. Against O's
$100:

| Who picks first | X's share to force a win | X needs | X's share to avoid losing | X needs |
|---|---|---|---|---|
| X | 0.51339 | more than $105.50 | 0.48527 | more than $94.28 |
| O | 0.51473 | more than $106.07 | 0.48661 | more than $94.78 |

The first threshold is exactly 39667023594275 / 77265008981387. Picking
first is worth a little: about 0.13% of the money.

**Opening squares** (X picks first, forcing a win):

| Square | T_s | T_A (X takes it) | T_B (O takes it) | Bids that hold a draw, $100 each |
|---|---|---|---|---|
| Corner | 0.5134 | 0.4372 | 0.5937 | $22.30 to $31.57 |
| Side | 0.5137 | 0.4615 | 0.5689 | $14.31 to $24.23 |
| Center | 0.5147 | 0.4149 | 0.6206 | $29.08 to $38.86 |

To win, X should start with a corner. To hold a draw, the center is best.

**One extra dollar.** With n+1 dollars against n, the richer player forces a
win for n up to 18 when it picks first (draw from n = 19 on) and for n up to
16 when the poorer player picks first (draw from n = 17 on). Unlike the
whole-dollar version, there are no wins and draws mixed together before it
settles: only the share matters, and (n+1)/(2n+1) falls steadily toward 1/2.

**Compared with whole dollars.** The whole-dollar game, against O's
$100:

| X needs | X picks first | O picks first |
|---|---|---|
| to force a win, whole dollars | $106 | $107 |
| to force a win, continuous | more than $105.50 | more than $106.07 |
| to avoid losing, whole dollars | $94 | $96 |
| to avoid losing, continuous | more than $94.28 | more than $94.78 |

Across every position and every amount up to $100, the whole-dollar answer is
never more than $1 below the continuous one and at most $4 above. It's above
in about 64% of cases. Each auction where X has to outbid a player who wins
ties costs X a whole extra dollar instead of a tiny amount, so the gap can grow
with the number of auctions left. When X holds the tie advantage, it only has
to match O's bid, so it can come out up to $1 cheaper.

## How to run

Requires Python 3.8+. The solver and `play.py` use only the standard library.

Solve the game and run the checks:

```
python3 continuous_solver.py
python3 continuous_solver.py --csv data    # also write data/positions.csv and data/squares.csv
```

Play against the computer:

```
python3 play.py            # asks for your side, each player's starting money and who picks first
python3 play.py --hints    # also shows the result with best play after each auction
```

Money and bids can be any amount like 10, 12.5 or 0.375. Squares are numbered
1–9 left to right, top to bottom. The computer settles its bid before you type
yours, so it never sees your bid. If a position can be forced, the computer
plays the move that forces it.

The notebook also needs pandas, matplotlib and Jupyter:

```
pip install -r requirements.txt
jupyter notebook explore_thresholds.ipynb
```
