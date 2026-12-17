"""SQLite database helpers: create the database, insert and read rows, export CSV files.

Every function takes the database path or connection as a parameter, so the tests can use
a temporary database instead of the real one. Older databases are upgraded when they are
opened: missing columns are added and the CHECK rule on games.source is widened.
"""

import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "connect_four.db"
SCHEMA_PATH = DATA_DIR / "schema.sql"
EXPORT_DIR = DATA_DIR / "exports"
RAW_DIR = DATA_DIR / "raw"

FIRST_EXTRA_GAME_ID = 1001
TABLES = ("games", "moves", "uci_positions")

SOURCE_CHECK = "('baseline', 'match', 'human', 'eval', 'experiment')"
OLDER_SOURCE_CHECKS = ["('baseline', 'match', 'human')", "('baseline', 'match', 'human', 'eval')"]
ADDED_COLUMNS = [
    ("games", "source", f"TEXT NOT NULL DEFAULT 'baseline' CHECK (source IN {SOURCE_CHECK})"),
    ("games", "ai_depth", "INTEGER CHECK (ai_depth IS NULL OR ai_depth >= 1)"),
    ("moves", "move_time_ms", "REAL CHECK (move_time_ms IS NULL OR move_time_ms >= 0)"),
]


def connect(db_path=DB_PATH):
    """Open the database with foreign keys switched on, upgrading an older layout."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    add_missing_columns(conn)
    update_source_check(conn)
    return conn


def add_missing_columns(conn):
    """Add the source, ai_depth and move_time_ms columns to tables that do not have them."""
    for table, column, definition in ADDED_COLUMNS:
        existing = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
        if existing and column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    conn.commit()


def update_source_check(conn):
    """Let an older games table accept every current source.

    SQLite cannot change a CHECK rule, so the table is copied into a new table with the new
    rule, the old table is dropped and the new one renamed. All rows and game_ids stay the same.
    """
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'games'").fetchone()
    old_check = next((check for check in OLDER_SOURCE_CHECKS if row and check in row[0]), None)
    if old_check is None:
        return
    new_sql = re.sub(r'CREATE TABLE\s+"?games"?', "CREATE TABLE games_new", row[0], count=1)
    new_sql = new_sql.replace(old_check, SOURCE_CHECK)
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF;")
    conn.executescript(f"""
        BEGIN;
        {new_sql};
        INSERT INTO games_new SELECT * FROM games;
        DROP TABLE games;
        ALTER TABLE games_new RENAME TO games;
        COMMIT;
    """)
    conn.execute("PRAGMA foreign_keys = ON;")


def create_database(db_path=DB_PATH, reset=False):
    """Create the tables from schema.sql. With reset=True the old file is deleted first."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()
    conn = connect(db_path)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
    return conn


def delete_games(conn, source):
    """Delete all games of one source. Their moves and experiment_games rows go too (cascade)."""
    conn.execute("DELETE FROM games WHERE source = ?", (source,))
    conn.commit()


def next_game_id(conn):
    """A free game_id of 1001 or higher (1-1000 are kept for the baseline games)."""
    highest = conn.execute("SELECT MAX(game_id) FROM games").fetchone()[0] or 0
    return max(highest + 1, FIRST_EXTRA_GAME_ID)


def insert_game(conn, player1_type, player2_type, starting_player, winner, num_moves, seed,
                game_id=None, created_at=None, source="baseline", ai_depth=None):
    """Insert one game and return its game_id."""
    if created_at is None:
        created_at = datetime.now().isoformat(timespec="seconds")
    cursor = conn.execute(
        """INSERT INTO games (game_id, player1_type, player2_type, starting_player,
                              winner, num_moves, seed, created_at, source, ai_depth)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (game_id, player1_type, player2_type, starting_player, winner, num_moves, seed,
         created_at, source, ai_depth),
    )
    return cursor.lastrowid


def insert_move(conn, game_id, move_number, player, column_played, row_landed, move_time_ms=None):
    """Insert one move. Returns True if it was saved, False if the database rejected it."""
    try:
        conn.execute(
            """INSERT INTO moves (game_id, move_number, player, column_played, row_landed,
                                  move_time_ms)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (game_id, move_number, player, column_played, row_landed, move_time_ms),
        )
        return True
    except sqlite3.IntegrityError as error:
        if "UNIQUE" in str(error):
            print(f"Rejected: move {move_number} of game {game_id} already exists (duplicate move).")
        else:
            print(f"Rejected: move {move_number} of game {game_id} is not valid ({error}).")
        return False


def insert_experiment_game(conn, game_id, stage, opening_id, method1, depth1, method2, depth2):
    """Store the stage, the opening and both methods of a tournament game."""
    conn.execute(
        """INSERT INTO experiment_games (game_id, stage, opening_id, method1, depth1, method2, depth2)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (game_id, stage, opening_id, method1, depth1, method2, depth2),
    )


def insert_uci_positions(conn, positions):
    """Replace all rows of uci_positions with `positions`, a list of (board_string, outcome)."""
    conn.execute("DELETE FROM uci_positions;")
    conn.executemany("INSERT INTO uci_positions (board_string, outcome) VALUES (?, ?)", positions)
    conn.commit()


def count_rows(conn, table):
    """Number of rows in games, moves or uci_positions."""
    if table not in TABLES:
        raise ValueError(f"Unknown table: {table}")
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def get_games(conn, source=None):
    """All games, or the games of one source, ordered by game_id."""
    if source is None:
        return conn.execute("SELECT * FROM games ORDER BY game_id").fetchall()
    return conn.execute("SELECT * FROM games WHERE source = ? ORDER BY game_id", (source,)).fetchall()


def get_game(conn, game_id):
    """One game, or None if it does not exist."""
    return conn.execute("SELECT * FROM games WHERE game_id = ?", (game_id,)).fetchone()


def get_moves(conn, game_id):
    """The moves of one game, in the order they were played."""
    return conn.execute("SELECT * FROM moves WHERE game_id = ? ORDER BY move_number", (game_id,)).fetchall()


def export_table_to_csv(conn, table, csv_path, source=None):
    """Save a table to a CSV file and return the number of rows.

    With source (games and moves only), only the rows of that kind of game are saved.
    """
    if table not in TABLES:
        raise ValueError(f"Unknown table: {table}")
    query, params = f"SELECT * FROM {table}", ()
    if source is not None and table == "games":
        query, params = "SELECT * FROM games WHERE source = ? ORDER BY game_id", (source,)
    elif source is not None and table == "moves":
        query = ("SELECT * FROM moves WHERE game_id IN (SELECT game_id FROM games WHERE source = ?) "
                 "ORDER BY game_id, move_number")
        params = (source,)
    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.read_sql_query(query, conn, params=params)
    df.to_csv(csv_path, index=False)
    return len(df)
