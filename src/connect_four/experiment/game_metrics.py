"""Metrics of the experiment games: pair results, cross table, results against RandomPlayer,
move times and one row per game. Every number is computed from the games in the database.
A win counts 1 point, a draw 0.5 and a loss 0.
"""

from ..evaluation.metrics import mean, median, percentage, percentile, rounded
from .games import PAIRS
from .methods import METHODS, RANDOM

ORDER = list(METHODS) + [RANDOM]
ONE_SECOND_MS = 1000


def method_of(game, disc):
    return game["method1"] if disc == 1 else game["method2"]


def winner_of(game):
    """Name of the winning method, or None for a draw."""
    return None if game["winner"] == 0 else method_of(game, game["winner"])


def pair_of(game):
    return tuple(sorted((game["method1"], game["method2"]), key=ORDER.index))


def first_mover(game):
    """The method that moves first: X after a 4-move opening, otherwise the starting player."""
    if game["opening_id"] is not None:
        return game["method1"]
    return method_of(game, game["starting_player"])


def points(games, method):
    """Points of `method` in `games`: win 1, draw 0.5."""
    return sum(1 if winner_of(g) == method else 0.5 if winner_of(g) is None else 0 for g in games)


def pair_results(games, pairs=PAIRS):
    """One row per pair, from method A's point of view."""
    rows = []
    for a, b in pairs:
        mine = [g for g in games if pair_of(g) == (a, b)]
        a_first = [g for g in mine if first_mover(g) == a]
        b_first = [g for g in mine if first_mover(g) == b]
        winners = [winner_of(g) for g in mine]
        rows.append({
            "method_a": a, "method_b": b, "games": len(mine),
            "a_wins": winners.count(a), "a_losses": winners.count(b), "draws": winners.count(None),
            "a_win_rate_pct": rounded(percentage(winners.count(a), len(mine))),
            "a_score": points(mine, a), "b_score": points(mine, b),
            "a_score_pct": rounded(percentage(points(mine, a), len(mine))),
            "a_score_pct_a_moves_next": rounded(percentage(points(a_first, a), len(a_first))),
            "a_score_pct_b_moves_next": rounded(percentage(points(b_first, a), len(b_first))),
            "avg_game_length": rounded(mean(g["num_moves"] for g in mine)),
        })
    return rows


def overall_score_pct(games, method):
    mine = [g for g in games if method in (g["method1"], g["method2"])]
    return rounded(percentage(points(mine, method), len(mine)))


def crosstable(games, methods=METHODS):
    """Score % of the row method against each column method, and its overall score %."""
    rows = []
    for method in methods:
        row = {"method": method}
        for opponent in methods:
            mine = [g for g in games if {g["method1"], g["method2"]} == {method, opponent}]
            row[opponent] = "-" if opponent == method else rounded(percentage(points(mine, method), len(mine)))
        row["overall_score_pct"] = overall_score_pct(games, method)
        row["games"] = sum(method in (g["method1"], g["method2"]) for g in games)
        rows.append(row)
    return rows


def vs_random_results(games):
    """One row per method that played RandomPlayer (the method is always player 1)."""
    rows = []
    for method in [m for m in METHODS if any(g["method1"] == m for g in games)]:
        mine = [g for g in games if g["method1"] == method]
        winners = [winner_of(g) for g in mine]

        def win_rate_when(starter):
            started = [winner_of(g) for g in mine if g["starting_player"] == starter]
            return rounded(percentage(started.count(method), len(started)))

        rows.append({"method": method, "games": len(mine), "wins": winners.count(method),
                     "losses": winners.count(RANDOM), "draws": winners.count(None),
                     "win_rate_pct": rounded(percentage(winners.count(method), len(mine))),
                     "win_rate_method_starts_pct": win_rate_when(1),
                     "win_rate_random_starts_pct": win_rate_when(2),
                     "avg_game_length": rounded(mean(g["num_moves"] for g in mine)),
                     "games_from": "Week 2 baseline games (reused)" if mine and mine[0]["source"] == "baseline"
                     else "new experiment games"})
    return rows


def move_times(games, method):
    """Every timed move of `method` in `games` (opening moves have no time)."""
    return [m["move_time_ms"] for g in games for m in g["moves"]
            if method_of(g, m["player"]) == method and m["move_time_ms"] is not None]


def move_time_row(method, times):
    return {"method": method, "timed_moves": len(times), "avg_ms": rounded(mean(times), 3),
            "median_ms": rounded(median(times), 3), "p95_ms": rounded(percentile(times, 95), 3),
            "max_ms": rounded(max(times) if times else None, 3),
            "under_1s_pct": rounded(percentage(sum(t < ONE_SECOND_MS for t in times), len(times)))}


def times_text(times):
    return (rounded(mean(times)), rounded(max(times))) if times else (None, None)


def raw_game_rows(games):
    """One row per game: methods, opening, who moved first, winner, moves and times."""
    rows = []
    for g in games:
        a, b = pair_of(g)
        a_avg, a_max = times_text(move_times([g], a))
        b_avg, b_max = times_text(move_times([g], b))
        winner = winner_of(g)
        rows.append({"game_id": g["game_id"], "stage": g["stage"], "source": g["source"],
                     "method_a": a, "method_b": b, "opening_id": g["opening_id"],
                     "player1_x": g["method1"], "player2_o": g["method2"],
                     "first_to_move": first_mover(g), "seed": g["seed"],
                     "winner": "draw" if winner is None else winner, "num_moves": g["num_moves"],
                     "moves": " ".join(str(m["column_played"] + 1) for m in g["moves"]),
                     "a_avg_move_ms": a_avg, "a_max_move_ms": a_max,
                     "b_avg_move_ms": b_avg, "b_max_move_ms": b_max})
    return rows
