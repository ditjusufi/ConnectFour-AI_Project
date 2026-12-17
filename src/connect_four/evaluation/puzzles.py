"""Tactical puzzles: small hand-made positions with a known correct move (data/puzzles.json).

Boards are 6 strings (top row first) of '.', 'X' (player 1) and 'O' (player 2); columns are
numbered 1-7 as on screen. Every puzzle is checked first; invalid puzzles are skipped with a
clear message. A Minimax method has no randomness and gets one try. RulePlayer and RandomPlayer
get `tries` tries with the seeds seed, seed + 1, ..., because one seed could be lucky or unlucky.
"""

import json

from ..board import COLS, ROWS, board_from_rows, check_winner, has_floating_disc, is_full, legal_moves
from .methods import is_minimax, make_method
from .metrics import mean, percentage, rounded

CATEGORIES = ["win_now", "block_now", "win_before_block", "avoid_under_threat",
              "double_threat", "only_legal_column", "near_full_board"]
REQUIRED_KEYS = ["id", "category", "board", "to_move", "correct_columns", "explanation"]
PLAYER_NUMBERS = {"X": 1, "O": 2}


def validate_puzzle(puzzle):
    """A list of problems with this puzzle (an empty list means it is valid)."""
    name = puzzle.get("id", "puzzle without id")
    missing = [key for key in REQUIRED_KEYS if key not in puzzle]
    if missing:
        return [f"{name}: missing field(s) {', '.join(missing)}"]
    problems = []
    if puzzle["category"] not in CATEGORIES:
        problems.append(f"{name}: unknown category '{puzzle['category']}'")
    if puzzle["to_move"] not in PLAYER_NUMBERS:
        problems.append(f"{name}: to_move must be 'X' or 'O', got '{puzzle['to_move']}'")
    rows = puzzle["board"]
    if len(rows) != ROWS or any(len(row) != COLS or set(row) - set(".XO") for row in rows):
        problems.append(f"{name}: the board must be 6 rows of 7 characters from '.', 'X', 'O'")
    if problems:
        return problems

    board = board_from_rows(rows)
    mover = PLAYER_NUMBERS[puzzle["to_move"]]
    mine = sum(cell == mover for row in board for cell in row)
    theirs = sum(cell == 3 - mover for row in board for cell in row)
    if mine not in (theirs, theirs - 1):
        problems.append(f"{name}: wrong disc counts ({puzzle['to_move']} to move has {mine} discs, "
                        f"the opponent has {theirs}; the player to move must have the same or one fewer)")
    if has_floating_disc(board):
        problems.append(f"{name}: a disc is floating (it has an empty cell below it)")
    if check_winner(board):
        problems.append(f"{name}: the game is already over (someone already has four in a row)")
    elif is_full(board):
        problems.append(f"{name}: the game is already over (the board is full)")
    legal = [col + 1 for col in legal_moves(board)]
    if not puzzle["correct_columns"]:
        problems.append(f"{name}: there is no correct column")
    for col in puzzle["correct_columns"]:
        if col not in legal:
            problems.append(f"{name}: correct column {col} is not a legal move (legal: {legal})")
    return problems


def load_puzzles(path, verbose=True):
    """Read the puzzles and skip the invalid ones. Returns (valid puzzles, problems)."""
    with open(path, encoding="utf-8") as file:
        puzzles = json.load(file)
    valid, all_problems = [], []
    for puzzle in puzzles:
        problems = validate_puzzle(puzzle)
        all_problems.extend(problems)
        if problems and verbose:
            for problem in problems:
                print(f"Skipped invalid puzzle - {problem}")
        if not problems:
            valid.append(puzzle)
    return valid, all_problems


def try_method(method, board, player, correct, tries, seed):
    """Ask the method `tries` times (seeds seed, seed + 1, ...) for a move.

    Returns (chosen column, correct, success %). If every try picks the same column, that
    column and yes/no are shown; otherwise "varies" and the number of correct tries.
    """
    chosen = [make_method(method, seed + i).choose_move(board, player) + 1 for i in range(tries)]
    hits = sum(col in correct for col in chosen)
    success = rounded(percentage(hits, tries))
    if len(set(chosen)) == 1:
        return chosen[0], "yes" if hits else "no", success
    return f"varies ({tries} tries)", f"{hits}/{tries}", success


def solve_puzzles(puzzles, methods, tries, seed):
    """One row per puzzle per method."""
    rows = []
    for puzzle in puzzles:
        board = board_from_rows(puzzle["board"])
        player = PLAYER_NUMBERS[puzzle["to_move"]]
        correct = puzzle["correct_columns"]
        for method in methods:
            n = 1 if is_minimax(method) else tries
            chosen, is_correct, success = try_method(method, board, player, correct, n, seed)
            rows.append({"puzzle_id": puzzle["id"], "category": puzzle["category"], "method": method,
                         "correct_columns": " ".join(map(str, correct)), "chosen_column": chosen,
                         "correct": is_correct, "success_pct": success})
    return rows


def summarize(rows, methods):
    """% solved per method, per category and for all puzzles together ("all")."""
    summary = []
    for method in methods:
        mine = [r for r in rows if r["method"] == method]
        for category in CATEGORIES + ["all"]:
            group = [r for r in mine if category in ("all", r["category"])]
            if group:
                summary.append({"method": method, "category": category, "puzzles": len(group),
                                "solved_pct": rounded(mean(r["success_pct"] for r in group))})
    return summary


def format_summary(puzzles, rows, summary, methods):
    if not puzzles:
        return "No data"
    lines = [f"Puzzles: {len(puzzles)} valid", f"{'category':<20}" + "".join(f"{m:>14}" for m in methods)]
    for category in CATEGORIES + ["all"]:
        values = {s["method"]: s["solved_pct"] for s in summary if s["category"] == category}
        if values:
            lines.append(f"{category:<20}" + "".join(f"{values.get(m, 0):>13.1f}%" for m in methods))
    failed = [r for r in rows if is_minimax(r["method"]) and r["correct"] == "no"]
    lines.append("Minimax failed: " + (", ".join(
        f"{r['method']} {r['puzzle_id']} (chose {r['chosen_column']}, correct {r['correct_columns']})"
        for r in failed) if failed else "none"))
    return "\n".join(lines)
