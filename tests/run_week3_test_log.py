"""Run the important Week 3 test cases and write tests/Week3_Test_Log.csv.

    python -m tests.run_week3_test_log

Each case really runs the project code. actual_result is the value the code
produced, and status is PASS only if it equals expected_result.
A case that crashes is logged as FAIL with the error message.
All databases are temporary; the real data/connect_four.db is never touched.
"""

import csv
import random
import shutil
import sqlite3
import sys
import tempfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))  # so this file also works as: python tests/run_week3_test_log.py

from src.connect_four import database, run_matches  # noqa: E402
from src.connect_four.ai import MinimaxPlayer  # noqa: E402
from src.connect_four.board import (  # noqa: E402
    create_board, drop_piece, is_game_over, legal_moves, validate_move,
)
from src.connect_four.game import Game, save_game  # noqa: E402
from src.connect_four.players import RandomPlayer  # noqa: E402

LOG_PATH = PROJECT_ROOT / "tests" / "Week3_Test_Log.csv"
COLUMNS = ["test_id", "category", "description", "input", "expected_result",
           "actual_result", "status", "date"]
TEMP_DIR = Path(tempfile.mkdtemp(prefix="c4_week3_log_"))
DRAW_ROWS = ["1122112", "2211221"] * 3


def board_with(moves):
    board = create_board()
    for col, player in moves:
        drop_piece(board, col, player)
    return board


def finished_game():
    """Human (player 1) always plays the first open column, the AI (player 2) answers."""
    game, ai = Game(), MinimaxPlayer()
    while not game.is_over:
        if game.current_player == 1:
            game.play(next(c for c in range(7) if game.board[0][c] == 0) + 1)
        else:
            game.play(ai.choose_move(game.board, 2) + 1, move_time_ms=1.0)
    return game


def message(column, board=None):
    return validate_move(board or create_board(), column)[1]


# ----------------------------------------------------------------- NORMAL
def case_ai_wins():
    return MinimaxPlayer().choose_move(board_with([(0, 1), (3, 2), (0, 1), (3, 2), (0, 1), (6, 2)]), 1)


def case_ai_blocks():
    return MinimaxPlayer().choose_move(board_with([(0, 1), (6, 2), (4, 1), (6, 2), (1, 1), (6, 2)]), 1)


def case_ai_centre():
    return MinimaxPlayer().choose_move(create_board(), 1)


def case_ai_always_legal():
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
    return f"positions={checked}, illegal={illegal}"


def case_full_game_vs_random():
    game, illegal = run_matches.play_one_game(MinimaxPlayer(), RandomPlayer(seed=1), 2)
    valid = game.is_over and game.winner in (0, 1, 2)
    return f"valid_result={valid}, illegal={illegal}"


def case_same_board_same_move():
    board = board_with([(3, 1), (2, 2), (3, 1), (4, 2)])
    return f"same_move={len({MinimaxPlayer().choose_move(board, 1) for _ in range(3)}) == 1}"


def case_save_ai_game():
    db_path = TEMP_DIR / "save.db"
    game = finished_game()
    game_id, warning = save_game(game, "Human", "MinimaxPlayer", 1, ai_depth=4, db_path=db_path)
    conn = database.connect(db_path)
    row = database.get_game(conn, game_id)
    human_times = {m["move_time_ms"] for m in database.get_moves(conn, game_id) if m["player"] == 1}
    conn.close()
    return f"warning={warning}, source={row['source']}, ai_depth={row['ai_depth']}, human_times={human_times}"


def case_run_matches_small():
    db_path = TEMP_DIR / "matches.db"
    text = run_matches.run_all(depth=2, games_per_starter=2, db_path=db_path, csv_path=None)
    conn = database.connect(db_path)
    games = len(database.get_games(conn, source="match"))
    conn.close()
    return f"match_games={games}, illegal_lines_ok={text.count('Illegal moves: 0') == 2}"


# ----------------------------------------------------------------- EXCEPTIONAL
def case_depth_zero():
    try:
        MinimaxPlayer(depth=0)
        return "no error"
    except ValueError:
        return "ValueError"


def case_one_legal_column():
    board = [[int(ch) for ch in row] for row in DRAW_ROWS]
    board[0][5] = 0
    return MinimaxPlayer().choose_move(board, 1)


def case_fake_database_fails():
    original = database.insert_game

    def broken_insert_game(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    database.insert_game = broken_insert_game
    try:
        game = finished_game()
        game_id, warning = save_game(game, "Human", "MinimaxPlayer", 1, db_path=TEMP_DIR / "fake.db")
    finally:
        database.insert_game = original
    return f"game_over={game.is_over}, game_id={game_id}, warning={warning}"


def case_database_cannot_open():
    game_id, warning = save_game(finished_game(), "Human", "MinimaxPlayer", 1, db_path=TEMP_DIR)
    return f"game_id={game_id}, warning_shown={warning is not None}"


def case_matches_zero_games():
    text = run_matches.run_all(games_per_starter=0, db_path=TEMP_DIR / "zero.db", csv_path=None)
    return f"no_data_blocks={text.count('No data')}"


def case_old_database_upgraded():
    db_path = TEMP_DIR / "old.db"
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE games (game_id INTEGER PRIMARY KEY, player1_type TEXT, player2_type TEXT,
            starting_player INTEGER, winner INTEGER, num_moves INTEGER, seed INTEGER, created_at TEXT);
        CREATE TABLE moves (move_id INTEGER PRIMARY KEY, game_id INTEGER, move_number INTEGER,
            player INTEGER, column_played INTEGER, row_landed INTEGER);
    """)
    conn.close()
    conn = database.connect(db_path)
    games = [row[1] for row in conn.execute("PRAGMA table_info(games)")]
    moves = [row[1] for row in conn.execute("PRAGMA table_info(moves)")]
    conn.close()
    return f"source={'source' in games}, ai_depth={'ai_depth' in games}, move_time_ms={'move_time_ms' in moves}"


def case_illegal_player_move():
    class CheatingPlayer(RandomPlayer):
        def choose_move(self, board, player):
            return 9

    game, illegal = run_matches.play_one_game(MinimaxPlayer(depth=1), CheatingPlayer(), 2)
    return f"illegal={illegal}, moves_played={len(game.moves)}"


def full_board_column_3():
    board = create_board()
    for i in range(6):
        drop_piece(board, 2, 1 + i % 2)
    return board


def won_board():
    return board_with([(c, 1) for c in range(4)])


OUTSIDE = "is outside the board. Please choose a column from 1 to 7."
ASK = "Please enter a column number from 1 to 7."

# (test_id, category, description, input, expected_result, function)
CASES = [
    ("N01", "Normal", "AI plays its winning move", "Player 1 has 3 stacked discs in column index 0", "0", case_ai_wins),
    ("N02", "Normal", "AI blocks opponent's three in a row", "Player 2 has 3 stacked discs in column index 6", "6", case_ai_blocks),
    ("N03", "Normal", "AI plays the centre on an empty board", "Empty board", "3", case_ai_centre),
    ("N04", "Normal", "AI always returns a legal column", "30 seeded random positions", "positions=30, illegal=0", case_ai_always_legal),
    ("N05", "Normal", "Full game AI vs RandomPlayer ends with a valid result", "MinimaxPlayer(4) vs RandomPlayer(seed=1)", "valid_result=True, illegal=0", case_full_game_vs_random),
    ("N06", "Normal", "Same board always gives the same AI move", "Same position asked 3 times", "same_move=True", case_same_board_same_move),
    ("N07", "Normal", "Finished AI game is saved with ai_depth; human moves have no time", "Human vs AI game saved to temp DB", "warning=None, source=human, ai_depth=4, human_times={None}", case_save_ai_game),
    ("N08", "Normal", "run_matches saves 4 games per match-up without illegal moves", "run_all(depth=2, games_per_starter=2)", "match_games=8, illegal_lines_ok=True", case_run_matches_small),
    ("I01", "Invalid", "Letter instead of a number is rejected", "'a'", "'a' is not a number. Please enter a number from 1 to 7.", lambda: message("a")),
    ("I02", "Invalid", "Empty input is rejected", "''", ASK, lambda: message("")),
    ("I03", "Invalid", "No value (None) is rejected", "None", ASK, lambda: message(None)),
    ("I04", "Invalid", "Negative column is rejected", "-1", f"Column -1 {OUTSIDE}", lambda: message(-1)),
    ("I05", "Invalid", "Column 0 is rejected (columns are 1-7)", "0", f"Column 0 {OUTSIDE}", lambda: message(0)),
    ("I06", "Invalid", "Column 8 is rejected", "8", f"Column 8 {OUTSIDE}", lambda: message(8)),
    ("I07", "Invalid", "Full column is rejected", "'3' on a board with column 3 full", "Column 3 is full. Please choose another column.", lambda: message("3", full_board_column_3())),
    ("I08", "Invalid", "Move after the game is over is rejected", "'5' after player 1 has four in a row", "The game is already over.", lambda: message("5", won_board())),
    ("I09", "Invalid", "Illegal column from a player is counted and not played", "Player that always returns column index 9", "illegal=1, moves_played=0", case_illegal_player_move),
    ("X01", "Exceptional", "MinimaxPlayer(depth=0) raises ValueError", "depth=0", "ValueError", case_depth_zero),
    ("X02", "Exceptional", "AI with only one legal column plays that column", "Full board except column index 5", "5", case_one_legal_column),
    ("X03", "Exceptional", "Game still finishes when the (fake) database fails", "insert_game raises OperationalError", "game_over=True, game_id=None, warning=Warning: the game was not saved to the database (disk I/O error).", case_fake_database_fails),
    ("X04", "Exceptional", "Database that cannot be opened gives a warning, no crash", "db_path is a folder", "game_id=None, warning_shown=True", case_database_cannot_open),
    ("X05", "Exceptional", "run_matches with 0 games prints No data", "games_per_starter=0", "no_data_blocks=2", case_matches_zero_games),
    ("X06", "Exceptional", "Old Week 2 database gets the new Week 3 columns", "Tables without source, ai_depth, move_time_ms", "source=True, ai_depth=True, move_time_ms=True", case_old_database_upgraded),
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
