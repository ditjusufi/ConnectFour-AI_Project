"""Tactical puzzles: small hand-made positions with a known correct move.

    python -m src.connect_four.evaluation.puzzles

Puzzles are stored in data/puzzles.json. Boards are 6 strings (top row first) of
'.', 'X' (player 1) and 'O' (player 2); columns are numbered 1-7 as on screen.
Every puzzle is checked first; invalid puzzles are skipped with a clear message.
Results: results/week4/puzzle_results.csv and results/week4/puzzle_summary.csv.
"""

import json

import pandas as pd

from .. import database
from ..ai import MinimaxPlayer
from ..board import COLS, ROWS, check_winner, is_full, legal_moves
from ..players import RandomPlayer, RulePlayer
from ..uci_preprocess import has_floating_disc
from . import RESULTS_DIR
from .metrics import mean, percentage, rounded

PUZZLES_PATH = database.DATA_DIR / "puzzles.json"
CATEGORIES = ["win_now", "block_now", "win_before_block", "avoid_under_threat",
              "double_threat", "only_legal_column", "near_full_board"]
REQUIRED_KEYS = ["id", "category", "board", "to_move", "correct_columns", "explanation"]
CELL_VALUES = {".": 0, "X": 1, "O": 2}
PLAYER_NUMBERS = {"X": 1, "O": 2}
TRIES = 100
TRY_BASE_SEED = 1000


def parse_board(rows):
    return [[CELL_VALUES[ch] for ch in row] for row in rows]


def validate_puzzle(puzzle):
    """Return a list of problems with this puzzle (an empty list means it is valid)."""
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
    if len(rows) != ROWS or any(len(row) != COLS or set(row) - set(CELL_VALUES) for row in rows):
        problems.append(f"{name}: the board must be 6 rows of 7 characters from '.', 'X', 'O'")
    if problems:
        return problems

    board = parse_board(rows)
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
    columns = puzzle["correct_columns"]
    legal = [col + 1 for col in legal_moves(board)]
    if not columns:
        problems.append(f"{name}: there is no correct column")
    for col in columns:
        if col not in legal:
            problems.append(f"{name}: correct column {col} is not a legal move (legal: {legal})")
    return problems


def load_puzzles(path=PUZZLES_PATH, verbose=True):
    """Read the puzzles, skip the invalid ones and print why. Returns (valid puzzles, problems)."""
    with open(path, encoding="utf-8") as file:
        puzzles = json.load(file)
    valid, all_problems = [], []
    for puzzle in puzzles:
        problems = validate_puzzle(puzzle)
        if problems:
            all_problems.extend(problems)
            if verbose:
                for problem in problems:
                    print(f"Skipped invalid puzzle - {problem}")
        else:
            valid.append(puzzle)
    return valid, all_problems


def try_player(make_player, board, player, correct, tries):
    """Ask `tries` players (made with seeds 1000, 1001, ...) for a move.

    Returns (chosen column, correct, success %). If every try picks the same column,
    that column and yes/no are shown; otherwise "varies" and the number of correct tries.
    """
    chosen = [make_player(TRY_BASE_SEED + i).choose_move(board, player) + 1 for i in range(tries)]
    hits = sum(col in correct for col in chosen)
    success = rounded(percentage(hits, tries))
    if len(set(chosen)) == 1:
        return chosen[0], "yes" if hits else "no", success
    return f"varies ({tries} tries)", f"{hits}/{tries}", success


def solve_puzzles(puzzles, tries=TRIES):
    """Run the three players on every puzzle. Returns one result row per puzzle per player.

    MinimaxPlayer has no randomness, so it gets one try. RulePlayer (random when it cannot
    win or block) and RandomPlayer get `tries` tries with fixed seeds.
    """
    players = [("MinimaxPlayer", lambda seed: MinimaxPlayer(), 1),
               ("RulePlayer", RulePlayer, tries),
               ("RandomPlayer", RandomPlayer, tries)]
    rows = []
    for puzzle in puzzles:
        board = parse_board(puzzle["board"])
        player = PLAYER_NUMBERS[puzzle["to_move"]]
        correct = puzzle["correct_columns"]
        for name, make, n in players:
            chosen, is_correct, success = try_player(make, board, player, correct, n)
            rows.append({"puzzle_id": puzzle["id"], "category": puzzle["category"], "player": name,
                         "correct_columns": " ".join(map(str, correct)), "chosen_column": chosen,
                         "correct": is_correct, "success_pct": success})
    return rows


def summarize(rows):
    """% solved per player, for each category and for all puzzles together."""
    summary = []
    for player in ["MinimaxPlayer", "RulePlayer", "RandomPlayer"]:
        mine = [r for r in rows if r["player"] == player]
        for category in CATEGORIES + ["all"]:
            group = [r for r in mine if category in ("all", r["category"])]
            if group:
                summary.append({"player": player, "category": category, "puzzles": len(group),
                                "solved_pct": rounded(mean(r["success_pct"] for r in group))})
    return summary


def run(path=PUZZLES_PATH, out_dir=RESULTS_DIR, verbose=True):
    puzzles, _ = load_puzzles(path, verbose)
    rows = solve_puzzles(puzzles)
    summary = summarize(rows)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(out_dir / "puzzle_results.csv", index=False)
        pd.DataFrame(summary).to_csv(out_dir / "puzzle_summary.csv", index=False)
    return puzzles, rows, summary


def format_summary(puzzles, rows, summary):
    if not puzzles:
        return "No data"
    lines = [f"Puzzles: {len(puzzles)} valid", "", f"{'category':<20}" + "".join(
        f"{p:>15}" for p in ["MinimaxPlayer", "RulePlayer", "RandomPlayer"])]
    for category in CATEGORIES + ["all"]:
        values = {s["player"]: s["solved_pct"] for s in summary if s["category"] == category}
        if values:
            lines.append(f"{category:<20}" + "".join(
                f"{values.get(p, 0):>14.1f}%" for p in ["MinimaxPlayer", "RulePlayer", "RandomPlayer"]))
    failed = [r for r in rows if r["player"] == "MinimaxPlayer" and r["correct"] == "no"]
    lines.append("")
    lines.append("AI failed: " + (", ".join(
        f"{r['puzzle_id']} ({r['category']}: chose {r['chosen_column']}, correct {r['correct_columns']})"
        for r in failed) if failed else "none"))
    return "\n".join(lines)


def main():
    print(format_summary(*run()))
    print(f"\nSaved: {RESULTS_DIR / 'puzzle_results.csv'}, {RESULTS_DIR / 'puzzle_summary.csv'}")


if __name__ == "__main__":
    main()
