"""Tests for the baseline report in report.py (using temporary databases)."""

import csv

from src.connect_four import database, report
from src.connect_four.generate_games import generate_games


def test_report_with_zero_games_returns_no_data(tmp_path):
    db_path = tmp_path / "empty.db"
    database.create_database(db_path).close()
    csv_path = tmp_path / "summary.csv"
    assert report.build_report(db_path, csv_path) == "No data"
    with open(csv_path, encoding="utf-8") as file:
        assert list(csv.DictReader(file))[0]["group"] == "No data"


def test_report_when_database_file_is_missing_returns_no_data(tmp_path):
    assert report.build_report(tmp_path / "does_not_exist.db", csv_path=None) == "No data"


def test_report_numbers_for_a_small_known_example(tmp_path):
    conn = database.create_database(tmp_path / "small.db")
    # RulePlayer is player 1, RandomPlayer is player 2.
    database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 1, 7, 1)    # Rule starts, Rule wins
    database.insert_game(conn, "RulePlayer", "RandomPlayer", 1, 2, 10, 2)   # Rule starts, Random wins
    database.insert_game(conn, "RulePlayer", "RandomPlayer", 2, 0, 42, 3)   # Random starts, draw
    database.insert_game(conn, "RulePlayer", "RandomPlayer", 2, 1, 9, 4)    # Random starts, Rule wins
    conn.commit()
    rows = report.compute_summary(conn)
    conn.close()

    all_games, rule_started, random_started = rows
    assert (all_games["games"], all_games["rule_wins"], all_games["random_wins"], all_games["draws"]) == (4, 2, 1, 1)
    assert all_games["rule_win_rate_pct"] == 50.0
    assert (all_games["avg_moves"], all_games["min_moves"], all_games["max_moves"]) == (17.0, 7, 42)
    assert (rule_started["games"], rule_started["rule_wins"], rule_started["random_wins"]) == (2, 1, 1)
    assert (random_started["games"], random_started["rule_wins"], random_started["draws"]) == (2, 1, 1)


def test_report_totals_add_up_for_the_200_games(tmp_path):
    db_path = tmp_path / "games.db"
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    all_games, rule_started, random_started = report.compute_summary(conn)
    conn.close()
    assert all_games["games"] == 200
    assert all_games["rule_wins"] + all_games["random_wins"] + all_games["draws"] == 200
    assert rule_started["games"] == random_started["games"] == 100
    assert rule_started["rule_wins"] + random_started["rule_wins"] == all_games["rule_wins"]
    assert 7 <= all_games["min_moves"] <= all_games["avg_moves"] <= all_games["max_moves"] <= 42


def test_report_text_contains_win_rate(tmp_path):
    db_path = tmp_path / "games.db"
    generate_games(db_path=db_path, export_dir=None)
    text = report.build_report(db_path, csv_path=tmp_path / "summary.csv")
    assert "RulePlayer win rate" in text
    assert "RulePlayer started" in text and "RandomPlayer started" in text
