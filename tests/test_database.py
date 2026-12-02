"""Tests for the database, the synthetic dataset and the UCI preprocessing.

Every test uses a temporary database in pytest's tmp_path, never data/connect_four.db.
"""

import sqlite3

import pandas as pd
import pytest

from src.connect_four import database, uci_preprocess
from src.connect_four.board import check_winner, create_board, drop_piece
from src.connect_four.generate_games import generate_games

RAW_FILE = uci_preprocess.RAW_DATA_PATH
needs_raw_file = pytest.mark.skipif(
    not RAW_FILE.exists(), reason="Run 'python -m src.connect_four.uci_preprocess' first to download the UCI file."
)


@pytest.fixture
def conn(tmp_path):
    connection = database.create_database(tmp_path / "test.db")
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def generated_db(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("games") / "games.db"
    generate_games(db_path=db_path, export_dir=None)
    return db_path


# ----------------------------------------------------------------- schema
def test_all_three_tables_are_created(conn):
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"games", "moves", "uci_positions"} <= tables


def test_foreign_keys_are_switched_on(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    # A move for a game that does not exist is rejected.
    assert database.insert_move(conn, 999, 1, 1, 3, 5) is False
    assert database.count_rows(conn, "moves") == 0


def test_check_constraints_reject_bad_values(conn):
    game_id = database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, 0, 42)
    assert database.insert_move(conn, game_id, 1, 3, 3, 5) is False   # player 3
    assert database.insert_move(conn, game_id, 1, 1, 7, 5) is False   # column 7
    assert database.insert_move(conn, game_id, 1, 1, 3, 6) is False   # row 6
    with pytest.raises(sqlite3.IntegrityError):
        database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 5, 10, 42)   # winner 5
    with pytest.raises(sqlite3.IntegrityError):
        database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, -1, 42)   # num_moves -1


# ----------------------------------------------------------------- DUPLICATE
def test_duplicate_move_is_rejected_and_only_one_row_remains(conn, capsys):
    game_id = database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, 1, 42)
    assert database.insert_move(conn, game_id, 1, 1, 3, 5) is True
    assert database.insert_move(conn, game_id, 1, 1, 3, 5) is False
    assert "duplicate move" in capsys.readouterr().out
    assert database.count_rows(conn, "moves") == 1


def test_generating_the_dataset_twice_still_gives_exactly_200_games(tmp_path):
    db_path = tmp_path / "twice.db"
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    first_moves = [tuple(row) for row in conn.execute("SELECT * FROM moves")]
    conn.close()

    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    assert database.count_rows(conn, "games") == 200
    second_moves = [tuple(row) for row in conn.execute("SELECT * FROM moves")]
    conn.close()
    assert first_moves == second_moves  # same seeds -> exactly the same games


def test_generating_games_again_keeps_uci_positions(tmp_path):
    db_path = tmp_path / "keep_uci.db"
    conn = database.create_database(db_path)
    database.insert_uci_positions(conn, [("0" * 41 + "1", "win"), ("0" * 41 + "2", "loss")])
    conn.close()

    generate_games(db_path=db_path, export_dir=None)
    generate_games(db_path=db_path, export_dir=None)

    conn = database.connect(db_path)
    assert database.count_rows(conn, "uci_positions") == 2   # UCI rows are still there
    assert database.count_rows(conn, "games") == 200        # games were rebuilt, not doubled
    conn.close()


# ----------------------------------------------------------------- synthetic dataset
def test_dataset_has_100_games_per_starting_player(generated_db):
    conn = database.connect(generated_db)
    counts = dict(conn.execute(
        "SELECT starting_player, COUNT(*) FROM games GROUP BY starting_player").fetchall())
    conn.close()
    assert counts == {1: 100, 2: 100}


def test_every_game_has_valid_result_and_num_moves_matches_moves_table(generated_db):
    conn = database.connect(generated_db)
    games = database.get_games(conn)
    assert len(games) == 200
    for game in games:
        moves = database.get_moves(conn, game["game_id"])
        assert game["winner"] in (0, 1, 2)
        assert game["num_moves"] == len(moves)
        assert moves[0]["player"] == game["starting_player"]
        # Replay the moves: rows must match, players must alternate, winner must match.
        board = create_board()
        for i, move in enumerate(moves):
            assert move["move_number"] == i + 1
            if i > 0:
                assert move["player"] != moves[i - 1]["player"]
            assert drop_piece(board, move["column_played"], move["player"]) == move["row_landed"]
            if i < len(moves) - 1:
                assert check_winner(board) == 0  # nobody won before the last move
        assert check_winner(board) == game["winner"]
    conn.close()


def test_export_writes_csv_with_all_rows(generated_db, tmp_path):
    conn = database.connect(generated_db)
    assert database.export_table_to_csv(conn, "games", tmp_path / "games.csv") == 200
    conn.close()
    assert len(pd.read_csv(tmp_path / "games.csv")) == 200


# ----------------------------------------------------------------- UCI preprocessing
def test_uci_mapping_and_board_orientation():
    # UCI order is a1..a6, b1..b6, ... with row 1 at the BOTTOM.
    cells = ["b"] * 42
    cells[0] = "x"   # a1 -> bottom-left  -> our board[5][0]
    cells[5] = "o"   # a6 -> top-left     -> our board[0][0]
    cells[36] = "o"  # g1 -> bottom-right -> our board[5][6]
    df = pd.DataFrame([cells + ["win"]], columns=uci_preprocess.ALL_COLUMN_NAMES)
    mapped = uci_preprocess.map_cells(df)
    board = uci_preprocess.uci_row_to_board(list(mapped.iloc[0][uci_preprocess.CELL_NAMES]))
    assert board[5][0] == 1 and board[0][0] == 2 and board[5][6] == 2
    assert sum(cell != 0 for row in board for cell in row) == 3


def test_missing_value_check_finds_a_missing_cell():
    df = pd.DataFrame([["b"] * 42 + ["win"]], columns=uci_preprocess.ALL_COLUMN_NAMES)
    df.iloc[0, 3] = None
    assert uci_preprocess.count_missing_values(df) == (1, 0)


def test_uci_positions_rejects_a_duplicate_board(conn):
    conn.execute("INSERT INTO uci_positions (board_string, outcome) VALUES (?, ?)", ("0" * 42, "win"))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO uci_positions (board_string, outcome) VALUES (?, ?)", ("0" * 42, "loss"))


@pytest.fixture(scope="module")
def uci_result(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("uci") / "uci.db"
    summary = uci_preprocess.preprocess(RAW_FILE, db_path, export_path=None, verbose=False)
    return summary, db_path


@needs_raw_file
def test_uci_preprocessing_reports_zero_missing_values(uci_result):
    summary, _ = uci_result
    assert summary["missing_values"] == 0
    assert summary["unexpected_values"] == 0


@needs_raw_file
def test_uci_boards_have_gravity_and_four_discs_per_player(uci_result):
    summary, _ = uci_result
    assert summary["boards_with_floating_discs"] == 0
    assert summary["boards_not_4_and_4"] == 0


@needs_raw_file
def test_no_duplicate_rows_remain_in_uci_positions(uci_result):
    summary, db_path = uci_result
    conn = database.connect(db_path)
    total, distinct = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT board_string) FROM uci_positions").fetchone()
    conn.close()
    assert total == distinct == summary["rows_after_cleaning"]
    assert total == summary["rows_loaded"] - summary["duplicate_rows_removed"] - summary["conflicting_rows_removed"]
