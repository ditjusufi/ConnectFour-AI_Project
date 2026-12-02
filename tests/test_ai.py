"""Week 3 tests for the AI player in ai.py."""

import random

import pytest

from src.connect_four.ai import (CENTER_DISC_SCORE, MinimaxPlayer, minimax, score_position)
from src.connect_four.board import (create_board, drop_piece, is_game_over, legal_moves)
from src.connect_four.players import RandomPlayer
from src.connect_four.run_matches import play_one_game


def board_with(moves):
    board = create_board()
    for col, player in moves:
        drop_piece(board, col, player)
    return board


# ----------------------------------------------------------------- NORMAL
def test_ai_plays_the_winning_move():
    # Player 1 has three discs stacked in column 0 -> column 0 wins.
    board = board_with([(0, 1), (3, 2), (0, 1), (3, 2), (0, 1), (6, 2)])
    assert MinimaxPlayer().choose_move(board, 1) == 0


def test_ai_blocks_opponent_three_in_a_row():
    # Player 2 has three discs stacked in column 6 -> player 1 must block column 6.
    board = board_with([(0, 1), (6, 2), (4, 1), (6, 2), (1, 1), (6, 2)])
    assert MinimaxPlayer().choose_move(board, 1) == 6


def test_ai_prefers_its_own_win_over_blocking():
    board = board_with([(0, 1), (6, 2), (0, 1), (6, 2), (0, 1), (6, 2)])
    assert MinimaxPlayer().choose_move(board, 1) == 0


def test_ai_on_empty_board_plays_the_centre_column():
    assert MinimaxPlayer().choose_move(create_board(), 1) == 3


def test_ai_always_returns_a_legal_column():
    rng = random.Random(7)
    ai = MinimaxPlayer()
    checked = 0
    while checked < 30:
        board = create_board()
        player = 1
        for _ in range(rng.randint(0, 30)):
            if is_game_over(board):
                break
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
        if is_game_over(board):
            continue
        assert ai.choose_move(board, player) in legal_moves(board)
        checked += 1


def test_full_game_ai_against_random_player_ends_with_a_valid_result():
    game, illegal = play_one_game(MinimaxPlayer(), RandomPlayer(seed=1), starting_player=2)
    assert game.is_over
    assert game.winner in (0, 1, 2)
    assert illegal == 0
    discs = sum(cell != 0 for row in game.board for cell in row)
    assert discs == len(game.moves)


def test_same_board_always_gives_the_same_ai_move():
    board = board_with([(3, 1), (2, 2), (3, 1), (4, 2)])
    moves = [MinimaxPlayer().choose_move(board, 1) for _ in range(3)]
    assert len(set(moves)) == 1


def test_score_of_empty_board_is_zero_and_centre_disc_counts():
    assert score_position(create_board(), 1) == 0
    board = board_with([(3, 1)])
    assert score_position(board, 1) == CENTER_DISC_SCORE


def test_faster_win_scores_higher_than_slower_win():
    won = board_with([(0, 1), (0, 1), (0, 1), (0, 1)])
    assert minimax(won, 3, -1e9, 1e9, True, 1) > minimax(won, 1, -1e9, 1e9, True, 1)


# ----------------------------------------------------------------- INVALID / EXCEPTIONAL
@pytest.mark.parametrize("bad_depth", [0, -1, "4", 2.5, None])
def test_minimax_player_with_depth_below_1_or_not_a_number_raises_value_error(bad_depth):
    with pytest.raises(ValueError):
        MinimaxPlayer(depth=bad_depth)


def test_ai_with_only_one_legal_column_plays_that_column():
    rows = ["1122112", "2211221", "1122112", "2211221", "1122112", "2211221"]
    board = [[int(ch) for ch in row] for row in rows]
    board[0][5] = 0  # only column 5 is open, and nobody has won
    assert legal_moves(board) == [5]
    assert MinimaxPlayer().choose_move(board, 1) == 5


def test_ai_on_a_full_board_raises_value_error():
    rows = ["1122112", "2211221", "1122112", "2211221", "1122112", "2211221"]
    board = [[int(ch) for ch in row] for row in rows]
    with pytest.raises(ValueError):
        MinimaxPlayer().choose_move(board, 1)
