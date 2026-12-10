"""Week 5 tests for the experiment. Every test uses temporary databases and folders."""

import json
import sqlite3
from collections import Counter

import pandas as pd
import pytest

from src.connect_four import database, run_matches
from src.connect_four.ai import MinimaxPlayer
from src.connect_four.evaluation import eval_matches, puzzles
from src.connect_four.experiment import failures, game_metrics, games, openings, positions, run_week5
from src.connect_four.experiment.methods import METHODS
from src.connect_four.game import Game, save_game
from src.connect_four.generate_games import generate_games
from src.connect_four.players import RandomPlayer

WINNING_PUZZLES = ["P01", "P02", "P03", "P07", "P08", "P09"]  # win_now and win_before_block


def load_uci_export(db_path):
    """Copy the UCI positions from data/exports into a temporary database (same position_ids)."""
    df = pd.read_csv(database.EXPORT_DIR / "uci_positions.csv", dtype={"board_string": str})
    df = df.sort_values("position_id")
    conn = database.create_database(db_path)
    database.insert_uci_positions(conn, list(zip(df["board_string"], df["outcome"])))
    conn.close()


def save_one_human_game(db_path):
    game, opponent = Game(), RandomPlayer(seed=5)
    while not game.is_over:
        if game.current_player == 1:
            game.play(next(c for c in range(7) if game.board[0][c] == 0) + 1)
        else:
            game.play(opponent.choose_move(game.board, 2) + 1)
    save_game(game, "Human", "RandomPlayer", 5, db_path=db_path)


@pytest.fixture(scope="module")
def small_run(tmp_path_factory):
    """A small version of the whole experiment on a database that has every earlier kind of game."""
    folder = tmp_path_factory.mktemp("week5")
    db_path, out_dir = folder / "experiment.db", folder / "results"
    generate_games(db_path=db_path, export_dir=None)
    save_one_human_game(db_path)
    run_matches.run_all(games_per_starter=1, db_path=db_path, csv_path=None)
    eval_matches.play_eval_games(db_path, games_per_starter=1)
    load_uci_export(db_path)
    before = run_week5.earlier_games(db_path)
    result = run_week5.run(db_path, out_dir, n_openings=1, games_per_starter=1, uci_size=3)
    return {"db_path": db_path, "out_dir": out_dir, "before": before, "result": result}


# ----------------------------------------------------------------- TEST DATA
def test_every_opening_is_valid_unique_and_has_4_moves():
    opening_list = openings.load_openings()
    assert len(opening_list) == openings.NUMBER_OF_OPENINGS == 50
    assert openings.opening_problems(opening_list) == []
    assert all(len(o["moves"]) == 4 for o in opening_list)
    assert len({tuple(o["board"]) for o in opening_list}) == 50


def test_openings_are_made_again_the_same_from_the_seed():
    assert openings.generate_openings()[0] == openings.load_openings()


def test_opening_check_rejects_duplicates_wrong_length_and_three_in_a_row():
    good = {"id": 1, "moves": [4, 4, 3, 3], "board": openings.board_rows(openings.play_opening([4, 4, 3, 3]))}
    assert openings.opening_problems([good]) == []
    assert "duplicate" in " ".join(openings.opening_problems([good, {**good, "id": 2}]))
    assert "4 moves" in " ".join(openings.opening_problems([{**good, "moves": [4, 4, 3]}]))
    three = openings.play_opening([1, 1, 2, 2, 3, 3])
    assert openings.has_open_three(three)


def test_every_method_gets_exactly_the_same_openings():
    opening_list = openings.load_openings()
    schedule = games.tournament_schedule(opening_list)
    assert len(games.PAIRS) == 6 and len(schedule) == 600
    for method in METHODS:
        used = Counter(e["opening_id"] for e in schedule if method in (e["player1"], e["player2"]))
        assert used == {o["id"]: 6 for o in opening_list}  # 3 opponents x 2 games


def test_every_method_gets_the_same_puzzles(small_run):
    rows = small_run["result"]["puzzle_rows"]
    valid, _ = puzzles.load_puzzles(verbose=False)
    for method in METHODS:
        assert [r["puzzle_id"] for r in rows if r["method"] == method] == [p["id"] for p in valid]


def test_every_depth_gets_the_same_uci_ids_as_week4():
    sample = positions.load_uci_sample()
    week4 = pd.read_csv(database.PROJECT_ROOT / "results" / "week4" / "uci_sample_ids.csv")
    assert len(sample) == 3000 and len(set(sample)) == 3000
    assert [pid for pid, _ in sample] == list(week4["position_id"])
    boards = ["".join(o["board"]).translate(str.maketrans(".XO", "012")) for o in openings.load_openings()[:2]]
    results = positions.evaluate_uci([(i, b, "draw") for i, b in enumerate(boards)], [2, 4, 6])
    assert [[r["position_id"] for r in results[d]] for d in (2, 4, 6)] == [[0, 1]] * 3


# ----------------------------------------------------------------- TOURNAMENT
def test_tournament_swaps_who_moves_next_for_each_opening():
    schedule = games.tournament_schedule(openings.load_openings())
    for a, b in games.PAIRS:
        for opening_id in range(1, 51):
            two = [e for e in schedule if {e["player1"], e["player2"]} == {a, b} and e["opening_id"] == opening_id]
            assert sorted((e["player1"], e["player2"]) for e in two) == sorted([(a, b), (b, a)])
            assert all(e["starting_player"] == 1 for e in two)  # after 4 moves player 1 (X) moves next


def test_scores_of_a_pair_add_up_to_100_games(tmp_path):
    db_path = tmp_path / "pair.db"
    pair = [("RulePlayer", "Minimax d2")]
    games.play_and_save(games.tournament_schedule(openings.load_openings(), pair), db_path, verbose=False)
    conn = database.connect(db_path)
    row = game_metrics.pair_results(games.load_games(conn, "tournament"), pair)[0]
    conn.close()
    assert row["games"] == 100
    assert row["a_wins"] + row["a_losses"] + row["draws"] == 100
    assert row["a_score"] + row["b_score"] == 100


def test_rule_player_plays_the_same_way_every_run():
    entry = games.tournament_schedule(openings.load_openings()[:1], [("RulePlayer", "Minimax d2")])[0]
    first, second = games.play_game(entry), games.play_game(entry)
    assert [m["column"] for m in first.moves] == [m["column"] for m in second.moves]


# ----------------------------------------------------------------- RESULTS
def test_comparison_table_has_one_row_per_method_and_no_empty_main_values(small_run):
    table = pd.read_csv(small_run["out_dir"] / "comparison_table.csv")
    main = ["tournament_score_pct", "win_rate_vs_random_pct", "puzzle_solved_pct", "uci_macro_f1",
            "median_move_ms", "max_move_ms"]
    assert list(table["method"]) == list(METHODS)
    assert not table[main].isna().any().any()
    assert table.loc[table["method"] == "RulePlayer", "uci_macro_f1"].iloc[0] == "not applicable"


def test_result_files_and_graphs_are_written(small_run):
    out = small_run["out_dir"]
    for name in ["raw_games.csv", "comparison_table.csv", "tournament_crosstable.csv", "puzzle_results.csv",
                 "uci_metrics.csv", "model_log.csv", "move_times.csv", "failure_cases.csv"]:
        assert (out / name).exists(), name
    assert len(small_run["result"]["graphs"]) == 4 and all(p.exists() for p in small_run["result"]["graphs"])
    assert len(pd.read_csv(out / "model_log.csv")) == 4


def test_depth_6_and_depth_4_choose_a_winning_move_when_there_is_one():
    by_id = {p["id"]: p for p in json.loads(puzzles.PUZZLES_PATH.read_text(encoding="utf-8"))}
    for puzzle_id in WINNING_PUZZLES:
        puzzle = by_id[puzzle_id]
        board, player = puzzles.parse_board(puzzle["board"]), puzzles.PLAYER_NUMBERS[puzzle["to_move"]]
        for depth in (4, 6):
            assert MinimaxPlayer(depth).choose_move(board, player) + 1 in puzzle["correct_columns"]


def test_forced_win_is_found_and_counted_in_plies():
    board = openings.play_opening([1, 1, 2, 2, 3, 3])  # X to move, three in a row on the bottom
    assert failures.forced_win_plies(board, 1) == 1
    assert failures.forced_win_plies(openings.play_opening([]), 1) is None


def test_move_time_statistics():
    row = game_metrics.move_time_row("Minimax d4", [10, 20, 30, 40, 2000])
    assert (row["median_ms"], row["p95_ms"], row["max_ms"], row["under_1s_pct"]) == (30, 2000, 2000, 80.0)


# ----------------------------------------------------------------- DATABASE
def test_earlier_results_are_unchanged(small_run):
    db_path = small_run["db_path"]
    assert run_week5.earlier_games(db_path) == small_run["before"]
    conn = database.connect(db_path)
    counts = dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
    stored = conn.execute("SELECT method1, depth1, method2, depth2 FROM experiment_games").fetchall()
    conn.close()
    assert counts == {"baseline": 200, "human": 1, "match": 4, "eval": 4, "experiment": 12 + 6}
    assert ("Minimax d6", 6, "Minimax d4", 4) in [tuple(r) for r in stored]


def test_running_a_stage_again_replaces_only_its_own_games(tmp_path):
    db_path = tmp_path / "again.db"
    generate_games(db_path=db_path, export_dir=None)
    schedule = games.vs_random_schedule(["Minimax d2"], games_per_starter=1)
    games.play_and_save(schedule, db_path, verbose=False)
    before = run_week5.earlier_games(db_path)
    games.play_and_save(schedule, db_path, verbose=False)
    conn = database.connect(db_path)
    assert len(games.load_games(conn, "vs_random")) == 2
    conn.close()
    assert run_week5.earlier_games(db_path) == before


def test_week4_database_is_upgraded_to_accept_experiment_games(tmp_path):
    db_path = tmp_path / "week4.db"
    week4_schema = database.SCHEMA_PATH.read_text(encoding="utf-8").replace(
        database.SOURCE_CHECK, database.WEEK4_SOURCE_CHECK)
    conn = sqlite3.connect(db_path)
    conn.executescript(week4_schema)
    conn.execute("INSERT INTO games VALUES (1001, 'MinimaxPlayer', 'RandomPlayer', 1, 1, 7, 10000, 'x', 'eval', 4)")
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'experiment', 4)")
    conn.close()

    conn = database.connect(db_path)
    conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'experiment', 4)")
    assert [tuple(r) for r in conn.execute("SELECT game_id, source FROM games ORDER BY game_id")] == [
        (1001, "eval"), (1002, "experiment")]
    conn.close()
