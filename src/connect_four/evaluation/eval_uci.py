"""Evaluate the depth-4 search on positions from the UCI Connect-4 dataset.

    python -m src.connect_four.evaluation.eval_uci

A stratified random sample of 3,000 positions (same win/loss/draw proportions, seed 42)
is taken from uci_positions. In every UCI position x (player 1) is to move, and the label
is the result for x with perfect play. The AI searches 4 moves ahead from x's point of
view and turns its best score into a prediction with WIN_THRESHOLD (not tuned on the data).
Baseline without AI: always predict "win", the most common class.
"""

import math
import random
import time

import pandas as pd

from .. import database
from ..ai import DEFAULT_DEPTH, minimax, ordered_moves
from ..board import board_from_string, copy_board, drop_piece
from . import NO_DATA, RESULTS_DIR
from .metrics import classification_report, rounded

SAMPLE_SIZE = 3000
SAMPLE_SEED = 42
WIN_THRESHOLD = 50  # score > +50 -> win, score < -50 -> loss, otherwise draw
CLASSES = ["win", "loss", "draw"]
X = 1
NUMBER_OF_ERROR_EXAMPLES = 10


def stratified_sample(positions, size, seed=SAMPLE_SEED):
    """Pick `size` (position_id, outcome) pairs with the same class proportions as `positions`.

    Each class gets round(size * share) positions; rounding differences go to the classes
    with the largest remainders, so the total is exactly `size`.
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


def best_move_and_score(board, player, depth=DEFAULT_DEPTH):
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


def predict(score, threshold=WIN_THRESHOLD):
    if score > threshold:
        return "win"
    if score < -threshold:
        return "loss"
    return "draw"


def evaluate_positions(rows, depth=DEFAULT_DEPTH):
    """rows: (position_id, board_string, outcome). Returns one result dictionary per position."""
    results = []
    for position_id, board_string, outcome in rows:
        start = time.perf_counter()
        best_col, score = best_move_and_score(board_from_string(board_string), X, depth)
        time_ms = (time.perf_counter() - start) * 1000
        results.append({"position_id": position_id, "board_string": board_string,
                        "true_outcome": outcome, "ai_prediction": predict(score),
                        "baseline_prediction": "win", "score": score,
                        "best_column": best_col + 1, "time_ms": time_ms})
    return results


def metric_rows(model, report, avg_time_ms):
    rows = []
    for c in CLASSES:
        m = report["per_class"][c]
        rows.append({"model": model, "class": c, "precision": rounded(m["precision"], 4),
                     "recall": rounded(m["recall"], 4), "f1": rounded(m["f1"], 4), "support": m["support"]})
    rows.append({"model": model, "class": "macro avg", "precision": rounded(report["macro_precision"], 4),
                 "recall": rounded(report["macro_recall"], 4), "f1": rounded(report["macro_f1"], 4),
                 "support": sum(report["per_class"][c]["support"] for c in CLASSES)})
    rows.append({"model": model, "class": "overall", "accuracy": rounded(report["accuracy"], 4),
                 "avg_time_ms_per_position": rounded(avg_time_ms)})
    return rows


def matrix_rows(model, report):
    return [{"model": model, "true_outcome": t, **{f"predicted_{p}": report["matrix"][t][p] for p in CLASSES}}
            for t in CLASSES]


def run(db_path=database.DB_PATH, size=SAMPLE_SIZE, out_dir=RESULTS_DIR):
    """Sample, evaluate and save. Returns (results, ai_report, baseline_report)."""
    conn = database.connect(db_path)
    positions = conn.execute("SELECT position_id, outcome FROM uci_positions").fetchall()
    sample = stratified_sample([tuple(p) for p in positions], size)
    boards = dict(conn.execute("SELECT position_id, board_string FROM uci_positions").fetchall())
    conn.close()

    results = evaluate_positions([(pid, boards[pid], outcome) for pid, outcome in sample])
    truth = [r["true_outcome"] for r in results]
    ai = classification_report(truth, [r["ai_prediction"] for r in results], CLASSES)
    baseline = classification_report(truth, [r["baseline_prediction"] for r in results], CLASSES)

    if out_dir is not None and results:
        out_dir.mkdir(parents=True, exist_ok=True)
        avg_ms = sum(r["time_ms"] for r in results) / len(results)
        pd.DataFrame(sample, columns=["position_id", "outcome"]).to_csv(out_dir / "uci_sample_ids.csv", index=False)
        pd.DataFrame(metric_rows("MinimaxPlayer depth 4", ai, avg_ms)
                     + metric_rows("Always win (baseline)", baseline, 0.0)).to_csv(out_dir / "uci_metrics.csv", index=False)
        pd.DataFrame(matrix_rows("MinimaxPlayer depth 4", ai)
                     + matrix_rows("Always win (baseline)", baseline)).to_csv(out_dir / "uci_confusion_matrix.csv", index=False)
        wrong = [r for r in results if r["ai_prediction"] != r["true_outcome"]]
        wrong.sort(key=lambda r: (-abs(r["score"]), r["position_id"]))
        columns = ["position_id", "board_string", "true_outcome", "ai_prediction", "score", "best_column"]
        pd.DataFrame(wrong[:NUMBER_OF_ERROR_EXAMPLES], columns=columns).to_csv(out_dir / "uci_errors.csv", index=False)
    return results, ai, baseline


def format_report(name, report, avg_ms=None):
    if report is None:
        return f"{name}\n  {NO_DATA}"
    lines = [name, f"  Accuracy {report['accuracy']:.3f}   Macro F1 {report['macro_f1']:.3f}"
             + (f"   Average time {avg_ms:.1f} ms per position" if avg_ms is not None else "")]
    for c in CLASSES:
        m = report["per_class"][c]
        lines.append(f"  {c:<5} precision {m['precision']:.3f}  recall {m['recall']:.3f}  "
                     f"F1 {m['f1']:.3f}  support {m['support']}")
    lines.append("  Confusion matrix (rows = true, columns = predicted win / loss / draw):")
    for t in CLASSES:
        lines.append(f"    {t:<5} " + " ".join(f"{report['matrix'][t][p]:>6}" for p in CLASSES))
    return "\n".join(lines)


def main():
    results, ai, baseline = run()
    avg_ms = sum(r["time_ms"] for r in results) / len(results) if results else None
    print(f"Sample: {len(results)} positions (stratified, seed {SAMPLE_SEED}), threshold +/-{WIN_THRESHOLD}\n")
    print(format_report("MinimaxPlayer depth 4", ai, avg_ms))
    print()
    print(format_report("Always win (baseline)", baseline))
    print(f"\nSaved: {RESULTS_DIR / 'uci_metrics.csv'} and uci_confusion_matrix.csv, uci_errors.csv, uci_sample_ids.csv")


if __name__ == "__main__":
    main()
