"""Puzzles and UCI positions for every method, with the same data and rules as Week 4.

Puzzles: the 20 puzzles of data/puzzles.json. A MinimaxPlayer has no randomness and gets one try;
RulePlayer gets 100 seeded tries (seeds 1000-1099), as in Week 4.
UCI: the same 3,000 position ids as Week 4 (results/week4/uci_sample_ids.csv, no new sample).
The best search score of x is turned into win / loss / draw with the Week 4 threshold.
RulePlayer has no score, so it cannot predict outcomes ("not applicable").
"""

import pandas as pd

from .. import database
from ..evaluation import eval_uci, puzzles
from ..evaluation.metrics import classification_report, mean, rounded
from . import NOT_APPLICABLE
from .methods import METHODS, make_method

UCI_SAMPLE_PATH = database.PROJECT_ROOT / "results" / "week4" / "uci_sample_ids.csv"
CLASSES = eval_uci.CLASSES


def solve_puzzles(puzzle_list, methods=METHODS, tries=puzzles.TRIES):
    """One row per puzzle per method."""
    rows = []
    for puzzle in puzzle_list:
        board = puzzles.parse_board(puzzle["board"])
        player = puzzles.PLAYER_NUMBERS[puzzle["to_move"]]
        correct = puzzle["correct_columns"]
        for method in methods:
            n = tries if METHODS[method] is None else 1
            chosen, is_correct, success = puzzles.try_player(
                lambda seed: make_method(method, seed), board, player, correct, n)
            rows.append({"puzzle_id": puzzle["id"], "category": puzzle["category"], "method": method,
                         "correct_columns": " ".join(map(str, correct)), "chosen_column": chosen,
                         "correct": is_correct, "success_pct": success})
    return rows


def puzzle_summary(rows, methods=METHODS):
    """% solved per method, per category and for all puzzles ("all")."""
    summary = []
    for method in methods:
        mine = [r for r in rows if r["method"] == method]
        for category in puzzles.CATEGORIES + ["all"]:
            group = [r for r in mine if category in ("all", r["category"])]
            if group:
                summary.append({"method": method, "category": category, "puzzles": len(group),
                                "solved_pct": rounded(mean(r["success_pct"] for r in group))})
    return summary


def load_uci_sample(path=UCI_SAMPLE_PATH):
    """The Week 4 sample: list of (position_id, outcome)."""
    df = pd.read_csv(path)
    return list(zip(df["position_id"].astype(int), df["outcome"]))


def load_uci_positions(sample, db_path=database.DB_PATH):
    """(position_id, board_string, outcome) for every sampled id, checked against the database."""
    conn = database.connect(db_path)
    stored = {row[0]: (row[1], row[2]) for row in
              conn.execute("SELECT position_id, board_string, outcome FROM uci_positions")}
    conn.close()
    missing = [pid for pid, outcome in sample if stored.get(pid, (None, None))[1] != outcome]
    if missing:
        raise ValueError(f"{len(missing)} sampled positions are missing or have another outcome in the "
                         "database. Run: python -m src.connect_four.uci_preprocess")
    return [(pid, stored[pid][0], outcome) for pid, outcome in sample]


def evaluate_uci(positions, depths):
    """{depth: list of results} with eval_uci.evaluate_positions (same search and threshold)."""
    return {depth: eval_uci.evaluate_positions(positions, depth) for depth in depths}


def uci_metric_rows(results_by_depth):
    """One row per model: accuracy, macro F1 and F1 per class. Also the baseline and RulePlayer."""
    rows = []
    reports = {}
    for depth, results in results_by_depth.items():
        truth = [r["true_outcome"] for r in results]
        reports[f"Minimax d{depth}"] = (
            classification_report(truth, [r["ai_prediction"] for r in results], CLASSES),
            mean(r["time_ms"] for r in results), len(results))
    any_results = next(iter(results_by_depth.values()), [])
    truth = [r["true_outcome"] for r in any_results]
    reports["Always win (baseline)"] = (classification_report(truth, ["win"] * len(truth), CLASSES),
                                        0.0, len(truth))
    for model, (report, avg_ms, n) in reports.items():
        row = {"model": model, "positions": n, "threshold": eval_uci.WIN_THRESHOLD,
               "accuracy": rounded(report["accuracy"], 4), "macro_f1": rounded(report["macro_f1"], 4)}
        for c in CLASSES:
            row[f"f1_{c}"] = rounded(report["per_class"][c]["f1"], 4)
        row["avg_ms_per_position"] = rounded(avg_ms, 2)
        rows.append(row)
    rows.append({"model": "RulePlayer", "positions": NOT_APPLICABLE, "threshold": NOT_APPLICABLE,
                 "accuracy": NOT_APPLICABLE, "macro_f1": NOT_APPLICABLE,
                 **{f"f1_{c}": NOT_APPLICABLE for c in CLASSES}, "avg_ms_per_position": NOT_APPLICABLE})
    matrices = [{"model": model, "true_outcome": t,
                 **{f"predicted_{p}": report["matrix"][t][p] for p in CLASSES}}
                for model, (report, _, _) in reports.items() for t in CLASSES]
    return rows, matrices
