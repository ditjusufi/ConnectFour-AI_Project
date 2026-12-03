"""Week 4 tests for the tactical puzzles (data/puzzles.json and puzzles.py)."""

import copy
import json

import pytest

from src.connect_four.board import check_winner, copy_board, drop_piece, legal_moves
from src.connect_four.evaluation import puzzles
from src.connect_four.evaluation.puzzles import (
    CATEGORIES, PLAYER_NUMBERS, load_puzzles, parse_board, validate_puzzle,
)

VALID = {"id": "T1", "category": "win_now", "to_move": "X", "correct_columns": [4],
         "board": [".......", ".......", ".......", ".......", "OO.....", "XXX...O"],
         "explanation": "test"}


def changed(**fields):
    puzzle = copy.deepcopy(VALID)
    puzzle.update(fields)
    return puzzle


def all_puzzles():
    with open(puzzles.PUZZLES_PATH, encoding="utf-8") as file:
        return json.load(file)


def immediate_wins(board, player):
    wins = []
    for col in legal_moves(board):
        test = copy_board(board)
        drop_piece(test, col, player)
        if check_winner(test) == player:
            wins.append(col + 1)
    return wins


# ----------------------------------------------------------------- VALIDATION
def test_valid_puzzle_has_no_problems():
    assert validate_puzzle(VALID) == []


def test_puzzle_with_floating_disc_is_rejected():
    puzzle = changed(board=[".......", ".......", ".......", "X......", ".......", "OO....X"])
    assert "T1: a disc is floating (it has an empty cell below it)" in validate_puzzle(puzzle)


def test_puzzle_with_wrong_disc_counts_is_rejected():
    puzzle = changed(board=[".......", ".......", ".......", ".......", "X......", "XXX...O"])
    problems = validate_puzzle(puzzle)
    assert any("wrong disc counts" in p and "X to move has 4 discs, the opponent has 1" in p for p in problems)


def test_puzzle_that_is_already_won_is_rejected():
    puzzle = changed(board=[".......", ".......", ".......", "O......", "OO.....", "XXXX..O"],
                     to_move="O", correct_columns=[5])
    assert "T1: the game is already over (someone already has four in a row)" in validate_puzzle(puzzle)


def test_puzzle_with_unknown_category_is_rejected():
    assert validate_puzzle(changed(category="win_later")) == ["T1: unknown category 'win_later'"]


def test_puzzle_with_correct_column_in_a_full_column_is_rejected():
    puzzle = changed(board=["X......", "O......", "X......", "O......", "XO.....", "XOO...."],
                     to_move="X", correct_columns=[1])
    assert any("correct column 1 is not a legal move" in p for p in validate_puzzle(puzzle))


def test_puzzle_with_missing_field_is_rejected():
    puzzle = changed()
    del puzzle["explanation"]
    assert validate_puzzle(puzzle) == ["T1: missing field(s) explanation"]


def test_invalid_puzzles_are_skipped_with_a_message(tmp_path, capsys):
    path = tmp_path / "puzzles.json"
    path.write_text(json.dumps([VALID, changed(id="T2", category="nonsense")]), encoding="utf-8")
    valid, problems = load_puzzles(path)
    assert [p["id"] for p in valid] == ["T1"]
    assert "Skipped invalid puzzle - T2: unknown category 'nonsense'" in capsys.readouterr().out


# ----------------------------------------------------------------- DATA INTEGRITY
def test_all_puzzles_in_the_file_are_valid_and_cover_every_category():
    data = all_puzzles()
    assert len(data) == 20
    assert all(validate_puzzle(p) == [] for p in data)
    assert {p["category"] for p in data} == set(CATEGORIES)
    assert len({p["id"] for p in data}) == len(data)


@pytest.mark.parametrize("puzzle", all_puzzles(), ids=lambda p: p["id"])
def test_every_puzzle_has_at_least_one_correct_column_that_is_legal(puzzle):
    legal = [col + 1 for col in legal_moves(parse_board(puzzle["board"]))]
    assert puzzle["correct_columns"]
    assert all(col in legal for col in puzzle["correct_columns"])


def test_win_and_block_puzzles_have_the_right_answer():
    for puzzle in all_puzzles():
        board, me = parse_board(puzzle["board"]), PLAYER_NUMBERS[puzzle["to_move"]]
        if puzzle["category"] in ("win_now", "win_before_block"):
            assert puzzle["correct_columns"] == immediate_wins(board, me), puzzle["id"]
        if puzzle["category"] == "block_now":
            assert immediate_wins(board, me) == [], puzzle["id"]
            assert puzzle["correct_columns"] == immediate_wins(board, 3 - me), puzzle["id"]
        if puzzle["category"] == "win_before_block":
            assert immediate_wins(board, 3 - me), puzzle["id"]


def test_puzzle_results_are_the_same_every_run():
    first = puzzles.solve_puzzles(all_puzzles()[:6], tries=20)
    second = puzzles.solve_puzzles(all_puzzles()[:6], tries=20)
    assert first == second
