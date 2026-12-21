"""
Play continuous auction tic-tac-toe against the computer.

    python3 play.py            # you'll be asked for your side, the money and who picks first
    python3 play.py --hints    # also show the result with best play after each auction

Money and bids can be any amount, like 12 or 12.5 or 0.375. Squares are
numbered as follows:

    1 | 2 | 3
    4 | 5 | 6
    7 | 8 | 9

"""

import argparse
import re
import time
from fractions import Fraction

from continuous_solver import AuctionTTT, EMPTY, START_BOARD, game_over, other, place, winner

RESULT = {1: "X can force a win", 0: "a draw", -1: "O can force a win"}

NUMBER = re.compile(r"^\d+(\.\d+)?$|^\.\d+$")


def money_text(amount):
    """Exact decimal for an amount of money: 12, 12.5, 0.375."""
    amount = Fraction(amount)
    for digits in range(13):
        scaled = amount * 10 ** digits
        if scaled.denominator == 1:
            if digits == 0:
                return "$%d" % scaled
            digits = max(digits, 2)   # $10.50 rather than $10.5
            text = "%d" % (amount * 10 ** digits)
            text = text.rjust(digits + 1, "0")
            return "$%s.%s" % (text[:-digits], text[-digits:])
    return "$%.6f" % float(amount)


def show(board, money):
    cells = [board[i] if board[i] != EMPTY else str(i + 1) for i in range(9)]
    rows = [" %s | %s | %s " % tuple(cells[r:r + 3]) for r in (0, 3, 6)]
    print()
    print("\n---+---+---\n".join(rows))
    total = money["X"] + money["O"]
    share = " (X has %.1f%% of the money)" % (100 * money["X"] / total) if total else ""
    print("\nX has %s, O has %s%s" % (money_text(money["X"]), money_text(money["O"]), share))


def ask_money(prompt, high=None):
    while True:
        text = input(prompt).strip().lstrip("$")
        if not NUMBER.match(text):
            print("  please type an amount like 10 or 12.5")
            continue
        amount = Fraction(text)
        if high is None or amount <= high:
            return amount
        print("  you only have %s" % money_text(high))


def ask_int(prompt, low, high):
    while True:
        text = input(prompt).strip()
        try:
            n = int(text)
        except ValueError:
            print("  please type a whole number")
            continue
        if low <= n <= high:
            return n
        print("  please choose a number from %d to %d" % (low, high))


def ask_side(prompt, default=None):
    hint = " [%s]" % default if default else ""
    while True:
        text = input("%s (X or O)%s: " % (prompt, hint)).strip().upper()
        if not text and default:
            return default
        if text in ("X", "O"):
            return text
        print("  please type X or O")


def ask_square(board):
    while True:
        sq = ask_int("Your pick: which square (1-9)? ", 1, 9) - 1
        if board[sq] == EMPTY:
            return sq
        print("  that square is taken")


def main():
    parser = argparse.ArgumentParser(description="Play continuous auction tic-tac-toe against the computer.")
    parser.add_argument("--hints", action="store_true",
                        help="show the result with best play after each auction")
    args = parser.parse_args()

    me = ask_side("Play as")
    money = {
        "X": ask_money("X's starting money: "),
        "O": ask_money("O's starting money: "),
    }
    first = ask_side("Who picks the first square", default="X")
    cpu = other(me)

    print("Solving every position ...", flush=True)
    start = time.time()
    game = AuctionTTT()
    print("done in %.1fs. You are %s; the computer is %s." % (time.time() - start, me, cpu))

    board, picker = START_BOARD, first
    if args.hints:
        print("With best play from here: %s." % RESULT[game.value(board, picker, money["X"], money["O"])])

    while not game_over(board):
        show(board, money)

        # 1. the picker chooses a square
        if picker == me:
            square = ask_square(board)
        else:
            square = game.choose_square(board, cpu, money["X"], money["O"])
            print("The computer puts square %d up for auction." % (square + 1))

        # 2. sealed bids: the computer's is fixed before you type yours
        cpu_bid = game.choose_bid(board, square, picker, cpu, money["X"], money["O"])
        if money[me] == 0:
            my_bid = Fraction(0)
            print("You have $0, so you bid $0.")
        else:
            my_bid = ask_money("Your sealed bid for square %d ($0-%s): "
                               % (square + 1, money_text(money[me]).lstrip("$")), money[me])
        bids = {me: my_bid, cpu: cpu_bid}
        print("Bids: you %s, computer %s." % (money_text(my_bid), money_text(cpu_bid)))

        # 3. higher bid wins and pays; ties go to the picker; the loser picks next
        if bids["X"] != bids["O"]:
            taker = "X" if bids["X"] > bids["O"] else "O"
        else:
            taker = picker
        money[taker] -= bids[taker]
        board = place(board, square, taker)
        picker = other(taker)
        who = "You win" if taker == me else "The computer wins"
        tie = " (tie goes to the picker)" if bids["X"] == bids["O"] else ""
        print("%s square %d%s." % (who, square + 1, tie))

        if args.hints and not game_over(board):
            print("With best play from here: %s." % RESULT[game.value(board, picker, money["X"], money["O"])])

    show(board, money)
    w = winner(board)
    if w is None:
        print("\nIt's a draw.")
    elif w == me:
        print("\nYou win!")
    else:
        print("\nThe computer wins.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nGame stopped.")
