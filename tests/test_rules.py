"""Rules of the game: board.py and the Game class in game.py."""

import random

import pytest

from src.connect_four.ai import MinimaxPlayer
from src.connect_four.board import (board_from_rows, board_from_string, board_to_rows, board_to_string,
                                    check_winner, create_board, drop_piece, format_board,
                                    has_floating_disc, is_draw, legal_moves)
from src.connect_four.game import Game, play_game, replay
from src.connect_four.players import RandomPlayer
from tests.helpers import board_with, discs, draw_board, raised

BEFORE_LAST_MOVE = "112012211221122212212111211122211222121211"


def line(cells, player):
    board = create_board()
    for row, col in cells:
        board[row][col] = player
    return board


@pytest.mark.parametrize("board, winner", [
    pytest.param(board_with([(c, 1) for c in range(4)]), 1, id="horizontal"),
    pytest.param(board_with([(6, 2)] * 4), 2, id="vertical"),
    pytest.param(line([(5, 1), (4, 2), (3, 3), (2, 4)], 1), 1, id="diagonal_up_right"),
    pytest.param(line([(2, 2), (3, 3), (4, 4), (5, 5)], 2), 2, id="diagonal_down_right"),
    pytest.param(line([(5, 0), (4, 1), (3, 2), (2, 3)], 1), 1, id="diagonal_bottom_left_corner"),
    pytest.param(line([(0, 6), (1, 5), (2, 4), (3, 3)], 2), 2, id="diagonal_top_right_corner"),
    pytest.param(board_with([(c, 1) for c in range(3)]), 0, id="three_is_not_a_win"),
])
def test_four_in_a_row_is_detected(check, board, winner):
    """check_winner finds four in a row in every direction, also at the corners, and not three."""
    check(check_winner(board), winner)


def test_disc_falls_to_the_lowest_empty_row(check):
    """A dropped disc lands on the bottom row, the next one on top of it."""
    board = create_board()
    check((drop_piece(board, 3, 1), drop_piece(board, 3, 2)), (5, 4))
    check((board[5][3], board[4][3]), (1, 2))


def test_empty_board(check):
    """An empty board has no winner, 7 legal moves and is not a draw."""
    board = create_board()
    check((check_winner(board), legal_moves(board), is_draw(board)), (0, [0, 1, 2, 3, 4, 5, 6], False))


def test_full_board_without_four_in_a_row_is_a_draw(check):
    """A full board without four in a row: no legal moves, no winner, a draw."""
    board = draw_board()
    check((legal_moves(board), check_winner(board), is_draw(board)), ([], 0, True))


def test_win_made_by_the_last_42nd_move(check):
    """The 42nd move can win: a full board with four in a row is a win, not a draw."""
    board = board_from_string(BEFORE_LAST_MOVE)
    check((discs(board), check_winner(board), legal_moves(board)), (41, 0, [3]))
    drop_piece(board, 3, 2)
    check((legal_moves(board), check_winner(board), is_draw(board)), ([], 2, False))


def test_dropping_into_a_full_column_raises_value_error(check):
    """A seventh disc in a column raises ValueError."""
    board = board_with([(0, 1 + i % 2) for i in range(6)])
    check(raised(lambda: drop_piece(board, 0, 1)), "ValueError")


@pytest.mark.parametrize("bad_column", [-1, 7, 3.0, "3", None], ids=["minus_1", "7", "float", "text", "none"])
def test_dropping_into_an_invalid_column_raises_value_error(check, bad_column):
    """drop_piece accepts only the integers 0-6 as column."""
    check(raised(lambda: drop_piece(create_board(), bad_column, 1)), "ValueError")


def test_legal_moves_never_contains_a_full_column(check):
    """In 50 seeded random games legal_moves never lists a full column."""
    rng, violations = random.Random(0), 0
    for _ in range(50):
        board, player = create_board(), 1
        while legal_moves(board):
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
            violations += sum(board[0][col] != 0 for col in legal_moves(board))
    check(violations, 0)


def test_board_text_and_string_formats_round_trip(check):
    """A board survives the 42-digit string and the 6-row text format unchanged."""
    board = draw_board()
    check(len(board_to_string(board)), 42)
    check(board_from_string(board_to_string(board)), board)
    check(board_from_rows(board_to_rows(board)), board)
    check(format_board(create_board()).splitlines()[0], " 1 2 3 4 5 6 7")


def test_floating_disc_is_found(check):
    """has_floating_disc finds a disc with an empty cell below it."""
    board = create_board()
    board[3][0] = 1
    check((has_floating_disc(board), has_floating_disc(board_with([(0, 1)]))), (True, False))


def test_game_switches_player_and_records_the_move(check):
    """Game.play records the move (0-based column and row) and gives the turn to the other player."""
    game = Game(starting_player=2)
    check(game.play("4", move_time_ms=12.5), None)
    check(game.current_player, 1)
    check(game.moves, [{"move_number": 1, "player": 2, "column": 3, "row": 5, "move_time_ms": 12.5}])


def test_game_detects_a_win_and_its_four_cells(check):
    """After four in column 1 the game is over, player 1 wins and the four cells are returned."""
    game = Game()
    for column in ["1", "2", "1", "2", "1", "2", "1"]:
        game.play(column)
    check((game.is_over, game.winner), (True, 1))
    check(game.winning_cells(), [(2, 0), (3, 0), (4, 0), (5, 0)])


def test_invalid_move_does_not_change_the_board_or_the_turn(check):
    """A rejected move leaves the board, the turn and the move list as they were."""
    game = Game()
    before = [row[:] for row in game.board]
    check(game.play("x") is not None, True)
    check((game.board == before, game.current_player, game.moves), (True, 1, []))


def test_game_with_an_invalid_starting_player_raises_value_error(check):
    """Only player 1 or 2 can start."""
    check(raised(lambda: Game(starting_player=3)), "ValueError")


def test_full_game_minimax_against_random_ends_with_a_valid_result(check):
    """play_game: Minimax vs RandomPlayer ends with a valid winner and one disc per move."""
    game, illegal = play_game({1: MinimaxPlayer(), 2: RandomPlayer(seed=1)}, starting_player=2)
    check((game.is_over, game.winner in (0, 1, 2), illegal), (True, True, 0))
    check(discs(game.board), len(game.moves))


def test_illegal_column_of_a_player_is_counted_and_not_played(check):
    """play_game stops at an illegal column, counts it and does not play it."""
    class CheatingPlayer(RandomPlayer):
        def choose_move(self, board, player):
            return 9

    game, illegal = play_game({1: MinimaxPlayer(depth=1), 2: CheatingPlayer()}, starting_player=2)
    check((illegal, game.moves), (1, []))


def test_replay_finds_the_first_bad_stored_move(check):
    """replay() plays stored moves again and returns the first one that cannot be played."""
    good = [{"player": 1 + i % 2, "column_played": i % 2} for i in range(6)]
    game, bad = replay(1, good)
    check((len(game.moves), bad), (6, None))
    too_many = [{"player": 1 + i % 2, "column_played": 0} for i in range(7)]
    check(replay(1, too_many)[1], too_many[6])
    wrong_turn = [{"player": 1, "column_played": 0}, {"player": 1, "column_played": 1}]
    check(replay(1, wrong_turn)[1], wrong_turn[1])
