"""The SQLite database: tables, rules, upgrades of older databases and saving games.

Every test uses a temporary database, never data/connect_four.db.
"""

import sqlite3

import pytest

from src.connect_four import database
from src.connect_four.ai import MinimaxPlayer
from src.connect_four.game import save_game, save_human_game
from tests.helpers import finished_ai_game, raised

OLD_GAMES_TABLE = """
    CREATE TABLE games (game_id INTEGER PRIMARY KEY, player1_type TEXT, player2_type TEXT,
        starting_player INTEGER, winner INTEGER, num_moves INTEGER, seed INTEGER, created_at TEXT);
    CREATE TABLE moves (move_id INTEGER PRIMARY KEY, game_id INTEGER, move_number INTEGER,
        player INTEGER, column_played INTEGER, row_landed INTEGER);
    INSERT INTO games VALUES (1, 'RulePlayer', 'RandomPlayer', 1, 1, 7, 43, '2026-11-26');
"""


@pytest.fixture
def conn(tmp_path):
    connection = database.create_database(tmp_path / "test.db")
    yield connection
    connection.close()


def test_all_tables_are_created(check, conn):
    """create_database makes the games, moves, experiment_games and uci_positions tables."""
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    check({"games", "moves", "experiment_games", "uci_positions"} <= tables, True)


def test_foreign_keys_are_switched_on(check, conn):
    """A move of a game that does not exist is rejected."""
    check(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
    check(database.insert_move(conn, 999, 1, 1, 3, 5), False)
    check(database.count_rows(conn, "moves"), 0)


@pytest.mark.parametrize("player, column, row", [(3, 3, 5), (1, 7, 5), (1, 3, 6)],
                         ids=["player_3", "column_7", "row_6"])
def test_check_rules_reject_a_bad_move(check, conn, player, column, row):
    """The CHECK rules refuse a move with a wrong player, column or row."""
    game_id = database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, 0, 42)
    check(database.insert_move(conn, game_id, 1, player, column, row), False)


@pytest.mark.parametrize("winner, num_moves", [(5, 10), (0, -1), (0, 43)], ids=["winner_5", "moves_minus_1", "moves_43"])
def test_check_rules_reject_a_bad_game(check, conn, winner, num_moves):
    """The CHECK rules refuse a game with a wrong winner or number of moves."""
    check(raised(lambda: database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, winner, num_moves, 42)),
          "IntegrityError")


def test_duplicate_move_is_rejected_and_one_row_remains(check, conn, capsys):
    """The same move inserted twice: the second is rejected with a message, one row is kept."""
    game_id = database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, 1, 42)
    check((database.insert_move(conn, game_id, 1, 1, 3, 5), database.insert_move(conn, game_id, 1, 1, 3, 5)),
          (True, False))
    check("duplicate move" in capsys.readouterr().out, True)
    check(database.count_rows(conn, "moves"), 1)


def test_uci_positions_rejects_a_duplicate_board(check, conn):
    """The same board cannot be stored twice in uci_positions."""
    conn.execute("INSERT INTO uci_positions (board_string, outcome) VALUES (?, ?)", ("0" * 42, "win"))
    check(raised(lambda: conn.execute("INSERT INTO uci_positions (board_string, outcome) VALUES (?, ?)",
                                      ("0" * 42, "loss"))), "IntegrityError")


def test_deleting_games_of_one_source_removes_their_moves(check, conn):
    """delete_games removes the games of one source and, by cascade, their moves only."""
    kept = database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 0, 1, 1, source="baseline")
    gone = database.insert_game(conn, "MinimaxPlayer", "RandomPlayer", 1, 0, 1, 2, source="eval",
                                game_id=database.next_game_id(conn), ai_depth=4)
    database.insert_move(conn, kept, 1, 1, 3, 5)
    database.insert_move(conn, gone, 1, 1, 3, 5)
    database.delete_games(conn, "eval")
    check([r["game_id"] for r in database.get_games(conn)], [kept])
    check(database.count_rows(conn, "moves"), 1)
    check(gone, database.FIRST_EXTRA_GAME_ID)


def test_unknown_table_name_is_refused(check, conn):
    """count_rows only accepts the known table names."""
    check(raised(lambda: database.count_rows(conn, "players")), "ValueError")


def test_saved_game_has_its_source_depth_and_move_times(check, tmp_path):
    """save_game stores the game as 'human' with ai_depth; only the computer's moves have a time."""
    db_path = tmp_path / "save.db"
    game = finished_ai_game()
    game_id, warning = save_game(game, "Human", "MinimaxPlayer", seed=1, ai_depth=4, db_path=db_path)
    conn = database.connect(db_path)
    row, moves = database.get_game(conn, game_id), database.get_moves(conn, game_id)
    conn.close()
    check((warning, game_id >= database.FIRST_EXTRA_GAME_ID), (None, True))
    check((row["source"], row["ai_depth"], row["num_moves"]), ("human", 4, len(game.moves)))
    check({m["move_time_ms"] for m in moves if m["player"] == 1}, {None})
    check({m["move_time_ms"] for m in moves if m["player"] == 2}, {5.0})


def test_save_human_game_stores_the_level_depth(check, tmp_path):
    """save_human_game stores Human vs MinimaxPlayer with the depth of the computer."""
    db_path = tmp_path / "human.db"
    game_id, warning = save_human_game(finished_ai_game(), MinimaxPlayer(6), db_path)
    conn = database.connect(db_path)
    row = database.get_game(conn, game_id)
    conn.close()
    check((warning, row["player1_type"], row["player2_type"], row["ai_depth"], row["seed"]),
          (None, "Human", "MinimaxPlayer", 6, 0))


def test_game_still_finishes_when_the_database_fails(check, tmp_path, monkeypatch):
    """If saving fails the game is still over and save_game returns a warning instead of crashing."""
    def broken_insert_game(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(database, "insert_game", broken_insert_game)
    game = finished_ai_game()
    game_id, warning = save_game(game, "Human", "MinimaxPlayer", 1, ai_depth=4, db_path=tmp_path / "fake.db")
    check((game.is_over, game_id), (True, None))
    check(warning, "Warning: the game was not saved to the database (disk I/O error).")


def test_database_that_cannot_be_opened_gives_a_warning(check, tmp_path):
    """A folder instead of a database file gives a warning, no crash."""
    game_id, warning = save_game(finished_ai_game(), "Human", "MinimaxPlayer", 1, db_path=tmp_path)
    check((game_id, warning.startswith("Warning: the game was not saved")), (None, True))


def test_oldest_database_gets_the_added_columns(check, tmp_path):
    """A database without source, ai_depth and move_time_ms gets these columns when it is opened."""
    db_path = tmp_path / "old.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(OLD_GAMES_TABLE)
    conn.close()
    conn = database.connect(db_path)
    game = database.get_game(conn, 1)
    move_columns = [row[1] for row in conn.execute("PRAGMA table_info(moves)")]
    conn.close()
    check((game["source"], game["ai_depth"], "move_time_ms" in move_columns), ("baseline", None, True))


@pytest.mark.parametrize("old_check", database.OLDER_SOURCE_CHECKS, ids=["three_sources", "four_sources"])
def test_older_source_rule_is_widened_and_rows_are_kept(check, tmp_path, old_check):
    """A games table with an older CHECK rule on source accepts every source after opening, keeping all rows."""
    db_path = tmp_path / "older.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(database.SCHEMA_PATH.read_text(encoding="utf-8").replace(database.SOURCE_CHECK, old_check))
    conn.execute("INSERT INTO games VALUES (1001, 'Human', 'MinimaxPlayer', 1, 2, 1, 7, 'x', 'human', 4)")
    conn.execute("INSERT INTO moves (game_id, move_number, player, column_played, row_landed) VALUES (1001, 1, 1, 3, 5)")
    conn.commit()
    check(raised(lambda: conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'experiment', 4)")),
          "IntegrityError")
    conn.close()
    conn = database.connect(db_path)
    conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'experiment', 4)")
    check([tuple(r) for r in conn.execute("SELECT game_id, source FROM games ORDER BY game_id")],
          [(1001, "human"), (1002, "experiment")])
    check((database.count_rows(conn, "moves"), conn.execute("PRAGMA foreign_key_check").fetchall()), (1, []))
    check(database.insert_move(conn, 9999, 1, 1, 3, 5), False)
    conn.close()
