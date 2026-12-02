"""Week 3 tests for saving games, the new columns and run_matches.py (temporary databases only)."""

import itertools
import sqlite3

import pandas as pd

from src.connect_four import database, play_terminal, run_matches
from src.connect_four.ai import MinimaxPlayer
from src.connect_four.game import Game, save_game
from src.connect_four.generate_games import generate_games
from src.connect_four.players import RandomPlayer


def finished_ai_game():
    """Human (player 1) plays column 1 every time, the AI (player 2) answers."""
    game = Game(starting_player=1)
    ai = MinimaxPlayer()
    while not game.is_over:
        if game.current_player == 1:
            first_open = next(c for c in range(7) if game.board[0][c] == 0)
            game.play(first_open + 1)
        else:
            game.play(ai.choose_move(game.board, 2) + 1, move_time_ms=5.0)
    return game


# ----------------------------------------------------------------- NORMAL
def test_save_game_stores_ai_depth_and_move_times(tmp_path):
    db_path = tmp_path / "save.db"
    game = finished_ai_game()
    game_id, warning = save_game(game, "Human", "MinimaxPlayer", seed=1, ai_depth=4, db_path=db_path)
    assert warning is None and game_id >= database.FIRST_EXTRA_GAME_ID

    conn = database.connect(db_path)
    row = database.get_game(conn, game_id)
    moves = database.get_moves(conn, game_id)
    conn.close()
    assert (row["source"], row["ai_depth"], row["num_moves"]) == ("human", 4, len(game.moves))
    assert all(m["move_time_ms"] is None for m in moves if m["player"] == 1)
    assert all(m["move_time_ms"] == 5.0 for m in moves if m["player"] == 2)


def test_old_week2_database_gets_the_new_columns(tmp_path):
    db_path = tmp_path / "old.db"
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE games (game_id INTEGER PRIMARY KEY, player1_type TEXT, player2_type TEXT,
            starting_player INTEGER, winner INTEGER, num_moves INTEGER, seed INTEGER, created_at TEXT);
        CREATE TABLE moves (move_id INTEGER PRIMARY KEY, game_id INTEGER, move_number INTEGER,
            player INTEGER, column_played INTEGER, row_landed INTEGER);
        INSERT INTO games VALUES (1, 'RulePlayer', 'RandomPlayer', 1, 1, 7, 43, '2026-11-26');
    """)
    conn.close()

    conn = database.connect(db_path)
    game = database.get_game(conn, 1)
    move_columns = [row[1] for row in conn.execute("PRAGMA table_info(moves)")]
    conn.close()
    assert game["source"] == "baseline" and game["ai_depth"] is None
    assert "move_time_ms" in move_columns


def test_recreating_week2_data_keeps_same_baseline_and_week3_games(tmp_path):
    db_path = tmp_path / "both.db"
    columns = "game_id, player1_type, player2_type, starting_player, winner, num_moves, seed"
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    baseline_before = conn.execute(f"SELECT {columns} FROM games ORDER BY game_id").fetchall()
    conn.close()

    save_game(finished_ai_game(), "Human", "MinimaxPlayer", 1, ai_depth=4, db_path=db_path)
    run_matches.run_all(depth=2, games_per_starter=1, db_path=db_path, csv_path=None)
    generate_games(db_path=db_path, export_dir=tmp_path)

    conn = database.connect(db_path)
    baseline_after = conn.execute(
        f"SELECT {columns} FROM games WHERE source = 'baseline' ORDER BY game_id").fetchall()
    counts = dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
    conn.close()
    assert [tuple(r) for r in baseline_after] == [tuple(r) for r in baseline_before]
    assert [r["game_id"] for r in baseline_after] == list(range(1, 201))
    assert counts == {"baseline": 200, "human": 1, "match": 4}
    assert len(pd.read_csv(tmp_path / "games.csv")) == 200  # export has only baseline games


def test_run_matches_plays_saves_and_exports_each_matchup(tmp_path):
    db_path, csv_path = tmp_path / "matches.db", tmp_path / "week3_matches.csv"
    text = run_matches.run_all(depth=2, games_per_starter=2, db_path=db_path, csv_path=csv_path)
    assert text.count("Games:        4") == 2
    assert text.count("Illegal moves: 0") == 2
    run_matches.run_all(depth=2, games_per_starter=2, db_path=db_path, csv_path=csv_path)

    df = pd.read_csv(csv_path)
    assert len(df) == 8  # running twice replaces the old match games
    assert set(df["opponent"]) == {"RandomPlayer", "RulePlayer"}
    assert set(df["ai_result"]) <= {"win", "loss", "draw"}
    assert (df["ai_depth"] == 2).all()
    assert df.groupby("opponent")["starting_player"].value_counts().tolist() == [2, 2, 2, 2]


# ----------------------------------------------------------------- EXCEPTIONAL
def test_run_matches_with_zero_games_prints_no_data(tmp_path):
    text = run_matches.run_all(games_per_starter=0, db_path=tmp_path / "zero.db", csv_path=None)
    assert text.count("No data") == 2


def test_game_still_finishes_when_saving_to_fake_database_fails(tmp_path, monkeypatch):
    def broken_insert_game(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(database, "insert_game", broken_insert_game)
    game = finished_ai_game()
    game_id, warning = save_game(game, "Human", "MinimaxPlayer", 1, ai_depth=4,
                                 db_path=tmp_path / "fake.db")
    assert game.is_over
    assert game_id is None
    assert warning == "Warning: the game was not saved to the database (disk I/O error)."


def test_save_game_when_database_cannot_be_opened_returns_warning(tmp_path):
    game_id, warning = save_game(finished_ai_game(), "Human", "MinimaxPlayer", 1,
                                 db_path=tmp_path)  # a folder, not a database file
    assert game_id is None
    assert warning.startswith("Warning: the game was not saved")


def test_terminal_game_survives_bad_input_and_failed_save(tmp_path, monkeypatch, capsys):
    def broken_create_database(*args, **kwargs):
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(database, "create_database", broken_create_database)
    menu_answers = ["5", "x", "3", "1"]  # two wrong choices, then AI opponent, then "you start"
    move_answers = itertools.cycle(["a", "", "9", "0", "1", "2", "3", "4", "5", "6", "7"])
    answers = itertools.chain(menu_answers, move_answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    play_terminal.play(db_path=tmp_path / "unused.db")

    out = capsys.readouterr().out
    assert "Please type one of" in out
    assert "'a' is not a number" in out
    assert "Column 9 is outside the board" in out
    assert "Warning: the game was not saved to the database (unable to open database file)." in out


def test_terminal_game_quits_cleanly_on_q(monkeypatch, capsys, tmp_path):
    answers = iter(["1", "1", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    play_terminal.play(db_path=tmp_path / "q.db")
    assert "Game stopped." in capsys.readouterr().out


def test_illegal_move_by_a_player_is_counted_not_played():
    class CheatingPlayer(RandomPlayer):
        def choose_move(self, board, player):
            return 9

    game, illegal = run_matches.play_one_game(MinimaxPlayer(depth=1), CheatingPlayer(), 2)
    assert illegal == 1 and game.moves == []
