"""Run the important Week 2 test cases and write tests/Week2_Test_Log.csv.

    python -m tests.run_test_log

Each case really runs the project code. actual_result is the value the code
produced, and status is PASS only if it equals expected_result.
A case that crashes is logged as FAIL with the error message.
All databases are temporary; the real data/connect_four.db is never touched.
"""

import csv
import random
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))  # so this file also works as: python tests/run_test_log.py

from src.connect_four import database, report, uci_preprocess  # noqa: E402
from src.connect_four.board import (  # noqa: E402
    board_from_string, check_winner, create_board, drop_piece, is_draw, legal_moves,
)
from src.connect_four.generate_games import generate_games  # noqa: E402
from src.connect_four.players import RulePlayer  # noqa: E402

LOG_PATH = PROJECT_ROOT / "tests" / "Week2_Test_Log.csv"
COLUMNS = ["test_id", "category", "description", "input", "expected_result",
           "actual_result", "status", "date"]

TEMP_DIR = Path(tempfile.mkdtemp(prefix="c4_testlog_"))


def temp_db(name):
    return TEMP_DIR / f"{name}.db"


def board_with(moves):
    board = create_board()
    for col, player in moves:
        drop_piece(board, col, player)
    return board


# ----------------------------------------------------------------- NORMAL
def case_horizontal_win():
    return check_winner(board_with([(c, 1) for c in range(4)]))


def case_vertical_win():
    return check_winner(board_with([(6, 2)] * 4))


def case_diagonal_up_right_win():
    board = create_board()
    for i in range(4):
        board[5 - i][1 + i] = 1
    return check_winner(board)


def case_diagonal_down_right_win():
    board = create_board()
    for i in range(4):
        board[2 + i][2 + i] = 2
    return check_winner(board)


def case_rule_player_wins():
    board = board_with([(0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (6, 2)])
    return RulePlayer(seed=1).choose_move(board, 1)


def case_rule_player_blocks():
    board = board_with([(0, 1), (4, 2), (1, 1), (4, 2), (6, 1), (4, 2)])
    return RulePlayer(seed=1).choose_move(board, 1)


# ----------------------------------------------------------------- MISSING / ZERO
def case_empty_board():
    board = create_board()
    return f"winner={check_winner(board)}, legal_moves={len(legal_moves(board))}, draw={is_draw(board)}"


def case_report_zero_games():
    db_path = temp_db("empty")
    database.create_database(db_path, reset=True).close()
    return report.build_report(db_path, csv_path=None)


def case_uci_missing_values():
    df = uci_preprocess.load_raw_data(uci_preprocess.RAW_DATA_PATH)
    missing, unexpected = uci_preprocess.count_missing_values(df)
    return f"missing={missing}, unexpected={unexpected}"


# ----------------------------------------------------------------- DUPLICATE
def case_duplicate_move():
    conn = database.create_database(temp_db("dup"), reset=True)
    game_id = database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, 1, 42)
    first = database.insert_move(conn, game_id, 1, 1, 3, 5)
    second = database.insert_move(conn, game_id, 1, 1, 3, 5)
    rows = database.count_rows(conn, "moves")
    conn.close()
    return f"first={first}, second={second}, rows={rows}"


def case_full_column():
    board = board_with([(0, 1 + i % 2) for i in range(6)])
    try:
        drop_piece(board, 0, 1)
        return "no error"
    except ValueError:
        return "ValueError"


def case_generate_twice():
    db_path = temp_db("twice")
    generate_games(db_path=db_path, export_dir=None)
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    games = database.count_rows(conn, "games")
    conn.close()
    return games


def case_uci_no_duplicates():
    db_path = temp_db("uci")
    uci_preprocess.preprocess(uci_preprocess.RAW_DATA_PATH, db_path, export_path=None, verbose=False)
    conn = database.connect(db_path)
    total, distinct = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT board_string) FROM uci_positions").fetchone()
    conn.close()
    return f"duplicates_left={total - distinct}"


def case_regenerate_keeps_uci():
    db_path = temp_db("keep_uci")
    conn = database.create_database(db_path, reset=True)
    database.insert_uci_positions(conn, [("0" * 41 + "1", "win"), ("0" * 41 + "2", "loss")])
    conn.close()
    generate_games(db_path=db_path, export_dir=None)
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    result = (f"uci_positions={database.count_rows(conn, 'uci_positions')}, "
              f"games={database.count_rows(conn, 'games')}")
    conn.close()
    return result


# ----------------------------------------------------------------- EDGE
def case_full_board_draw():
    rows = ["1122112", "2211221"] * 3
    board = [[int(ch) for ch in row] for row in rows]
    return f"winner={check_winner(board)}, draw={is_draw(board)}"


def case_corner_diagonal():
    board = create_board()
    for i in range(4):
        board[5 - i][i] = 1  # starts in the bottom-left corner (5,0)
    return check_winner(board)


def case_last_move_win():
    board = board_from_string("112012211221122212212111211122211222121211")
    before = check_winner(board)
    drop_piece(board, 3, 2)
    return f"before={before}, after_42nd={check_winner(board)}"


def case_legal_moves_never_full():
    rng = random.Random(0)
    violations = 0
    for _ in range(50):
        board = create_board()
        player = 1
        while legal_moves(board):
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
            violations += sum(1 for col in legal_moves(board) if board[0][col] != 0)
    return f"violations={violations}"


def case_all_games_valid():
    db_path = temp_db("valid")
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    games = database.get_games(conn)
    problems = 0
    for game in games:
        moves = database.get_moves(conn, game["game_id"])
        board = create_board()
        for move in moves:
            drop_piece(board, move["column_played"], move["player"])
        if (game["winner"] not in (0, 1, 2) or game["num_moves"] != len(moves)
                or check_winner(board) != game["winner"]):
            problems += 1
    conn.close()
    return f"games={len(games)}, problems={problems}"


# (test_id, category, description, input, expected_result, function)
CASES = [
    ("N01", "Normal", "Horizontal win is detected", "Player 1 discs in column index 0-3 of the bottom row", "1", case_horizontal_win),
    ("N02", "Normal", "Vertical win is detected", "Player 2 drops 4 discs in column index 6", "2", case_vertical_win),
    ("N03", "Normal", "Diagonal / win is detected", "Player 1 at (row,col) (5,1) (4,2) (3,3) (2,4)", "1", case_diagonal_up_right_win),
    ("N04", "Normal", "Diagonal \\ win is detected", "Player 2 at (row,col) (2,2) (3,3) (4,4) (5,5)", "2", case_diagonal_down_right_win),
    ("N05", "Normal", "RulePlayer plays its winning move", "Player 1 has bottom row column index 0,1,2 (answer = column index)", "3", case_rule_player_wins),
    ("N06", "Normal", "RulePlayer blocks opponent's three in a row", "Player 2 has 3 stacked discs in column index 4 (answer = column index)", "4", case_rule_player_blocks),
    ("M01", "Missing-Zero", "Empty board: no winner, 7 legal moves, not a draw", "create_board()", "winner=0, legal_moves=7, draw=False", case_empty_board),
    ("M02", "Missing-Zero", "Report with 0 games prints No data (no division by zero)", "Empty temporary database", "No data", case_report_zero_games),
    ("M03", "Missing-Zero", "UCI raw file has no missing values", "data/raw/connect-4.data", "missing=0, unexpected=0", case_uci_missing_values),
    ("D01", "Duplicate", "Same move inserted twice is rejected, one row kept", "Move 1 of game 1 inserted twice", "first=True, second=False, rows=1", case_duplicate_move),
    ("D02", "Duplicate", "Dropping a disc in a full column raises ValueError", "Column index 0 filled with 6 discs, drop again", "ValueError", case_full_column),
    ("D03", "Duplicate", "Generating the dataset twice still gives 200 games", "generate_games() run twice on same DB", "200", case_generate_twice),
    ("D04", "Duplicate", "No duplicate boards remain in uci_positions", "Full UCI preprocessing into temp DB", "duplicates_left=0", case_uci_no_duplicates),
    ("D05", "Duplicate", "Generating games again keeps uci_positions (only games/moves rebuilt)", "DB with 2 UCI rows, generate_games() run twice", "uci_positions=2, games=200", case_regenerate_keeps_uci),
    ("E01", "Edge", "Full board with no four in a row is a draw", "Rows 1122112 / 2211221 repeated", "winner=0, draw=True", case_full_board_draw),
    ("E02", "Edge", "Diagonal win touching the bottom-left corner", "Player 1 at (row,col) (5,0) (4,1) (3,2) (2,3)", "1", case_corner_diagonal),
    ("E03", "Edge", "Win made by the very last (42nd) move", "41-disc board, player 2 plays column index 3", "before=0, after_42nd=2", case_last_move_win),
    ("E04", "Edge", "legal_moves never contains a full column", "50 seeded random games played to the end", "violations=0", case_legal_moves_never_full),
    ("E05", "Edge", "All 200 games have a valid result and num_moves = rows in moves", "generate_games() into temp DB, replay all", "games=200, problems=0", case_all_games_valid),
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
        shutil.rmtree(TEMP_DIR, ignore_errors=True)  # delete the temporary databases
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
