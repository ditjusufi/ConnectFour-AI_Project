"""The players without search (RandomPlayer, RulePlayer) and the difficulty levels."""

import pytest

from src.connect_four.board import create_board, legal_moves
from src.connect_four.players import LEVELS, RandomPlayer, RulePlayer, make_level_player, make_player
from tests.helpers import board_with, raised


@pytest.mark.parametrize("moves, player, column", [
    pytest.param([(0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (6, 2)], 1, 3, id="plays_its_winning_move"),
    pytest.param([(0, 1), (4, 2), (1, 1), (4, 2), (6, 1), (4, 2)], 1, 4, id="blocks_three_stacked"),
    pytest.param([(2, 1), (2, 2), (3, 1), (3, 2), (4, 1)], 2, 1, id="blocks_horizontal_lowest_column"),
    pytest.param([(0, 1), (6, 2), (1, 1), (6, 2), (2, 1), (6, 2)], 1, 3, id="prefers_winning_over_blocking"),
    pytest.param([(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (6, 2)], 1, 0, id="lowest_of_two_winning_columns"),
])
def test_rule_player_wins_or_blocks(check, moves, player, column):
    """RulePlayer wins if it can, otherwise blocks, and picks the lowest column when there are several."""
    check(RulePlayer(seed=1).choose_move(board_with(moves), player), column)


def test_rule_player_without_win_or_block_plays_a_legal_repeatable_move(check):
    """Without a win or a block RulePlayer plays a random legal column, the same for the same seed."""
    board = board_with([(3, 1)])
    first = [RulePlayer(seed=7).choose_move(board, 2) for _ in range(5)]
    second = [RulePlayer(seed=7).choose_move(board, 2) for _ in range(5)]
    check(first, second)
    check(all(col in legal_moves(board) for col in first), True)


def test_random_player_only_picks_legal_columns(check):
    """With columns 1 and 7 full, RandomPlayer only picks the other columns."""
    board = board_with([(0, 1 + i % 2) for i in range(6)] + [(6, 1 + i % 2) for i in range(6)])
    player = RandomPlayer(seed=3)
    check({player.choose_move(board, 1) for _ in range(100)} <= {1, 2, 3, 4, 5}, True)


def test_random_player_with_the_same_seed_gives_the_same_moves(check):
    """Two RandomPlayers with the same seed choose the same 20 moves."""
    a, b = RandomPlayer(seed=42), RandomPlayer(seed=42)
    check([a.choose_move(create_board(), 1) for _ in range(20)], [b.choose_move(create_board(), 1) for _ in range(20)])


@pytest.mark.parametrize("level, depth", [("easy", 2), ("medium", 4), ("hard", 6)])
def test_each_level_is_a_minimax_player_with_its_depth(check, level, depth):
    """The levels are Minimax depth 2 (easy), 4 (medium) and 6 (hard)."""
    player = make_level_player(level)
    check((player.name, player.depth, LEVELS[level]), ("MinimaxPlayer", depth, depth))


@pytest.mark.parametrize("make", [lambda: make_level_player("expert"), lambda: make_player("SmartPlayer")],
                         ids=["unknown_level", "unknown_player"])
def test_unknown_level_or_player_raises_value_error(check, make):
    """An unknown level or player type is refused with ValueError."""
    check(raised(make), "ValueError")
