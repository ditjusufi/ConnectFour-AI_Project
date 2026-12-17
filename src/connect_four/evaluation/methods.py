"""The methods that can be evaluated: RandomPlayer, RulePlayer and "Minimax dN" (MinimaxPlayer, depth N)."""

import re

from ..players import make_player

BASE_PLAYERS = ["RandomPlayer", "RulePlayer"]
NOT_APPLICABLE = "not applicable"


def minimax_name(depth):
    """For example 'Minimax d4'."""
    return f"Minimax d{depth}"


def depth_of(method):
    """The search depth of a Minimax method, or None for RandomPlayer and RulePlayer."""
    found = re.fullmatch(r"Minimax d(\d+)", method)
    return int(found.group(1)) if found else None


def check_method(method):
    """Raise ValueError if the method name is not known."""
    depth = depth_of(method)
    if method not in BASE_PLAYERS and (depth is None or depth < 1):
        raise ValueError(f"Unknown method {method!r}: use RandomPlayer, RulePlayer or 'Minimax dN' (N >= 1).")


def is_minimax(method):
    return depth_of(method) is not None


def make_method(method, seed=None):
    """Create the player of a method. RandomPlayer and RulePlayer use the seed; Minimax has no randomness."""
    check_method(method)
    if is_minimax(method):
        return make_player("MinimaxPlayer", depth=depth_of(method))
    return make_player(method, seed=seed)


def player_type(method):
    """The class name stored in games.player1_type / player2_type."""
    return "MinimaxPlayer" if is_minimax(method) else method
