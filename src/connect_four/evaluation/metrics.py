"""All metrics, written by hand so every number is easy to explain.

The math functions return None when there is no data, instead of dividing by zero.
A game is a dictionary with the games row, "method1", "method2" (the methods of X and O),
"stage", "opening_id" and "moves". In the tournament a win counts 1 point, a draw 0.5.
"""

import math

from ..game import replay

ONE_SECOND_MS = 1000
NO_DATA = "No data"


def percentage(part, whole):
    """part / whole * 100, or None if whole is 0."""
    if whole == 0:
        return None
    return 100 * part / whole


def mean(values):
    values = list(values)
    if not values:
        return None
    return sum(values) / len(values)


def median(values):
    """Middle value of the sorted list (average of the two middle values for an even length)."""
    values = sorted(values)
    n = len(values)
    if n == 0:
        return None
    middle = n // 2
    if n % 2 == 1:
        return values[middle]
    return (values[middle - 1] + values[middle]) / 2


def percentile(values, pct):
    """Nearest-rank percentile: the smallest value with at least pct% of the values at or below it."""
    values = sorted(values)
    if not values:
        return None
    rank = math.ceil(pct / 100 * len(values))
    return values[max(rank, 1) - 1]


def rounded(value, digits=2):
    """Round a number for a CSV, keeping None (empty cell) as it is."""
    return None if value is None else round(value, digits)


def show(value, unit=""):
    """Text for the terminal: the number with 2 decimals, or "No data"."""
    return NO_DATA if value is None else f"{value:.2f}{unit}"


def confusion_matrix(true_labels, predicted_labels, classes):
    """matrix[true][predicted] = how many times `true` was predicted as `predicted`."""
    matrix = {t: {p: 0 for p in classes} for t in classes}
    for true, predicted in zip(true_labels, predicted_labels):
        matrix[true][predicted] += 1
    return matrix


def classification_report(true_labels, predicted_labels, classes):
    """Accuracy, and precision / recall / F1 / support for each class, plus macro averages.

    precision = correct predictions of a class / all predictions of that class
    recall    = correct predictions of a class / all true examples of that class
    F1        = 2 * precision * recall / (precision + recall)
    A class that is never predicted gets precision 0 (the same choice as sklearn's default).
    Returns None if there are no predictions.
    """
    if len(true_labels) == 0:
        return None
    matrix = confusion_matrix(true_labels, predicted_labels, classes)
    per_class = {}
    for c in classes:
        correct = matrix[c][c]
        predicted = sum(matrix[t][c] for t in classes)
        support = sum(matrix[c].values())
        precision = correct / predicted if predicted else 0.0
        recall = correct / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[c] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    return {
        "matrix": matrix,
        "per_class": per_class,
        "accuracy": sum(matrix[c][c] for c in classes) / len(true_labels),
        "macro_precision": mean(per_class[c]["precision"] for c in classes),
        "macro_recall": mean(per_class[c]["recall"] for c in classes),
        "macro_f1": mean(per_class[c]["f1"] for c in classes),
    }


def method_of(game, disc):
    return game["method1"] if disc == 1 else game["method2"]


def winner_of(game):
    """Name of the winning method, or None for a draw."""
    return None if game["winner"] == 0 else method_of(game, game["winner"])


def first_mover(game):
    """The method that moves first: X after an opening, otherwise the starting player."""
    if game["opening_id"] is not None:
        return game["method1"]
    return method_of(game, game["starting_player"])


def points(games, method):
    """Points of `method` in `games`: win 1, draw 0.5."""
    return sum(1 if winner_of(g) == method else 0.5 if winner_of(g) is None else 0 for g in games)


def replay_illegal_moves(game):
    """Replay the stored moves through Game.play. Returns 1 if a player-1 move is played out of
    turn or rejected by validate_move, else 0."""
    _, bad_move = replay(game["starting_player"], game["moves"])
    return 1 if bad_move is not None and bad_move["player"] == 1 else 0


def move_times(games, method):
    """Every timed move of `method` in `games` (opening moves and baseline games have no time)."""
    return [m["move_time_ms"] for g in games for m in g["moves"]
            if method_of(g, m["player"]) == method and m["move_time_ms"] is not None]


def match_row(matchup, method, opponent, games, illegal_during_play=0):
    """All numbers of one match-up from the method's point of view (the method is player 1)."""
    results = [g["winner"] for g in games]
    lengths = [g["num_moves"] for g in games]
    method_moves = sum(m["player"] == 1 for g in games for m in g["moves"])
    times = [m["move_time_ms"] for g in games for m in g["moves"]
             if m["player"] == 1 and m["move_time_ms"] is not None]
    illegal = illegal_during_play + sum(replay_illegal_moves(g) for g in games)

    def win_rate_when(starter):
        started = [g["winner"] for g in games if g["starting_player"] == starter]
        return percentage(started.count(1), len(started))

    return {
        "matchup": matchup,
        "method": method,
        "opponent": opponent,
        "games": len(games),
        "wins": results.count(1),
        "losses": results.count(2),
        "draws": results.count(0),
        "win_rate_pct": rounded(percentage(results.count(1), len(games))),
        "win_rate_method_starts_pct": rounded(win_rate_when(1)),
        "win_rate_opponent_starts_pct": rounded(win_rate_when(2)),
        "illegal_moves": illegal,
        "illegal_move_rate_pct": rounded(percentage(illegal, method_moves + illegal_during_play)),
        "avg_game_length": rounded(mean(lengths)),
        "shortest_game": min(lengths) if lengths else None,
        "longest_game": max(lengths) if lengths else None,
        "timed_moves": len(times),
        "avg_move_ms": rounded(mean(times)),
        "median_move_ms": rounded(median(times)),
        "p95_move_ms": rounded(percentile(times, 95)),
        "max_move_ms": rounded(max(times) if times else None),
        "moves_under_1s_pct": rounded(percentage(sum(t < ONE_SECOND_MS for t in times), len(times))),
    }


def pair_results(games, pairs, illegal=None):
    """One row per tournament pair, from method A's point of view."""
    illegal = illegal or {}
    rows = []
    for a, b in pairs:
        mine = [g for g in games if {g["method1"], g["method2"]} == {a, b}]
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
            "illegal_moves": illegal.get(("tournament", a, b), 0),
        })
    return rows


def crosstable(games, methods):
    """Score % of the row method against each column method, and its overall score %."""
    rows = []
    for method in methods:
        row = {"method": method}
        for opponent in methods:
            mine = [g for g in games if {g["method1"], g["method2"]} == {method, opponent}]
            row[opponent] = "-" if opponent == method else rounded(percentage(points(mine, method), len(mine)))
        played = [g for g in games if method in (g["method1"], g["method2"])]
        row["overall_score_pct"] = rounded(percentage(points(played, method), len(played)))
        row["games"] = len(played)
        rows.append(row)
    return rows


def move_time_row(method, times):
    return {"method": method, "timed_moves": len(times), "avg_ms": rounded(mean(times), 3),
            "median_ms": rounded(median(times), 3), "p95_ms": rounded(percentile(times, 95), 3),
            "max_ms": rounded(max(times) if times else None, 3),
            "under_1s_pct": rounded(percentage(sum(t < ONE_SECOND_MS for t in times), len(times)))}


def raw_game_rows(games):
    """One row per game: methods, opening, who moved first, winner, moves and times."""
    rows = []
    for g in games:
        a_times = move_times([g], g["method1"])
        b_times = move_times([g], g["method2"])
        winner = winner_of(g)
        rows.append({"game_id": g["game_id"], "stage": g["stage"], "source": g["source"],
                     "player1_x": g["method1"], "player2_o": g["method2"], "opening_id": g["opening_id"],
                     "first_to_move": first_mover(g), "seed": g["seed"],
                     "winner": "draw" if winner is None else winner, "num_moves": g["num_moves"],
                     "moves": " ".join(str(m["column_played"] + 1) for m in g["moves"]),
                     "x_avg_move_ms": rounded(mean(a_times)), "x_max_move_ms": rounded(max(a_times, default=None)),
                     "o_avg_move_ms": rounded(mean(b_times)), "o_max_move_ms": rounded(max(b_times, default=None))})
    return rows
