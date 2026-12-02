"""SQLite database helpers: create the database, insert rows, read rows, export CSV.

Every function takes the database path or connection as a parameter,
so the tests can use a temporary database instead of the real one.
"""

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


def connect(db_path=DB_PATH):
    """Open a connection to the database with foreign keys switched on."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # rows can be read like dictionaries: row["winner"]
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def create_database(db_path=DB_PATH, reset=False):
    """Create the tables from schema.sql.

    If reset is True, the old database file is deleted first,
    so a rebuild never keeps old or duplicate data.
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = connect(db_path)
    conn.executescript(schema)
    conn.commit()
    return conn


def reset_game_tables(conn):
    """Delete and recreate only the games and moves tables.

    uci_positions is not touched, so the UCI data stays in the database.
    moves is dropped first because it has a foreign key to games.
    """
    conn.execute("DROP TABLE IF EXISTS moves;")
    conn.execute("DROP TABLE IF EXISTS games;")
    # The schema uses CREATE TABLE IF NOT EXISTS, so only the dropped tables are created again.
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


def insert_game(conn, player1_type, player2_type, starting_player, winner, num_moves, seed,
                game_id=None, created_at=None):
    """Insert one game and return its game_id."""
    if created_at is None:
        created_at = datetime.now().isoformat(timespec="seconds")
    cursor = conn.execute(
        """INSERT INTO games (game_id, player1_type, player2_type, starting_player,
                              winner, num_moves, seed, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (game_id, player1_type, player2_type, starting_player, winner, num_moves, seed, created_at),
    )
    return cursor.lastrowid


def insert_move(conn, game_id, move_number, player, column_played, row_landed):
    """Insert one move. Returns True if it was saved, False if it was rejected.

    A duplicate move (same game_id and move_number) or any value that breaks
    a CHECK / FOREIGN KEY rule is rejected with a clear message instead of crashing.
    """
    try:
        conn.execute(
            """INSERT INTO moves (game_id, move_number, player, column_played, row_landed)
               VALUES (?, ?, ?, ?, ?)""",
            (game_id, move_number, player, column_played, row_landed),
        )
        return True
    except sqlite3.IntegrityError as error:
        if "UNIQUE" in str(error):
            print(f"Rejected: move {move_number} of game {game_id} already exists (duplicate move).")
        else:
            print(f"Rejected: move {move_number} of game {game_id} is not valid ({error}).")
        return False


def insert_uci_positions(conn, positions):
    """Replace all rows of uci_positions with `positions`, a list of (board_string, outcome)."""
    conn.execute("DELETE FROM uci_positions;")
    conn.executemany(
        "INSERT INTO uci_positions (board_string, outcome) VALUES (?, ?)", positions
    )
    conn.commit()


def count_rows(conn, table):
    """Return the number of rows in a table."""
    if table not in ("games", "moves", "uci_positions"):
        raise ValueError(f"Unknown table: {table}")
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def get_games(conn):
    """Return all games, ordered by game_id."""
    return conn.execute("SELECT * FROM games ORDER BY game_id").fetchall()


def get_game(conn, game_id):
    """Return one game, or None if it does not exist."""
    return conn.execute("SELECT * FROM games WHERE game_id = ?", (game_id,)).fetchone()


def get_moves(conn, game_id):
    """Return the moves of one game, in the order they were played."""
    return conn.execute(
        "SELECT * FROM moves WHERE game_id = ? ORDER BY move_number", (game_id,)
    ).fetchall()


def export_table_to_csv(conn, table, csv_path):
    """Save a whole table to a CSV file. Returns the number of rows written."""
    if table not in ("games", "moves", "uci_positions"):
        raise ValueError(f"Unknown table: {table}")
    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
    df.to_csv(csv_path, index=False)
    return len(df)
