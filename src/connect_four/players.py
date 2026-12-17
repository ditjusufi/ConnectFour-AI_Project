"""The players and the difficulty levels.

Every player has the same method, choose_move(board, player) -> column (0-6), where
`player` is the disc (1 or 2) it plays with. RandomPlayer and RulePlayer are the baseline
players without search; MinimaxPlayer (ai.py) is the AI.
"""

import random

from .ai import DEFAULT_DEPTH, MinimaxPlayer
from .board import check_winner, copy_board, drop_piece, legal_moves

LEVELS = {"easy": 2, "medium": 4, "hard": 6}


class RandomPlayer:
    """Picks a random legal column. The seed makes the choices repeatable."""

    name = "RandomPlayer"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose_move(self, board, player):
        """Return a random legal column."""
        moves = legal_moves(board)
        if not moves:
            raise ValueError("No legal moves: the board is full.")
        return self.rng.choice(moves)


def winning_columns(board, player):
    """Sorted columns where `player` would win immediately."""
    columns = []
    for col in legal_moves(board):
        test_board = copy_board(board)
        drop_piece(test_board, col, player)
        if check_winner(test_board) == player:
            columns.append(col)
    return columns


class RulePlayer:
    """Plays by three fixed rules, in this order: win now, block the opponent's win now,
    otherwise a random legal column (seeded). With several winning or blocking columns,
    the lowest column is chosen.
    """

    name = "RulePlayer"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose_move(self, board, player):
        """Return the column chosen by the three rules."""
        moves = legal_moves(board)
        if not moves:
            raise ValueError("No legal moves: the board is full.")
        my_wins = winning_columns(board, player)
        if my_wins:
            return my_wins[0]
        opponent_wins = winning_columns(board, 3 - player)
        if opponent_wins:
            return opponent_wins[0]
        return self.rng.choice(moves)


def make_player(player_type, seed=None, depth=DEFAULT_DEPTH):
    """Create a player from its name: RandomPlayer, RulePlayer or MinimaxPlayer."""
    if player_type == "RandomPlayer":
        return RandomPlayer(seed)
    if player_type == "RulePlayer":
        return RulePlayer(seed)
    if player_type == "MinimaxPlayer":
        return MinimaxPlayer(depth)
    raise ValueError(f"Unknown player type: {player_type!r}")


def make_level_player(level):
    """The computer player of a difficulty level: easy, medium or hard."""
    if level not in LEVELS:
        raise ValueError(f"Unknown level {level!r}: choose easy, medium or hard.")
    return MinimaxPlayer(LEVELS[level])
