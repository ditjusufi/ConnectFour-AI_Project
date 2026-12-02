"""Baseline players for Connect Four. There is no AI and no search here.

Every player has the same method:
    choose_move(board, player) -> column (0-6)
where `player` is the number (1 or 2) of the disc this player is using.
"""

import random

from .ai import DEFAULT_DEPTH, MinimaxPlayer
from .board import check_winner, copy_board, drop_piece, legal_moves


class RandomPlayer:
    """Picks a random legal column. The seed makes the choices repeatable."""

    name = "RandomPlayer"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose_move(self, board, player):
        moves = legal_moves(board)
        if not moves:
            raise ValueError("No legal moves: the board is full.")
        return self.rng.choice(moves)


def winning_columns(board, player):
    """Return the sorted list of columns where `player` would win immediately."""
    columns = []
    for col in legal_moves(board):
        test_board = copy_board(board)
        drop_piece(test_board, col, player)
        if check_winner(test_board) == player:
            columns.append(col)
    return columns


class RulePlayer:
    """Plays by three fixed rules, checked in this order:

    1. If I can win in one move, play it.
    2. If the opponent can win in one move, block that column.
    3. Otherwise play a random legal column (seeded).

    When several columns win (or block), the lowest column number is chosen,
    so the result is predictable.
    """

    name = "RulePlayer"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose_move(self, board, player):
        moves = legal_moves(board)
        if not moves:
            raise ValueError("No legal moves: the board is full.")
        opponent = 3 - player  # 1 -> 2, 2 -> 1

        # Rule 1: win now.
        my_wins = winning_columns(board, player)
        if my_wins:
            return my_wins[0]

        # Rule 2: block the opponent's immediate win.
        opponent_wins = winning_columns(board, opponent)
        if opponent_wins:
            return opponent_wins[0]

        # Rule 3: random legal move.
        return self.rng.choice(moves)


def make_player(player_type, seed=None, depth=DEFAULT_DEPTH):
    """Create a player from its name ("RandomPlayer", "RulePlayer" or "MinimaxPlayer")."""
    if player_type == "RandomPlayer":
        return RandomPlayer(seed)
    if player_type == "RulePlayer":
        return RulePlayer(seed)
    if player_type == "MinimaxPlayer":
        return MinimaxPlayer(depth)
    raise ValueError(f"Unknown player type: {player_type!r}")
