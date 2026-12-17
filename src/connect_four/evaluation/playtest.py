"""Playtest summary: questionnaire answers and human games against the computer.

Reads data/playtest.csv (copy data/playtest_template.csv and fill it in) and the human games
from the database (source 'human', opponent MinimaxPlayer). Participants are only P1, P2, ...
(no names or other personal data). Missing data is reported as "No data".
"""

import csv
import re

from .. import database
from .metrics import NO_DATA, mean, median, percentage, rounded

PLAYTEST_PATH = database.DATA_DIR / "playtest.csv"
SCORE_COLUMNS = ["clarity_score", "challenge_score", "fun_score"]
COUNT_COLUMNS = ["games_played", "games_won_by_human"]


def read_playtest(path=PLAYTEST_PATH):
    """Return (valid rows, problems), or (None, []) if the file does not exist.

    A row is skipped (with a message) if the participant is not P1, P2, ..., a count is not a
    whole number, more games are won than played, or a score is not 1-5. Empty rows are ignored.
    """
    if not path.exists():
        return None, []
    rows, problems = [], []
    with open(path, newline="", encoding="utf-8-sig") as file:
        for line, row in enumerate(csv.DictReader(file), start=2):
            if not any(row.get(c, "").strip() for c in COUNT_COLUMNS + SCORE_COLUMNS):
                continue
            participant = (row.get("participant") or "").strip()
            try:
                played, won = (int(row[c]) for c in COUNT_COLUMNS)
                scores = {c: int(row[c]) for c in SCORE_COLUMNS}
            except (TypeError, ValueError):
                problems.append(f"line {line}: counts and scores must be whole numbers")
                continue
            if not re.fullmatch(r"P\d+", participant):
                problems.append(f"line {line}: participant must be P1, P2, ... (no names)")
            elif not 0 <= won <= played:
                problems.append(f"line {line}: games_won_by_human must be between 0 and games_played")
            elif not all(1 <= s <= 5 for s in scores.values()):
                problems.append(f"line {line}: scores must be from 1 to 5")
            else:
                rows.append({"participant": participant, "games_played": played,
                             "games_won_by_human": won, **scores})
    return rows, problems


def summarize_questionnaire(rows):
    """Averages of the three scores and the human win rate, or None if there are no rows."""
    if not rows:
        return None
    averages = {c: mean(r[c] for r in rows) for c in SCORE_COLUMNS}
    played = sum(r["games_played"] for r in rows)
    return {"participants": len(rows), **{f"average_{c}": v for c, v in averages.items()},
            "average_all_scores": mean(averages.values()),
            "games_played": played,
            "human_win_rate_pct": percentage(sum(r["games_won_by_human"] for r in rows), played)}


def summarize_human_games(conn):
    """Human games against MinimaxPlayer from the database, or None if there are none."""
    games = conn.execute("SELECT game_id, winner FROM games WHERE source = 'human' "
                         "AND player2_type = 'MinimaxPlayer'").fetchall()
    if not games:
        return None
    times = [row[0] for row in conn.execute(
        "SELECT m.move_time_ms FROM moves m JOIN games g ON g.game_id = m.game_id "
        "WHERE g.source = 'human' AND g.player2_type = 'MinimaxPlayer' AND m.player = 2 "
        "AND m.move_time_ms IS NOT NULL")]
    other = conn.execute("SELECT COUNT(*) FROM games WHERE source = 'human' "
                         "AND player2_type != 'MinimaxPlayer'").fetchone()[0]
    winners = [g["winner"] for g in games]
    return {"games_vs_ai": len(games), "ai_wins": winners.count(2), "human_wins": winners.count(1),
            "draws": winners.count(0), "median_ai_move_ms": median(times),
            "human_games_vs_other_opponents": other}


def summary_rows(questionnaire, games):
    """The rows of playtest_summary.csv: section, metric, value."""
    table = []
    for section, data in [("questionnaire", questionnaire), ("database", games)]:
        if data is None:
            table.append({"section": section, "metric": "status", "value": NO_DATA})
        else:
            table.extend({"section": section, "metric": k, "value": rounded(v)} for k, v in data.items())
    return table


def format_summary(questionnaire, games, problems):
    lines = ["Questionnaire (data/playtest.csv):"]
    lines += [f"  Skipped {p}" for p in problems]
    for title, data in [(None, questionnaire), ("Human games against the computer (database):", games)]:
        if title:
            lines.append(title)
        if data is None:
            lines.append(f"  {NO_DATA}")
        else:
            lines += [f"  {k}: {NO_DATA if v is None else round(v, 2)}" for k, v in data.items()]
    return "\n".join(lines)
