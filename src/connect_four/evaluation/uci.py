"""Evaluate the Minimax search on positions from the UCI Connect-4 dataset.

In every UCI position x (player 1) is to move, and the label is the result for x with perfect
play. The search looks `depth` moves ahead from x's point of view, and its best score becomes a
prediction with a fixed threshold (not tuned on the data): above +threshold "win", below
-threshold "loss", otherwise "draw". The baseline without AI always predicts "win", the most
common class. RulePlayer and RandomPlayer have no score, so they cannot predict outcomes.
The sample is a stratified random sample (same win/loss/draw proportions), saved as position ids
so that every run and every method uses exactly the same positions.
"""

import math
import random
import time

import pandas as pd

from ..ai import minimax, ordered_moves
from ..board import board_from_string, copy_board, drop_piece
from .methods import NOT_APPLICABLE, depth_of, is_minimax
from .metrics import classification_report, mean, rounded

CLASSES = ["win", "loss", "draw"]
BASELINE = "Always win (baseline)"
X = 1
NUMBER_OF_ERROR_EXAMPLES = 10


def stratified_sample(positions, size, seed):
    """Pick `size` (position_id, outcome) pairs with the same class proportions as `positions`.

    Each class gets round(size * share) positions; rounding differences go to the classes with
    the largest remainders, so the total is exactly `size`.
    """
    if not positions or size <= 0:
        return []
    size = min(size, len(positions))
    by_class = {}
    for position_id, outcome in sorted(positions):
        by_class.setdefault(outcome, []).append(position_id)
    exact = {c: size * len(ids) / len(positions) for c, ids in by_class.items()}
    counts = {c: math.floor(v) for c, v in exact.items()}
    by_remainder = sorted(by_class, key=lambda c: exact[c] - counts[c], reverse=True)
    for c in by_remainder[:size - sum(counts.values())]:
        counts[c] += 1
    rng = random.Random(seed)
    sample = []
    for c in sorted(by_class):
        sample.extend((pid, c) for pid in rng.sample(by_class[c], counts[c]))
    return sorted(sample)


def load_sample(conn, settings, project_path):
    """The (position_id, board_string, outcome) rows to evaluate, checked against the database.

    settings has "sample_file" (a CSV of position_id, outcome) or "sample_size" and "seed".
    """
    stored = {row[0]: (row[1], row[2]) for row in
              conn.execute("SELECT position_id, board_string, outcome FROM uci_positions")}
    if "sample_file" in settings:
        df = pd.read_csv(project_path(settings["sample_file"]))
        sample = list(zip(df["position_id"].astype(int), df["outcome"]))
    else:
        sample = stratified_sample([(pid, value[1]) for pid, value in stored.items()],
                                   settings["sample_size"], settings["seed"])
    wrong = [pid for pid, outcome in sample if stored.get(pid, (None, None))[1] != outcome]
    if wrong:
        raise ValueError(f"{len(wrong)} sampled positions are missing or have another outcome in the "
                         "database. Run: python -m src.connect_four.setup")
    return [(pid, stored[pid][0], outcome) for pid, outcome in sample]


def best_move_and_score(board, player, depth):
    """The same search as MinimaxPlayer.choose_move, but it also returns the best score."""
    best_col, best_score = None, -math.inf
    alpha = -math.inf
    for col in ordered_moves(board):
        child = copy_board(board)
        drop_piece(child, col, player)
        score = minimax(child, depth - 1, alpha, math.inf, False, player)
        if score > best_score:
            best_col, best_score = col, score
        alpha = max(alpha, best_score)
    return best_col, best_score


def predict(score, threshold):
    if score > threshold:
        return "win"
    if score < -threshold:
        return "loss"
    return "draw"


def evaluate_positions(positions, depth, threshold):
    """positions: (position_id, board_string, outcome). Returns one result dictionary per position."""
    results = []
    for position_id, board_string, outcome in positions:
        start = time.perf_counter()
        best_col, score = best_move_and_score(board_from_string(board_string), X, depth)
        results.append({"position_id": position_id, "board_string": board_string, "true_outcome": outcome,
                        "prediction": predict(score, threshold), "score": score,
                        "best_column": best_col + 1, "time_ms": (time.perf_counter() - start) * 1000})
    return results


def metric_row(model, report, positions, threshold, avg_ms):
    """One row per model: accuracy, macro averages, and precision / recall / F1 / support per class."""
    row = {"model": model, "positions": positions, "threshold": threshold,
           "accuracy": rounded(report["accuracy"], 4),
           "macro_precision": rounded(report["macro_precision"], 4),
           "macro_recall": rounded(report["macro_recall"], 4),
           "macro_f1": rounded(report["macro_f1"], 4)}
    for c in CLASSES:
        for name in ["precision", "recall", "f1", "support"]:
            value = report["per_class"][c][name]
            row[f"{name}_{c}"] = value if name == "support" else rounded(value, 4)
    row["avg_ms_per_position"] = rounded(avg_ms)
    return row


def evaluate(positions, methods, threshold, verbose=True):
    """Evaluate every Minimax method and the baseline. Returns (metric rows, matrix rows, error rows)."""
    truth = [outcome for _, _, outcome in positions]
    reports, errors = {}, []
    for method in [m for m in methods if is_minimax(m)]:
        start = time.perf_counter()
        results = evaluate_positions(positions, depth_of(method), threshold)
        reports[method] = (classification_report(truth, [r["prediction"] for r in results], CLASSES),
                           mean(r["time_ms"] for r in results))
        wrong = sorted((r for r in results if r["prediction"] != r["true_outcome"]),
                       key=lambda r: (-abs(r["score"]), r["position_id"]))
        errors += [{"model": method, **{k: r[k] for k in ["position_id", "board_string", "true_outcome",
                                                          "prediction", "score", "best_column"]}}
                   for r in wrong[:NUMBER_OF_ERROR_EXAMPLES]]
        if verbose:
            print(f"  {method}: {len(positions)} positions ({time.perf_counter() - start:.0f} s)", flush=True)
    reports[BASELINE] = (classification_report(truth, ["win"] * len(truth), CLASSES), 0.0)

    metric_rows = [metric_row(model, report, len(positions), threshold, avg_ms)
                   for model, (report, avg_ms) in reports.items() if report is not None]
    columns = list(metric_rows[0]) if metric_rows else ["model"]
    metric_rows += [{**{c: NOT_APPLICABLE for c in columns}, "model": method}
                    for method in methods if not is_minimax(method)]
    matrix_rows = [{"model": model, "true_outcome": t, **{f"predicted_{p}": report["matrix"][t][p] for p in CLASSES}}
                   for model, (report, _) in reports.items() if report is not None for t in CLASSES]
    return metric_rows, matrix_rows, errors
