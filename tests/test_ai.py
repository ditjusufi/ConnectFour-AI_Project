"""The Minimax search (ai.py) and the helper searches used by the evaluation."""

import json
import random

import pytest

from src.connect_four.ai import CENTER_DISC_SCORE, MinimaxPlayer, minimax, score_position
from src.connect_four.board import board_from_rows, create_board, drop_piece, is_game_over, legal_moves
from src.connect_four.database import DATA_DIR
from src.connect_four.evaluation.failures import forced_win_plies
from src.connect_four.evaluation.openings import play_opening
from src.connect_four.evaluation.puzzles import PLAYER_NUMBERS
from src.connect_four.evaluation.uci import best_move_and_score
from tests.helpers import board_with, draw_board, raised

PUZZLES = {p["id"]: p for p in json.loads((DATA_DIR / "puzzles.json").read_text(encoding="utf-8"))}
WINNING_PUZZLES = ["P01", "P02", "P03", "P07", "P08", "P09"]


@pytest.mark.parametrize("moves, column", [
    pytest.param([(0, 1), (3, 2), (0, 1), (3, 2), (0, 1), (6, 2)], 0, id="plays_its_winning_move"),
    pytest.param([(0, 1), (6, 2), (4, 1), (6, 2), (1, 1), (6, 2)], 6, id="blocks_three_in_a_row"),
    pytest.param([(0, 1), (6, 2), (0, 1), (6, 2), (0, 1), (6, 2)], 0, id="prefers_winning_over_blocking"),
    pytest.param([], 3, id="centre_on_empty_board"),
])
def test_ai_chooses_the_right_column(check, moves, column):
    """The AI (depth 4) wins when it can, blocks a win, and starts in the centre."""
    check(MinimaxPlayer().choose_move(board_with(moves), 1), column)


def test_ai_always_returns_a_legal_column(check):
    """On 30 seeded random positions the AI always returns a legal column."""
    rng, ai, illegal, checked = random.Random(7), MinimaxPlayer(), 0, 0
    while checked < 30:
        board, player = create_board(), 1
        for _ in range(rng.randint(0, 30)):
            if is_game_over(board):
                break
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
        if is_game_over(board):
            continue
        illegal += ai.choose_move(board, player) not in legal_moves(board)
        checked += 1
    check((checked, illegal), (30, 0))


def test_same_board_always_gives_the_same_move(check):
    """The AI has no randomness: the same board gives the same move."""
    board = board_with([(3, 1), (2, 2), (3, 1), (4, 2)])
    check(len({MinimaxPlayer().choose_move(board, 1) for _ in range(3)}), 1)


def test_score_of_empty_board_and_centre_disc(check):
    """The empty board scores 0; one disc in the centre scores CENTER_DISC_SCORE."""
    check(score_position(create_board(), 1), 0)
    check(score_position(board_with([(3, 1)]), 1), CENTER_DISC_SCORE)


def test_faster_win_scores_higher_than_slower_win(check):
    """A win found with more depth left scores higher, so the AI prefers the fastest win."""
    won = board_with([(0, 1)] * 4)
    check(minimax(won, 3, -1e9, 1e9, True, 1) > minimax(won, 1, -1e9, 1e9, True, 1), True)


@pytest.mark.parametrize("bad_depth", [0, -1, "4", 2.5, None], ids=["0", "minus_1", "text", "float", "none"])
def test_depth_below_1_or_not_a_number_raises_value_error(check, bad_depth):
    """MinimaxPlayer only accepts a whole number depth of at least 1."""
    check(raised(lambda: MinimaxPlayer(depth=bad_depth)), "ValueError")


def test_ai_with_one_legal_column_plays_it(check):
    """With only column index 5 open the AI plays it."""
    board = draw_board()
    board[0][5] = 0
    check((legal_moves(board), MinimaxPlayer().choose_move(board, 1)), ([5], 5))


def test_ai_on_a_full_board_raises_value_error(check):
    """There is no move on a full board."""
    check(raised(lambda: MinimaxPlayer().choose_move(draw_board(), 1)), "ValueError")


@pytest.mark.parametrize("puzzle_id", WINNING_PUZZLES)
@pytest.mark.parametrize("depth", [4, 6], ids=["d4", "d6"])
def test_depth_4_and_6_choose_a_winning_move_in_the_win_puzzles(check, puzzle_id, depth):
    """In the win_now and win_before_block puzzles depth 4 and depth 6 play a winning column."""
    puzzle = PUZZLES[puzzle_id]
    column = MinimaxPlayer(depth).choose_move(board_from_rows(puzzle["board"]), PLAYER_NUMBERS[puzzle["to_move"]])
    check(column + 1 in puzzle["correct_columns"], True)


def test_evaluation_search_picks_the_same_column_as_the_ai(check):
    """best_move_and_score (UCI evaluation) is the same search as MinimaxPlayer.choose_move."""
    rng, different = random.Random(3), 0
    for _ in range(15):
        board, player = create_board(), 1
        for _ in range(rng.randint(0, 12)):
            if is_game_over(board):
                break
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
        if not is_game_over(board):
            different += best_move_and_score(board, player, 4)[0] != MinimaxPlayer().choose_move(board, player)
    check(different, 0)


def test_forced_win_is_counted_in_plies(check):
    """The failure analysis finds a win in 1 ply, and no forced win on the empty board."""
    check(forced_win_plies(play_opening([1, 1, 2, 2, 3, 3]), 1, 6), 1)
    check(forced_win_plies(play_opening([]), 1, 6), None)
