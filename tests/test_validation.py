"""Week 3 tests for validate_move (board.py) and the Game class (game.py)."""

import pytest

from src.connect_four.board import create_board, drop_piece, validate_move
from src.connect_four.game import Game

ASK_NUMBER = "Please enter a column number from 1 to 7."


def full_column_board(col=2):
    board = create_board()
    for i in range(6):
        drop_piece(board, col, 1 + i % 2)
    return board


# ----------------------------------------------------------------- NORMAL
@pytest.mark.parametrize("column, expected_index", [("1", 0), (" 4 ", 3), (7, 6)])
def test_validate_move_accepts_columns_1_to_7(column, expected_index):
    assert validate_move(create_board(), column) == (expected_index, None)


def test_game_switches_player_and_records_the_move():
    game = Game(starting_player=2)
    assert game.play("4", move_time_ms=12.5) is None
    assert game.current_player == 1
    assert game.moves == [{"move_number": 1, "player": 2, "column": 3, "row": 5, "move_time_ms": 12.5}]


def test_game_detects_win_and_highlights_four_cells():
    game = Game()
    for column in ["1", "2", "1", "2", "1", "2", "1"]:
        assert game.play(column) is None
    assert game.is_over and game.winner == 1
    assert game.winning_cells() == [(2, 0), (3, 0), (4, 0), (5, 0)]


# ----------------------------------------------------------------- INVALID
@pytest.mark.parametrize("column, message", [
    ("a", "'a' is not a number. Please enter a number from 1 to 7."),
    ("", ASK_NUMBER),
    ("   ", ASK_NUMBER),
    (None, ASK_NUMBER),
    (-1, "Column -1 is outside the board. Please choose a column from 1 to 7."),
    (0, "Column 0 is outside the board. Please choose a column from 1 to 7."),
    (8, "Column 8 is outside the board. Please choose a column from 1 to 7."),
    ("3.5", "'3.5' is not a number. Please enter a number from 1 to 7."),
])
def test_validate_move_rejects_bad_input_with_clear_message(column, message):
    assert validate_move(create_board(), column) == (None, message)


def test_validate_move_rejects_a_full_column():
    assert validate_move(full_column_board(2), "3") == (None, "Column 3 is full. Please choose another column.")


def test_validate_move_rejects_a_move_after_the_game_is_over():
    board = create_board()
    for col in range(4):
        drop_piece(board, col, 1)
    assert validate_move(board, "5") == (None, "The game is already over.")


def test_invalid_move_does_not_change_the_board_or_the_turn():
    game = Game()
    before = [row[:] for row in game.board]
    assert game.play("x") is not None
    assert game.board == before and game.current_player == 1 and game.moves == []


def test_game_with_invalid_starting_player_raises_value_error():
    with pytest.raises(ValueError):
        Game(starting_player=3)
