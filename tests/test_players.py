"""Tests for the baseline players in players.py."""

from src.connect_four.board import create_board, drop_piece, legal_moves
from src.connect_four.players import RandomPlayer, RulePlayer


def board_with(moves):
    """Build a board from a list of (column, player) drops."""
    board = create_board()
    for col, player in moves:
        drop_piece(board, col, player)
    return board


# ----------------------------------------------------------------- RulePlayer
def test_rule_player_plays_the_winning_move():
    # Player 1 has three in a row at the bottom in columns 0, 1, 2 -> column 3 wins.
    board = board_with([(0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (6, 2)])
    assert RulePlayer(seed=1).choose_move(board, 1) == 3


def test_rule_player_blocks_opponent_three_in_a_row():
    # Player 2 has three discs stacked in column 4 -> player 1 must block column 4.
    board = board_with([(0, 1), (4, 2), (1, 1), (4, 2), (6, 1), (4, 2)])
    assert RulePlayer(seed=1).choose_move(board, 1) == 4


def test_rule_player_blocks_horizontal_three():
    # Player 1 has columns 2, 3, 4 at the bottom; columns 1 and 5 would win.
    # Player 2 must block, and chooses the lowest column number: 1.
    board = board_with([(2, 1), (2, 2), (3, 1), (3, 2), (4, 1)])
    assert RulePlayer(seed=1).choose_move(board, 2) == 1


def test_rule_player_prefers_winning_over_blocking():
    # Player 1 can win in column 3 AND player 2 threatens to win in column 6.
    board = board_with([(0, 1), (6, 2), (1, 1), (6, 2), (2, 1), (6, 2)])
    assert RulePlayer(seed=1).choose_move(board, 1) == 3


def test_rule_player_chooses_lowest_column_when_several_moves_win():
    # Player 1 has columns 1, 2, 3 at the bottom -> both 0 and 4 win; expect 0.
    board = board_with([(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (6, 2)])
    assert RulePlayer(seed=1).choose_move(board, 1) == 0


def test_rule_player_without_win_or_block_plays_a_legal_repeatable_move():
    board = board_with([(3, 1)])
    first = [RulePlayer(seed=7).choose_move(board, 2) for _ in range(5)]
    second = [RulePlayer(seed=7).choose_move(board, 2) for _ in range(5)]
    assert first == second
    assert all(col in legal_moves(board) for col in first)


# ----------------------------------------------------------------- RandomPlayer
def test_random_player_only_picks_legal_columns():
    # Columns 0 and 6 are full.
    board = board_with([(0, 1 + i % 2) for i in range(6)] + [(6, 1 + i % 2) for i in range(6)])
    player = RandomPlayer(seed=3)
    for _ in range(100):
        assert player.choose_move(board, 1) in [1, 2, 3, 4, 5]


def test_random_player_same_seed_gives_same_moves():
    board = create_board()
    a, b = RandomPlayer(seed=42), RandomPlayer(seed=42)
    assert [a.choose_move(board, 1) for _ in range(20)] == [b.choose_move(board, 1) for _ in range(20)]
