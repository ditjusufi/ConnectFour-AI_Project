"""Tests for the game logic in board.py."""

import random

import pytest

from src.connect_four.board import (
    board_from_string, board_to_string, check_winner, create_board, drop_piece,
    format_board, is_draw, legal_moves,
)

# A full board (42 discs, 21 per player) with no four in a row anywhere.
DRAW_BOARD_ROWS = ["1122112", "2211221", "1122112", "2211221", "1122112", "2211221"]

# A real position from a random game: 41 discs, no winner yet, only column index 3 is open.
# Player 2 playing column 3 as the 42nd move makes four in a row vertically.
BEFORE_LAST_MOVE = "112012211221122212212111211122211222121211"


def board_from_rows(rows):
    return [[int(ch) for ch in row] for row in rows]


# ----------------------------------------------------------------- NORMAL
def test_horizontal_win_is_detected():
    board = create_board()
    for col in range(4):
        drop_piece(board, col, 1)
    assert check_winner(board) == 1


def test_vertical_win_is_detected():
    board = create_board()
    for _ in range(4):
        drop_piece(board, 6, 2)
    assert check_winner(board) == 2


def test_diagonal_win_going_up_to_the_right_is_detected():
    # / shape: (5,0) (4,1) (3,2) (2,3)
    board = create_board()
    for i in range(4):
        board[5 - i][i] = 1
    assert check_winner(board) == 1


def test_diagonal_win_going_down_to_the_right_is_detected():
    # \ shape: (2,2) (3,3) (4,4) (5,5)
    board = create_board()
    for i in range(4):
        board[2 + i][2 + i] = 2
    assert check_winner(board) == 2


def test_three_in_a_row_is_not_a_win():
    board = create_board()
    for col in range(3):
        drop_piece(board, col, 1)
    assert check_winner(board) == 0


def test_disc_falls_to_lowest_empty_row():
    board = create_board()
    assert drop_piece(board, 3, 1) == 5   # bottom row
    assert drop_piece(board, 3, 2) == 4   # on top of the first disc
    assert board[5][3] == 1 and board[4][3] == 2


def test_print_board_shows_columns_1_to_7():
    text = format_board(create_board())
    assert text.splitlines()[0] == " 1 2 3 4 5 6 7"


def test_board_string_round_trip():
    board = board_from_rows(DRAW_BOARD_ROWS)
    assert board_from_string(board_to_string(board)) == board
    assert len(board_to_string(board)) == 42


# ----------------------------------------------------------------- MISSING / ZERO
def test_empty_board_has_no_winner_seven_moves_and_is_not_draw():
    board = create_board()
    assert check_winner(board) == 0
    assert legal_moves(board) == [0, 1, 2, 3, 4, 5, 6]
    assert is_draw(board) is False


# ----------------------------------------------------------------- DUPLICATE / INVALID
def test_dropping_into_full_column_raises_value_error():
    board = create_board()
    for i in range(6):
        drop_piece(board, 0, 1 + i % 2)
    with pytest.raises(ValueError):
        drop_piece(board, 0, 1)


@pytest.mark.parametrize("bad_column", [-1, 7, 3.0, "3", None])
def test_dropping_into_invalid_column_raises_value_error(bad_column):
    with pytest.raises(ValueError):
        drop_piece(create_board(), bad_column, 1)


# ----------------------------------------------------------------- EDGE
def test_full_board_without_four_in_a_row_is_draw():
    board = board_from_rows(DRAW_BOARD_ROWS)
    assert legal_moves(board) == []
    assert check_winner(board) == 0
    assert is_draw(board) is True


def test_diagonal_win_touching_bottom_left_corner():
    board = create_board()
    for i in range(4):  # (5,0) is the bottom-left corner
        board[5 - i][i] = 1
    assert check_winner(board) == 1


def test_diagonal_win_touching_top_right_corner():
    board = create_board()
    for i in range(4):  # (0,6) is the top-right corner, line goes down-left
        board[i][6 - i] = 2
    assert check_winner(board) == 2


def test_win_made_by_the_last_42nd_move():
    board = board_from_string(BEFORE_LAST_MOVE)
    assert sum(cell != 0 for row in board for cell in row) == 41
    assert check_winner(board) == 0
    assert legal_moves(board) == [3]
    drop_piece(board, 3, 2)  # the 42nd move
    assert legal_moves(board) == []
    assert check_winner(board) == 2
    assert is_draw(board) is False  # full board, but it is a win, not a draw


def test_legal_moves_never_contains_a_full_column():
    rng = random.Random(0)
    for _ in range(50):  # 50 random games played until the board is full
        board = create_board()
        player = 1
        while legal_moves(board):
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
            for col in range(7):
                column_is_full = all(board[row][col] != 0 for row in range(6))
                assert (col in legal_moves(board)) == (not column_is_full)
