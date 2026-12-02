"""Baseline results summary, read from the database.

    python -m src.connect_four.report

Prints win/loss/draw numbers for RulePlayer vs RandomPlayer (all games and
split by who started) and game length statistics. Also saves the summary to
data/exports/baseline_summary.csv.
"""

import csv
from pathlib import Path

from . import database

NO_DATA = "No data"
CSV_COLUMNS = ["group", "games", "rule_wins", "random_wins", "draws", "rule_win_rate_pct",
               "avg_moves", "min_moves", "max_moves"]


def winner_type(game):
    """Return the player type that won this game ("RulePlayer", "RandomPlayer") or "Draw"."""
    if game["winner"] == 0:
        return "Draw"
    return game["player1_type"] if game["winner"] == 1 else game["player2_type"]


def starter_type(game):
    """Return the player type that made the first move in this game."""
    return game["player1_type"] if game["starting_player"] == 1 else game["player2_type"]


def summarize_group(name, games):
    """Compute the statistics for a list of games. Returns None if the list is empty."""
    if len(games) == 0:
        return None
    results = [winner_type(game) for game in games]
    lengths = [game["num_moves"] for game in games]
    rule_wins = results.count("RulePlayer")
    return {
        "group": name,
        "games": len(games),
        "rule_wins": rule_wins,
        "random_wins": results.count("RandomPlayer"),
        "draws": results.count("Draw"),
        "rule_win_rate_pct": round(100 * rule_wins / len(games), 2),
        "avg_moves": round(sum(lengths) / len(lengths), 2),
        "min_moves": min(lengths),
        "max_moves": max(lengths),
    }


def compute_summary(conn):
    """Return a list of summary rows (All, RulePlayer started, RandomPlayer started).

    Returns None if there are no games, so we never divide by zero.
    """
    games = database.get_games(conn, source="baseline")
    if len(games) == 0:
        return None
    rows = [summarize_group("All games", games)]
    for starter in ("RulePlayer", "RandomPlayer"):
        group = [game for game in games if starter_type(game) == starter]
        row = summarize_group(f"{starter} started", group)
        if row is not None:
            rows.append(row)
    return rows


def format_summary(rows):
    """Turn the summary rows into readable text. Returns "No data" if rows is None."""
    if not rows:
        return NO_DATA
    lines = ["Baseline results: RulePlayer vs RandomPlayer", ""]
    for row in rows:
        lines.append(f"{row['group']}:")
        lines.append(f"  Games:              {row['games']}")
        lines.append(f"  RulePlayer wins:    {row['rule_wins']}")
        lines.append(f"  RandomPlayer wins:  {row['random_wins']}")
        lines.append(f"  Draws:              {row['draws']}")
        lines.append(f"  RulePlayer win rate: {row['rule_win_rate_pct']:.2f}%")
        lines.append(f"  Game length (moves): average {row['avg_moves']:.2f}, "
                     f"shortest {row['min_moves']}, longest {row['max_moves']}")
        lines.append("")
    return "\n".join(lines).rstrip()


def save_summary_csv(rows, csv_path):
    """Save the summary rows to a CSV file (one row saying "No data" if there are no games)."""
    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        if rows:
            writer.writerows(rows)
        else:
            writer.writerow({"group": NO_DATA})


def build_report(db_path=database.DB_PATH,
                 csv_path=database.EXPORT_DIR / "baseline_summary.csv"):
    """Read the database, save the CSV and return the report text."""
    if not Path(db_path).exists():
        rows = None
    else:
        conn = database.connect(db_path)
        rows = compute_summary(conn)
        conn.close()
    if csv_path is not None:
        save_summary_csv(rows, csv_path)
    return format_summary(rows)


def main():
    print(build_report())
    print(f"\nSaved: {database.EXPORT_DIR / 'baseline_summary.csv'}")


if __name__ == "__main__":
    main()
