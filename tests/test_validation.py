"""Checking what a person types: validate_move, and the terminal game with bad input."""

import itertools
import sqlite3

import pytest

from src.connect_four import database, play_terminal
from src.connect_four.board import create_board, drop_piece, validate_move
from tests.helpers import board_with

ASK_NUMBER = "Please enter a column number from 1 to 7."


def outside(column):
    return f"Column {column} is outside the board. Please choose a column from 1 to 7."


@pytest.mark.parametrize("column, index", [("1", 0), (" 4 ", 3), (7, 6)], ids=["text_1", "spaces_4", "int_7"])
def test_columns_1_to_7_are_accepted(check, column, index):
    """Columns 1-7 are accepted as text (with spaces) or numbers and turned into 0-6."""
    check(validate_move(create_board(), column), (index, None))


@pytest.mark.parametrize("column, message", [
    pytest.param("a", "'a' is not a number. Please enter a number from 1 to 7.", id="letter"),
    pytest.param("3.5", "'3.5' is not a number. Please enter a number from 1 to 7.", id="decimal"),
    pytest.param("", ASK_NUMBER, id="empty"),
    pytest.param("   ", ASK_NUMBER, id="spaces"),
    pytest.param(None, ASK_NUMBER, id="none"),
    pytest.param(-1, outside(-1), id="minus_1"),
    pytest.param(0, outside(0), id="0"),
    pytest.param(8, outside(8), id="8"),
])
def test_bad_input_is_rejected_with_a_clear_message(check, column, message):
    """Letters, empty input and columns outside 1-7 get a clear message."""
    check(validate_move(create_board(), column), (None, message))


def test_full_column_is_rejected(check):
    """A move in a full column is rejected."""
    board = create_board()
    for i in range(6):
        drop_piece(board, 2, 1 + i % 2)
    check(validate_move(board, "3"), (None, "Column 3 is full. Please choose another column."))


def test_move_after_the_game_is_over_is_rejected(check):
    """No move is accepted after someone has four in a row."""
    check(validate_move(board_with([(c, 1) for c in range(4)]), "5"), (None, "The game is already over."))


def test_terminal_game_survives_bad_input_and_a_failed_save(check, tmp_path, monkeypatch, capsys):
    """The terminal game asks again after bad answers and still ends when saving fails."""
    def broken_create_database(*args, **kwargs):
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(database, "create_database", broken_create_database)
    menu = ["expert", "x", "easy", "maybe", "you"]
    moves = itertools.cycle(["a", "", "9", "0", "1", "2", "3", "4", "5", "6", "7"])
    answers = itertools.chain(menu, moves)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    game = play_terminal.play(db_path=tmp_path / "unused.db")
    out = capsys.readouterr().out
    check(game.is_over, True)
    check(out.count("Please type one of"), 3)
    check(["'a' is not a number" in out, outside(9) in out, ASK_NUMBER in out], [True, True, True])
    check("Warning: the game was not saved to the database (unable to open database file)." in out, True)


def test_terminal_game_quits_cleanly_on_q(check, tmp_path, monkeypatch, capsys):
    """Typing q stops the game without an error and without saving."""
    answers = iter(["easy", "you", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    check(play_terminal.play(db_path=tmp_path / "q.db"), None)
    check("Game stopped." in capsys.readouterr().out, True)
    check((tmp_path / "q.db").exists(), False)
