"""The comparison table (one row per method) and the model log of an evaluation run.

The comparison table is built from the CSV files in the output folder, so it also works when
only some stages were run again. "not run" means the stage that gives the value was not run;
"not applicable" means the value does not exist for this method (e.g. UCI F1 of RulePlayer).
"""

import pandas as pd

from ..ai import CENTER_DISC_SCORE, MOVE_ORDER, OPPONENT_THREE_SCORE, OWN_THREE_SCORE, OWN_TWO_SCORE, WIN_SCORE
from .methods import NOT_APPLICABLE, depth_of, player_type

NOT_RUN = "not run"
TIME_COLUMNS = {"avg_move_ms": "avg_ms", "median_move_ms": "median_ms", "p95_move_ms": "p95_ms",
                "max_move_ms": "max_ms", "moves_under_1s_pct": "under_1s_pct", "timed_moves": "timed_moves"}


def read(out_dir, name):
    path = out_dir / name
    return pd.read_csv(path, dtype=object).to_dict("records") if path.exists() else None


def lookup(rows, match, column):
    """The value of `column` in the first row with all key/values of `match`."""
    if rows is None:
        return NOT_RUN
    for row in rows:
        if all(row.get(key) == value for key, value in match.items()):
            value = row.get(column)
            return NOT_APPLICABLE if pd.isna(value) else value
    return NOT_APPLICABLE


def comparison_rows(out_dir, methods):
    matches = read(out_dir, "match_results.csv")
    cross = read(out_dir, "tournament_crosstable.csv")
    puzzles = read(out_dir, "puzzle_summary.csv")
    uci = read(out_dir, "uci_metrics.csv")
    times = read(out_dir, "move_times.csv")
    rows = []
    for method in methods:
        depth = depth_of(method)
        row = {"method": method, "depth": depth if depth else NOT_APPLICABLE,
               "tournament_score_pct": lookup(cross, {"method": method}, "overall_score_pct"),
               "tournament_games": lookup(cross, {"method": method}, "games")}
        for opponent, short in [("RandomPlayer", "random"), ("RulePlayer", "rule")]:
            row[f"win_rate_vs_{short}_pct"] = lookup(matches, {"method": method, "opponent": opponent}, "win_rate_pct")
            row[f"vs_{short}_games"] = lookup(matches, {"method": method, "opponent": opponent}, "games")
        row["puzzle_solved_pct"] = lookup(puzzles, {"method": method, "category": "all"}, "solved_pct")
        row["uci_macro_f1"] = lookup(uci, {"model": method}, "macro_f1")
        row["uci_accuracy"] = lookup(uci, {"model": method}, "accuracy")
        for name, column in TIME_COLUMNS.items():
            row[name] = lookup(times, {"method": method}, column)
        rows.append(row)
    return rows


def model_log_rows(config, started, finished):
    """What every method is, with its settings and seeds, so the run can be repeated."""
    weights = (f"win {WIN_SCORE:,} + depth left; own three {OWN_THREE_SCORE}; own two {OWN_TWO_SCORE}; "
               f"opponent three {OPPONENT_THREE_SCORE}; centre disc {CENTER_DISC_SCORE}")
    order = " ".join(str(c + 1) for c in MOVE_ORDER) + " (columns 1-7, centre first)"
    tournament = config.get("tournament", {})
    puzzles = config.get("puzzles", {})
    rows = []
    for method in config["methods"]:
        minimax = depth_of(method) is not None
        if minimax:
            seeds = "no randomness"
        else:
            seeds = (f"tournament {tournament.get('seed', NOT_RUN)} + 2 x opening id + game (0/1); "
                     f"puzzles {puzzles.get('seed', NOT_RUN)} + try (0-{puzzles.get('tries', 1) - 1}); "
                     "baseline games 42 + game id")
        rows.append({"config": config["name"], "method": method, "player_class": player_type(method),
                     "depth": depth_of(method) if minimax else NOT_APPLICABLE,
                     "score_weights": weights if minimax else
                     ("not used (rules: win now, block, else random)" if method == "RulePlayer" else "not used (random)"),
                     "move_order": order if minimax else "not used",
                     "seeds": seeds,
                     "match_opponent_seeds": ", ".join(f"{opponent} {seed} + game" for opponent, seed in
                                                       config.get("matches", {}).get("opponents", {}).items()),
                     "uci_threshold": config.get("uci", {}).get("threshold", NOT_RUN) if minimax else NOT_APPLICABLE,
                     "run_started_at": started, "run_finished_at": finished})
    return rows
