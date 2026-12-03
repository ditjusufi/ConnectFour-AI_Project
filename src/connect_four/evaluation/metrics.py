"""Simple metric functions, written by hand so every number is easy to explain.

Every function returns None when there is no data, instead of dividing by zero.
"""

import math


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
    correct_total = sum(matrix[c][c] for c in classes)
    return {
        "matrix": matrix,
        "per_class": per_class,
        "accuracy": correct_total / len(true_labels),
        "macro_precision": mean(per_class[c]["precision"] for c in classes),
        "macro_recall": mean(per_class[c]["recall"] for c in classes),
        "macro_f1": mean(per_class[c]["f1"] for c in classes),
    }


def rounded(value, digits=2):
    """Round a number for a CSV, keeping None (empty cell) as it is."""
    return None if value is None else round(value, digits)


def show(value, unit=""):
    """Text for the terminal: the number with 2 decimals, or "No data"."""
    return "No data" if value is None else f"{value:.2f}{unit}"
