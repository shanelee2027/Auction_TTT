"""
Exact solver for continuous auction tic-tac-toe.

Method
------
Money can be any amount, so only each player's share of the total matters.
Scale the total to 1 and let x be X's share. For each goal ("X wins" or
"X doesn't lose") and each position (board, picker) there is one threshold:

    X can force the goal exactly when x > T

The thresholds are filled in by working backwards from finished boards, using
exact fractions. For one auction, with T_A the threshold if X takes the square
and T_B the threshold if O does, X needs

    T_s = T_B / (T_B + 1 - T_A)

except when X would rather lose the square (T_A > T_B), where it comes down to
who wins a 0-0 tie; see square_threshold. X then picks the square with the
lowest T_s and O the highest.

    python3 continuous_solver.py              # solve and run the checks
    python3 continuous_solver.py --csv data   # also write positions.csv and squares.csv
"""

import argparse
import csv
import math
import os
import sys
import time
from fractions import Fraction
from functools import lru_cache

EMPTY = "."
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8),
         (0, 3, 6), (1, 4, 7), (2, 5, 8),
         (0, 4, 8), (2, 4, 6)]

WIN = "win"          # X wants three in a row
NO_LOSS = "no-loss"  # X is happy with a draw

START_BOARD = EMPTY * 9
ZERO = Fraction(0)
ONE = Fraction(1)


# ---------------------------------------------------------------- board helpers

def winner(board):
    """'X', 'O' or None."""
    for a, b, c in LINES:
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return board[a]
    return None


def game_over(board):
    return winner(board) is not None or EMPTY not in board


def place(board, square, player):
    return board[:square] + player + board[square + 1:]


def open_squares(board):
    return [i for i in range(9) if board[i] == EMPTY]


def other(player):
    return "O" if player == "X" else "X"


def swap_players(board):
    """The same board with X and O exchanged."""
    return board.replace("X", "x").replace("O", "X").replace("x", "O")


def symmetries(board):
    """The board under all 8 rotations and reflections."""
    rotate = [6, 3, 0, 7, 4, 1, 8, 5, 2]
    flip = [2, 1, 0, 5, 4, 3, 8, 7, 6]
    out = []
    b = board
    for _ in range(4):
        out.append(b)
        out.append("".join(b[i] for i in flip))
        b = "".join(b[i] for i in rotate)
    return out


# ------------------------------------------------------------- one-goal solver

class GoalSolver:
    """Thresholds for one goal, always from X's point of view."""

    def __init__(self, goal):
        self.goal = goal
        self.memo = {}   # (board, picker) -> threshold

    def threshold(self, board, picker):
        """X can force the goal from here exactly when X's share is above this."""
        key = (board, picker)
        if key in self.memo:
            return self.memo[key]

        if game_over(board):
            w = winner(board)
            if w == "X" or (w is None and self.goal == NO_LOSS):
                t = ZERO
            else:
                t = ONE
        else:
            values = [self.square_threshold(board, sq, picker)[0] for sq in open_squares(board)]
            # X picks the square that is easiest for X, O the hardest
            t = min(values) if picker == "X" else max(values)

        self.memo[key] = t
        return t

    def square_threshold(self, board, square, picker):
        """(T_s, T_A, T_B) for `picker` putting `square` up for auction."""
        # The loser of the auction picks next
        t_a = self.threshold(place(board, square, "X"), "O")
        t_b = self.threshold(place(board, square, "O"), "X")

        if t_a <= t_b:
            # Usual case: X wants the square. Ties only matter right at the
            # threshold, so the picker doesn't come into it.
            if t_b == ZERO:
                return ZERO, t_a, t_b
            return t_b / (t_b + ONE - t_a), t_a, t_b

        # X would rather lose this one, so both sides bid 0 and the tie decides:
        #   O picked -> O wins the tie, so X only needs t_b
        #   X picked -> X is stuck with the square and needs t_a
        if picker == "O":
            return t_b, t_a, t_b
        return t_a, t_a, t_b

    def safe_bids(self, board, square, picker, x):
        """(low, high): bids, as a share of the total money, that keep X at or
        above its thresholds whether X wins or loses the auction. None if X's
        share x is too small."""
        t_s, t_a, t_b = self.square_threshold(board, square, picker)
        if x < t_s or t_s == ONE:
            return None

        if t_a > t_b and picker == "O":
            # Bidding 0 always loses, since O wins ties, and losing is what X wants
            return ZERO, ZERO

        # Most X can pay and still have t_a after winning
        high = min((x - t_a) / (ONE - t_a), x)
        # Least X can bid so that O outbidding still leaves X with t_b
        low = ZERO if t_b == ZERO else max(ONE - x / t_b, ZERO)
        if low > high:
            return None
        return low, high

    def best_squares(self, board, picker):
        t = self.threshold(board, picker)
        return [sq for sq in open_squares(board)
                if self.square_threshold(board, sq, picker)[0] == t]


def solve_all():
    """Both goals, solved for every position reachable from the empty board."""
    win = GoalSolver(WIN)
    no_loss = GoalSolver(NO_LOSS)
    for picker in "XO":
        win.threshold(START_BOARD, picker)
        no_loss.threshold(START_BOARD, picker)
    return win, no_loss


# ------------------------------------------------------------------ full game

def simple_number_between(low, high, include_low):
    """The shortest decimal above low (or equal to it, if include_low) and
    below high. Used so the computer bids $12.35 rather than a long fraction."""
    for digits in range(13):
        step = Fraction(1, 10 ** digits)
        n = math.floor(low / step) * step
        if n < low or (n == low and not include_low):
            n += step
        if n < high:
            return n
    return (low + high) / 2


@lru_cache(maxsize=None)
def plain_value(board, picker):
    """Result when nobody has any money left. Every bid is $0 and the picker
    wins every tie, so the players just alternate moves, like normal
    tic-tac-toe with `picker` to move."""
    if game_over(board):
        w = winner(board)
        return 1 if w == "X" else (-1 if w == "O" else 0)
    values = [plain_value(place(board, sq, picker), other(picker)) for sq in open_squares(board)]
    return max(values) if picker == "X" else min(values)


class AuctionTTT:
    """The whole game, with moves for actual amounts of money.

    Money can be any amount (int, Fraction, or a decimal string like "12.50").
    Values are from X's point of view: 1 = X forces a win, 0 = draw with best
    play, -1 = O forces a win.
    """

    def __init__(self):
        self.win, self.no_loss = solve_all()

    @staticmethod
    def _share(x, o):
        x, o = Fraction(x), Fraction(o)
        if x < 0 or o < 0:
            raise ValueError("money can't be negative")
        if x + o == 0:
            return None
        return x / (x + o)

    def value(self, board, picker, x, o):
        """Result with best play, with `picker` about to choose a square."""
        share = self._share(x, o)
        if share is None:
            return plain_value(board, picker)
        if share > self.win.threshold(board, picker):
            return 1
        if share > self.no_loss.threshold(board, picker):
            return 0
        return -1

    def square_value(self, board, square, picker, x, o):
        """Result with best play once `square` has been put up for auction."""
        share = self._share(x, o)
        if share is None:
            return plain_value(place(board, square, picker), other(picker))
        if share > self.win.square_threshold(board, square, picker)[0]:
            return 1
        if share > self.no_loss.square_threshold(board, square, picker)[0]:
            return 0
        return -1

    # --- moves. Each is worked out from X's side; for O we swap the players.

    def _x_square(self, board, x, o):
        """Best square for X to put up, with X picking."""
        squares = open_squares(board)
        if self._share(x, o) is None:
            return max(squares, key=lambda sq: plain_value(place(board, sq, "X"), "O"))
        best = max(self.square_value(board, sq, "X", x, o) for sq in squares)
        goal = self.win if best == 1 else self.no_loss
        # Among the best squares, take the one that leaves X the most spare money
        return min((sq for sq in squares if self.square_value(board, sq, "X", x, o) == best),
                   key=lambda sq: goal.square_threshold(board, sq, "X")[0])

    def _x_bid(self, board, square, picker, x, o):
        """X's bid in dollars. If X can force a result, it is a bid that keeps
        that result whatever O bids. If not, it is the bid that comes closest."""
        x, o = Fraction(x), Fraction(o)
        share = self._share(x, o)
        if share is None or x == 0:
            return ZERO
        total = x + o

        if share > self.win.square_threshold(board, square, picker)[0]:
            goal = self.win
        else:
            goal = self.no_loss
        t_s, t_a, t_b = goal.square_threshold(board, square, picker)

        if share > t_s:
            low, high = goal.safe_bids(board, square, picker, share)
            if high == ZERO:
                return ZERO
            # Bids strictly between low and high keep X strictly above both
            # thresholds. low itself is fine when O winning can't hurt X.
            include_low = t_b == ZERO or share > t_b
            return simple_number_between(low * total, high * total, include_low)

        # X can't force this goal. Bid so that both outcomes leave X the same
        # fraction of what it would need; at x = T_s this is the one safe bid.
        if t_a >= t_b or t_b == ZERO:
            return ZERO
        bid = share * (ONE - t_a / t_b) * total
        return min(Fraction(round(bid * 100), 100), x)

    def choose_square(self, board, me, x, o):
        """Square for player `me` to auction when it is `me`'s turn to pick."""
        if me == "X":
            return self._x_square(board, x, o)
        return self._x_square(swap_players(board), o, x)

    def choose_bid(self, board, square, picker, me, x, o):
        """Sealed bid for player `me`, in dollars. It depends only on the
        position, never on the other player's bid."""
        if me == "X":
            return self._x_bid(board, square, picker, x, o)
        return self._x_bid(swap_players(board), square, other(picker), o, x)


# ---------------------------------------------------------------- checks

def check(win, no_loss):
    """Returns a list of problems (empty = all good)."""
    problems = []

    # X not losing is the same as O not winning with the roles swapped. This is
    # what makes every position decided: above T X forces the goal, below it O
    # stops X.
    for (board, picker), t in no_loss.memo.items():
        if t != ONE - win.threshold(swap_players(board), other(picker)):
            problems.append("complement: %s %s" % (board, picker))

    for solver in (win, no_loss):
        for (board, picker), t in list(solver.memo.items()):
            if any(solver.threshold(b, picker) != t for b in symmetries(board)):
                problems.append("symmetry broken: %s %s" % (board, picker))

            if game_over(board):
                continue
            # Safe bids should exist right at T_s and not just below it
            for sq in open_squares(board):
                t_s = solver.square_threshold(board, sq, picker)[0]
                if t_s == ONE:
                    continue
                if solver.safe_bids(board, sq, picker, t_s) is None:
                    problems.append("no safe bid at T_s: %s %s sq %d" % (board, picker, sq))
                below = t_s - Fraction(1, 10 ** 9)
                if t_s > ZERO and solver.safe_bids(board, sq, picker, below) is not None:
                    problems.append("safe bid below T_s: %s %s sq %d" % (board, picker, sq))
    return problems


# ---------------------------------------------------------------- csv output

def result_of(board):
    if winner(board):
        return winner(board)
    if EMPTY not in board:
        return "draw"
    return ""


def write_csv(win, no_loss, folder):
    """positions.csv: one row per (board, picker).
    squares.csv: one row per (board, picker, open square)."""
    if not os.path.isdir(folder):
        os.makedirs(folder)

    # Fewest moves first
    keys = sorted(set(win.memo) | set(no_loss.memo),
                  key=lambda k: (9 - k[0].count(EMPTY), k))

    positions_path = os.path.join(folder, "positions.csv")
    with open(positions_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["board", "picker", "result", "t_win", "t_no_loss",
                    "t_win_exact", "t_no_loss_exact",
                    "best_squares_win", "best_squares_no_loss"])
        for board, picker in keys:
            t_win = win.threshold(board, picker)
            t_no_loss = no_loss.threshold(board, picker)
            result = result_of(board)
            best_win = best_no_loss = ""
            if not result:
                best_win = " ".join(map(str, win.best_squares(board, picker)))
                best_no_loss = " ".join(map(str, no_loss.best_squares(board, picker)))
            w.writerow([board, picker, result, float(t_win), float(t_no_loss),
                        str(t_win), str(t_no_loss), best_win, best_no_loss])

    squares_path = os.path.join(folder, "squares.csv")
    with open(squares_path, "w", newline="") as f:
        w = csv.writer(f)
        header = ["board", "picker", "square"]
        for goal in ("win", "no_loss"):
            header += ["t_s_" + goal, "t_a_" + goal, "t_b_" + goal, "x_wants_to_lose_" + goal]
        w.writerow(header)
        for board, picker in keys:
            if game_over(board):
                continue
            for sq in open_squares(board):
                row = [board, picker, sq]
                for solver in (win, no_loss):
                    t_s, t_a, t_b = solver.square_threshold(board, sq, picker)
                    row += [float(t_s), float(t_a), float(t_b), t_a > t_b]
                w.writerow(row)

    return positions_path, squares_path


def main():
    parser = argparse.ArgumentParser(description="Solve continuous auction tic-tac-toe and run the checks.")
    parser.add_argument("--csv", metavar="FOLDER",
                        help="also write positions.csv and squares.csv into FOLDER")
    args = parser.parse_args()

    start = time.time()
    win, no_loss = solve_all()
    print("solved %d positions in %.1fs" % (len(win.memo), time.time() - start))

    problems = check(win, no_loss)
    if problems:
        print("checks FAILED:")
        for p in problems[:10]:
            print("  " + p)
        sys.exit(1)
    print("all checks passed: every position has a single threshold for each goal")

    if args.csv:
        print("wrote %s and %s" % write_csv(win, no_loss, args.csv))


if __name__ == "__main__":
    main()
