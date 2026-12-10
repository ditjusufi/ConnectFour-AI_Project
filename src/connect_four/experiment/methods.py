"""The four methods of the experiment. MinimaxPlayer itself is not changed, only its depth."""

from ..ai import MinimaxPlayer
from ..players import RandomPlayer, RulePlayer

METHODS = {"RulePlayer": None, "Minimax d2": 2, "Minimax d4": 4, "Minimax d6": 6}  # name -> depth
MINIMAX_METHODS = [name for name, depth in METHODS.items() if depth is not None]
RANDOM = "RandomPlayer"


def make_method(method, seed=None):
    """Create the player of a method. RulePlayer and RandomPlayer use the seed."""
    if method == RANDOM:
        return RandomPlayer(seed)
    if METHODS[method] is None:
        return RulePlayer(seed)
    return MinimaxPlayer(METHODS[method])


def depth_of(method):
    return METHODS.get(method)


def player_type(method):
    """Class name stored in games.player1_type / player2_type."""
    return type(make_method(method)).__name__
