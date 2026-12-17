"""A small demo data set in data/demo, small enough to keep in git.

    python -m src.connect_four.demo           (make the files from the full database)

games.csv and moves.csv: 20 baseline games (game_id 1-10, RulePlayer starts; 101-110,
RandomPlayer starts) with all their moves. uci_positions.csv: 100 UCI positions, a stratified
sample (seed 42) with their original position_id. build_demo_database() turns the files into a
database, so the tests and the quick evaluation run without the full data.
"""

from pathlib import Path

import pandas as pd

from . import database
from .evaluation.uci import stratified_sample

DEMO_DIR = database.DATA_DIR / "demo"
DEMO_GAME_IDS = list(range(1, 11)) + list(range(101, 111))
DEMO_POSITIONS = 100
DEMO_SEED = 42


def make_demo_files(db_path=database.DB_PATH, demo_dir=DEMO_DIR):
    """Write the three demo CSV files from the full database. Returns their row counts."""
    demo_dir = Path(demo_dir)
    demo_dir.mkdir(parents=True, exist_ok=True)
    conn = database.connect(db_path)
    marks = ",".join("?" * len(DEMO_GAME_IDS))
    games = pd.read_sql_query(f"SELECT * FROM games WHERE source = 'baseline' AND game_id IN ({marks}) "
                              "ORDER BY game_id", conn, params=DEMO_GAME_IDS)
    moves = pd.read_sql_query(f"SELECT * FROM moves WHERE game_id IN ({marks}) ORDER BY game_id, move_number",
                              conn, params=DEMO_GAME_IDS)
    positions = conn.execute("SELECT position_id, outcome FROM uci_positions").fetchall()
    ids = [pid for pid, _ in stratified_sample([tuple(p) for p in positions], DEMO_POSITIONS, DEMO_SEED)]
    uci = pd.read_sql_query(f"SELECT * FROM uci_positions WHERE position_id IN ({','.join('?' * len(ids))}) "
                            "ORDER BY position_id", conn, params=ids)
    conn.close()
    games.to_csv(demo_dir / "games.csv", index=False)
    moves.to_csv(demo_dir / "moves.csv", index=False)
    uci.to_csv(demo_dir / "uci_positions.csv", index=False)
    return {"games": len(games), "moves": len(moves), "uci_positions": len(uci)}


def build_demo_database(db_path, demo_dir=DEMO_DIR):
    """Create a new database at db_path with the demo games, moves and UCI positions."""
    demo_dir = Path(demo_dir)
    conn = database.create_database(db_path, reset=True)
    games = pd.read_csv(demo_dir / "games.csv")
    moves = pd.read_csv(demo_dir / "moves.csv")
    uci = pd.read_csv(demo_dir / "uci_positions.csv", dtype={"board_string": str})
    for game in games.to_dict("records"):
        database.insert_game(conn, game["player1_type"], game["player2_type"], int(game["starting_player"]),
                             int(game["winner"]), int(game["num_moves"]), int(game["seed"]),
                             game_id=int(game["game_id"]), created_at=game["created_at"], source=game["source"])
    for move in moves.to_dict("records"):
        database.insert_move(conn, int(move["game_id"]), int(move["move_number"]), int(move["player"]),
                             int(move["column_played"]), int(move["row_landed"]))
    conn.executemany("INSERT INTO uci_positions (position_id, board_string, outcome) VALUES (?, ?, ?)",
                     [(int(r.position_id), r.board_string, r.outcome) for r in uci.itertuples()])
    conn.commit()
    return conn


def main():
    counts = make_demo_files()
    print(f"Saved to {DEMO_DIR}: {counts['games']} games, {counts['moves']} moves, "
          f"{counts['uci_positions']} UCI positions")


if __name__ == "__main__":
    main()
