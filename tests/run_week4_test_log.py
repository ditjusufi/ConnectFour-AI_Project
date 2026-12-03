"""Run the important Week 4 test cases and write tests/Week4_Test_Log.csv.

    python -m tests.run_week4_test_log

Each case really runs the project code. actual_result is the value the code
produced, and status is PASS only if it equals expected_result.
A case that crashes is logged as FAIL with the error message.
All databases are temporary; the real data/connect_four.db is never touched.
"""

import copy
import csv
import json
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))  # so this file also works as: python tests/run_week4_test_log.py

from src.connect_four import database, run_matches  # noqa: E402
from src.connect_four.board import legal_moves  # noqa: E402
from src.connect_four.evaluation import eval_matches, eval_uci, kpi_summary, playtest, puzzles  # noqa: E402
from src.connect_four.evaluation.metrics import (  # noqa: E402
    classification_report, median, percentage, percentile,
)
from src.connect_four.game import Game, save_game  # noqa: E402
from src.connect_four.generate_games import generate_games  # noqa: E402
from src.connect_four.players import RandomPlayer  # noqa: E402

LOG_PATH = PROJECT_ROOT / "tests" / "Week4_Test_Log.csv"
COLUMNS = ["test_id", "category", "description", "input", "expected_result",
           "actual_result", "status", "date"]
TEMP_DIR = Path(tempfile.mkdtemp(prefix="c4_week4_log_"))
CLASSES = ["win", "loss", "draw"]
TRUE = ["win", "win", "win", "loss", "loss", "draw"]
PRED = ["win", "win", "loss", "loss", "draw", "draw"]
VALID_PUZZLE = {"id": "T1", "category": "win_now", "to_move": "X", "correct_columns": [4],
                "board": [".......", ".......", ".......", ".......", "OO.....", "XXX...O"],
                "explanation": "test"}


def puzzle_with(**fields):
    puzzle = copy.deepcopy(VALID_PUZZLE)
    puzzle.update(fields)
    return "; ".join(puzzles.validate_puzzle(puzzle)) or "valid"


def source_counts(db_path):
    conn = database.connect(db_path)
    counts = dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
    conn.close()
    return counts


# ----------------------------------------------------------------- METRIC
def case_confusion_report():
    r = classification_report(TRUE, PRED, CLASSES)
    return ", ".join(f"{c}: P={r['per_class'][c]['precision']:.3f} R={r['per_class'][c]['recall']:.3f} "
                     f"F1={r['per_class'][c]['f1']:.3f}" for c in CLASSES)


def case_macro_and_accuracy():
    r = classification_report(TRUE, PRED, CLASSES)
    return f"accuracy={r['accuracy']:.3f}, macro_f1={r['macro_f1']:.3f}"


def case_median_percentile():
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    return f"median={median(values)}, p95={percentile(values, 95)}"


# ----------------------------------------------------------------- EMPTY DATA
def case_zero_games():
    row = eval_matches.matchup_metrics("AI vs Random", "MinimaxPlayer", "RandomPlayer", [])
    return f"win_rate={row['win_rate_pct']}, text_has_no_data={'No data' in eval_matches.format_results([row])}"


def case_zero_predictions():
    return f"report={classification_report([], [], CLASSES)}, sample={eval_uci.stratified_sample([], 3000)}"


def case_missing_playtest():
    database.create_database(TEMP_DIR / "empty.db").close()
    questionnaire, games, problems = playtest.run(TEMP_DIR / "missing.csv", TEMP_DIR / "empty.db", TEMP_DIR)
    return f"no_data_lines={playtest.format_summary(questionnaire, games, problems).count('No data')}"


def case_kpis_no_data():
    empty = TEMP_DIR / "no_results"
    empty.mkdir()
    return ", ".join(sorted({r["status"] for r in kpi_summary.build_kpis(None, empty)}))


# ----------------------------------------------------------------- DATA INTEGRITY
def case_every_puzzle_legal():
    with open(puzzles.PUZZLES_PATH, encoding="utf-8") as file:
        data = json.load(file)
    bad = [p["id"] for p in data
           if not p["correct_columns"] or any(c - 1 not in legal_moves(puzzles.parse_board(p["board"]))
                                              for c in p["correct_columns"])]
    invalid = [p["id"] for p in data if puzzles.validate_puzzle(p)]
    return f"puzzles={len(data)}, invalid={len(invalid)}, without_legal_answer={len(bad)}"


def case_uci_stratified():
    positions = ([(i, "win") for i in range(600)] + [(600 + i, "loss") for i in range(300)]
                 + [(900 + i, "draw") for i in range(100)])
    first = eval_uci.stratified_sample(positions, 100)
    second = eval_uci.stratified_sample(list(reversed(positions)), 100)
    outcomes = [o for _, o in first]
    return (f"win={outcomes.count('win')}, loss={outcomes.count('loss')}, draw={outcomes.count('draw')}, "
            f"same_every_run={first == second}")


def case_eval_keeps_other_games():
    db_path = TEMP_DIR / "all.db"
    generate_games(db_path=db_path, export_dir=None)
    game, opponent = Game(), RandomPlayer(seed=5)
    while not game.is_over:
        column = (next(c for c in range(7) if game.board[0][c] == 0) if game.current_player == 1
                  else opponent.choose_move(game.board, 2))
        game.play(column + 1)
    save_game(game, "Human", "RandomPlayer", 5, db_path=db_path)
    run_matches.run_all(games_per_starter=1, db_path=db_path, csv_path=None)
    before = source_counts(db_path)
    eval_matches.play_eval_games(db_path, games_per_starter=1)
    after = source_counts(db_path)
    return f"unchanged={all(after[s] == before[s] for s in before)}, eval={after.get('eval', 0)}"


def case_baseline_from_database():
    db_path = TEMP_DIR / "baseline.db"
    generate_games(db_path=db_path, export_dir=None)
    rows = eval_matches.evaluate(db_path, out_dir=None)
    baseline = rows[-1]
    return f"games={baseline['games']}, win_rate={baseline['win_rate_pct']}"


# (test_id, category, description, input, expected_result, function)
CASES = [
    ("M01", "Metric", "Win rate 193 of 200", "percentage(193, 200)", "96.5", lambda: percentage(193, 200)),
    ("M02", "Metric", "Median and nearest-rank 95th percentile", "[10, 20, ..., 100]", "median=55.0, p95=100", case_median_percentile),
    ("M03", "Metric", "Precision, recall and F1 of a 3x3 confusion matrix",
     "true w,w,w,l,l,d / predicted w,w,l,l,d,d",
     "win: P=1.000 R=0.667 F1=0.800, loss: P=0.500 R=0.500 F1=0.500, draw: P=0.500 R=1.000 F1=0.667",
     case_confusion_report),
    ("M04", "Metric", "Accuracy and macro F1 of the same example", "same 6 examples", "accuracy=0.667, macro_f1=0.656", case_macro_and_accuracy),
    ("E01", "Empty-data", "Match-up with 0 games: no division by zero", "matchup_metrics(..., games=[])", "win_rate=None, text_has_no_data=True", case_zero_games),
    ("E02", "Empty-data", "0 predictions and 0 UCI positions", "classification_report([], []), stratified_sample([])", "report=None, sample=[]", case_zero_predictions),
    ("E03", "Empty-data", "Missing playtest file and no human games print No data", "missing.csv, empty database", "no_data_lines=2", case_missing_playtest),
    ("E04", "Empty-data", "KPIs without any result files are NO DATA", "empty results folder, tests not run", "NO DATA", case_kpis_no_data),
    ("V01", "Validation", "Floating disc is rejected", "X in row 3 above an empty cell", "T1: a disc is floating (it has an empty cell below it)",
     lambda: puzzle_with(board=[".......", ".......", ".......", "X......", ".......", "OO....X"])),
    ("V02", "Validation", "Wrong disc counts are rejected", "X has 4 discs, O has 1, X to move",
     "T1: wrong disc counts (X to move has 4 discs, the opponent has 1; the player to move must have the same or one fewer)",
     lambda: puzzle_with(board=[".......", ".......", ".......", ".......", "X......", "XXX...O"])),
    ("V03", "Validation", "Board that is already won is rejected", "X has four on the bottom row",
     "T1: the game is already over (someone already has four in a row)",
     lambda: puzzle_with(board=[".......", ".......", ".......", "O......", "OO.....", "XXXX..O"], to_move="O", correct_columns=[5])),
    ("V04", "Validation", "Unknown category is rejected", "category 'win_later'", "T1: unknown category 'win_later'",
     lambda: puzzle_with(category="win_later")),
    ("V05", "Validation", "Valid puzzle is accepted", "win_now puzzle, X to move", "valid", lambda: puzzle_with()),
    ("D01", "Data-integrity", "Every puzzle is valid and has a legal correct column", "data/puzzles.json",
     "puzzles=20, invalid=0, without_legal_answer=0", case_every_puzzle_legal),
    ("D02", "Data-integrity", "UCI sample is stratified and the same every run", "600 win / 300 loss / 100 draw, sample 100",
     "win=60, loss=30, draw=10, same_every_run=True", case_uci_stratified),
    ("D03", "Data-integrity", "Eval games do not change baseline, match or human games",
     "temp DB with 200 baseline, 4 match, 1 human; 1 eval game per starter per opponent", "unchanged=True, eval=4", case_eval_keeps_other_games),
    ("D04", "Data-integrity", "Baseline games are read from the database, not regenerated", "temp DB after generate_games",
     "games=200, win_rate=96.5", case_baseline_from_database),
]


def run_cases():
    rows = []
    today = date.today().isoformat()
    for test_id, category, description, test_input, expected, function in CASES:
        try:
            actual = str(function())
        except Exception as error:  # a crash is a FAIL, not hidden
            actual = f"ERROR: {type(error).__name__}: {error}"
        status = "PASS" if actual == expected else "FAIL"
        rows.append({"test_id": test_id, "category": category, "description": description,
                     "input": test_input, "expected_result": expected, "actual_result": actual,
                     "status": status, "date": today})
    return rows


def main():
    try:
        rows = run_cases()
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    with open(LOG_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(f"{row['test_id']}  {row['status']}  {row['description']}  ->  {row['actual_result']}")
    passed = sum(row["status"] == "PASS" for row in rows)
    print(f"\n{passed}/{len(rows)} passed. Log written to {LOG_PATH}")


if __name__ == "__main__":
    main()
