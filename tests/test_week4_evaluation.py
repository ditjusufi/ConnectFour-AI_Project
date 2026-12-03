"""Week 4 tests for the evaluation scripts. Every test uses temporary databases and folders."""

import random
import sqlite3

import pandas as pd
import pytest

from src.connect_four import database, run_matches
from src.connect_four.ai import MinimaxPlayer
from src.connect_four.board import create_board, drop_piece, is_game_over, legal_moves
from src.connect_four.evaluation import eval_matches, eval_uci, kpi_summary, make_graphs, playtest
from src.connect_four.game import Game, save_game
from src.connect_four.generate_games import generate_games
from src.connect_four.players import RandomPlayer

HEADER = "participant,games_played,games_won_by_human,clarity_score,challenge_score,fun_score,comment\n"


def source_counts(db_path):
    conn = database.connect(db_path)
    counts = dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
    conn.close()
    return counts


def save_one_human_game(db_path):
    game, opponent = Game(), RandomPlayer(seed=5)
    while not game.is_over:
        if game.current_player == 1:
            game.play(next(c for c in range(7) if game.board[0][c] == 0) + 1)
        else:
            game.play(opponent.choose_move(game.board, 2) + 1)
    save_game(game, "Human", "RandomPlayer", 5, db_path=db_path)


# ----------------------------------------------------------------- DATA INTEGRITY
def test_eval_games_do_not_change_baseline_match_or_human_games(tmp_path):
    db_path = tmp_path / "all.db"
    generate_games(db_path=db_path, export_dir=None)
    save_one_human_game(db_path)
    run_matches.run_all(games_per_starter=1, db_path=db_path, csv_path=None)
    before = source_counts(db_path)

    eval_matches.play_eval_games(db_path, games_per_starter=1)
    eval_matches.play_eval_games(db_path, games_per_starter=1)  # a second run replaces the eval games
    after = source_counts(db_path)
    assert before == {"baseline": 200, "human": 1, "match": 4}
    assert after == {**before, "eval": 4}


def test_week3_database_accepts_eval_games_after_upgrade(tmp_path):
    db_path = tmp_path / "week3.db"
    week3_schema = database.SCHEMA_PATH.read_text(encoding="utf-8").replace(
        database.SOURCE_CHECK, database.OLD_SOURCE_CHECK)
    conn = sqlite3.connect(db_path)
    conn.executescript(week3_schema)
    conn.execute("INSERT INTO games VALUES (1001, 'Human', 'MinimaxPlayer', 1, 2, 1, 7, 'x', 'human', 4)")
    conn.execute("INSERT INTO moves (game_id, move_number, player, column_played, row_landed) "
                 "VALUES (1001, 1, 1, 3, 5)")
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'eval', 4)")
    conn.close()

    conn = database.connect(db_path)  # upgrades the table
    conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'eval', 4)")
    assert database.count_rows(conn, "games") == 2 and database.count_rows(conn, "moves") == 1
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert database.insert_move(conn, 9999, 1, 1, 3, 5) is False  # foreign key still enforced
    conn.close()


def test_evaluate_matches_computes_metrics_from_the_database(tmp_path):
    db_path = tmp_path / "eval.db"
    generate_games(db_path=db_path, export_dir=None)
    eval_matches.play_eval_games(db_path, games_per_starter=2)
    rows = {r["matchup"]: r for r in eval_matches.evaluate(db_path, out_dir=tmp_path)}
    assert rows["Rule vs Random (baseline)"]["win_rate_pct"] == 96.5
    assert rows["Rule vs Random (baseline)"]["timed_moves"] == 0
    for name in ("AI vs Random", "AI vs Rule"):
        r = rows[name]
        assert r["games"] == 4 and r["wins"] + r["losses"] + r["draws"] == 4
        assert r["illegal_moves"] == 0
        assert r["median_move_ms"] <= r["p95_move_ms"] <= r["max_move_ms"]
    assert len(pd.read_csv(tmp_path / "match_results.csv")) == 3


def test_replay_finds_an_illegal_stored_move():
    game = {"starting_player": 1}
    moves = [{"player": 1 + i % 2, "column_played": 0} for i in range(7)]  # 7th disc does not fit
    assert eval_matches.replay_illegal_moves(game, moves) == 1


def test_uci_sample_is_stratified():
    positions = [(i, "win") for i in range(600)] + [(600 + i, "loss") for i in range(300)] + \
                [(900 + i, "draw") for i in range(100)]
    sample = eval_uci.stratified_sample(positions, 100)
    outcomes = [outcome for _, outcome in sample]
    assert len(sample) == 100 and len(set(sample)) == 100
    assert (outcomes.count("win"), outcomes.count("loss"), outcomes.count("draw")) == (60, 30, 10)


def test_uci_sample_is_the_same_every_run_and_sums_to_the_size():
    rng = random.Random(1)
    positions = [(i, rng.choice(["win", "win", "loss", "draw"])) for i in range(1000)]
    first = eval_uci.stratified_sample(positions, 333)
    assert first == eval_uci.stratified_sample(list(reversed(positions)), 333)
    assert len(first) == 333


def test_uci_search_picks_the_same_column_as_the_ai():
    rng = random.Random(3)
    for _ in range(15):
        board, player = create_board(), 1
        for _ in range(rng.randint(0, 12)):
            if is_game_over(board):
                break
            drop_piece(board, rng.choice(legal_moves(board)), player)
            player = 3 - player
        if not is_game_over(board):
            column, _ = eval_uci.best_move_and_score(board, player)
            assert column == MinimaxPlayer().choose_move(board, player)


def test_uci_prediction_uses_the_threshold():
    assert eval_uci.predict(eval_uci.WIN_THRESHOLD + 1) == "win"
    assert eval_uci.predict(-eval_uci.WIN_THRESHOLD - 1) == "loss"
    assert eval_uci.predict(eval_uci.WIN_THRESHOLD) == "draw"


# ----------------------------------------------------------------- EMPTY DATA
def test_match_metrics_with_zero_games_have_no_division_by_zero():
    row = eval_matches.matchup_metrics("AI vs Random", "MinimaxPlayer", "RandomPlayer", [])
    assert row["games"] == 0 and row["win_rate_pct"] is None and row["median_move_ms"] is None
    assert "No data" in eval_matches.format_results([row])


def test_uci_with_zero_positions_gives_no_data():
    assert eval_uci.stratified_sample([], 3000) == []
    assert "No data" in eval_uci.format_report("AI", None)


def test_missing_playtest_file_and_no_human_games_give_no_data(tmp_path):
    database.create_database(tmp_path / "empty.db").close()
    questionnaire, games, problems = playtest.run(tmp_path / "missing.csv", tmp_path / "empty.db", tmp_path)
    assert questionnaire is None and games is None
    assert playtest.format_summary(questionnaire, games, problems).count("No data") == 2
    assert list(pd.read_csv(tmp_path / "playtest_summary.csv")["value"]) == ["No data", "No data"]


def test_playtest_template_rows_without_answers_count_as_no_data():
    rows, problems = playtest.read_playtest(database.DATA_DIR / "playtest_template.csv")
    assert rows == [] and problems == []
    assert playtest.summarize_questionnaire(rows) is None


def test_playtest_averages_and_invalid_rows(tmp_path):
    path = tmp_path / "playtest.csv"
    path.write_text(HEADER + "P1,4,1,5,4,5,nice\nP2,2,0,3,4,3,\nAnna,3,1,5,5,5,\nP3,2,3,5,5,5,\n"
                    "P4,1,0,6,5,5,\n", encoding="utf-8")
    rows, problems = playtest.read_playtest(path)
    summary = playtest.summarize_questionnaire(rows)
    assert summary["participants"] == 2
    assert (summary["average_clarity_score"], summary["average_fun_score"]) == (4.0, 4.0)
    assert summary["average_all_scores"] == pytest.approx(4.0)
    assert summary["human_win_rate_pct"] == pytest.approx(100 / 6)
    assert len(problems) == 3  # a name, more wins than games, a score of 6


def test_kpis_without_any_results_are_no_data(tmp_path):
    rows = kpi_summary.build_kpis(None, tmp_path)
    assert [r["status"] for r in rows] == ["NO DATA"] * 6


def test_kpis_are_met_or_not_met_from_the_csv_files(tmp_path):
    pd.DataFrame([
        {"matchup": "AI vs Random", "win_rate_pct": 100.0, "illegal_moves": 0, "median_move_ms": 10.0},
        {"matchup": "AI vs Rule", "win_rate_pct": 75.0, "illegal_moves": 0, "median_move_ms": 20.0},
    ]).to_csv(tmp_path / "match_results.csv", index=False)
    tests = {"passed": 10, "failed": 0, "skipped": 1, "ok": True}
    status = {r["kpi"]: r["status"] for r in kpi_summary.build_kpis(tests, tmp_path)}
    assert status == {"All unit tests pass": "MET", "Illegal AI moves": "MET",
                      "AI win rate vs RandomPlayer": "MET", "AI win rate vs RulePlayer": "NOT MET",
                      "Median AI move time (slower match-up)": "MET",
                      "Player average score (playtest)": "NO DATA"}


def test_graphs_are_skipped_with_no_data_when_csv_files_are_missing(tmp_path):
    saved, skipped = make_graphs.make_graphs(tmp_path)
    assert saved == [] and len(skipped) == 5
