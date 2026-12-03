"""Week 4 tests for the metric functions, on small examples that can be checked by hand."""

import pytest

from src.connect_four.evaluation.metrics import (
    classification_report, confusion_matrix, mean, median, percentage, percentile,
)

CLASSES = ["win", "loss", "draw"]
# 6 examples: true win x3, loss x2, draw x1
TRUE = ["win", "win", "win", "loss", "loss", "draw"]
PRED = ["win", "win", "loss", "loss", "draw", "draw"]


# ----------------------------------------------------------------- METRIC
def test_win_rate_193_of_200_is_96_5_percent():
    assert percentage(193, 200) == 96.5


def test_median_of_odd_and_even_lists():
    assert median([5, 1, 3]) == 3
    assert median([10, 20, 30, 40, 50, 60, 70, 80, 90, 100]) == 55


def test_95th_percentile_uses_nearest_rank():
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert percentile(values, 95) == 100   # rank = ceil(0.95 * 10) = 10 -> 10th value
    assert percentile(values, 50) == 50    # rank = 5 -> 5th value
    assert percentile([7], 95) == 7


def test_3x3_confusion_matrix_counts():
    matrix = confusion_matrix(TRUE, PRED, CLASSES)
    assert matrix == {"win": {"win": 2, "loss": 1, "draw": 0},
                      "loss": {"win": 0, "loss": 1, "draw": 1},
                      "draw": {"win": 0, "loss": 0, "draw": 1}}


def test_precision_recall_f1_on_3x3_example():
    report = classification_report(TRUE, PRED, CLASSES)
    win, loss, draw = (report["per_class"][c] for c in CLASSES)
    assert (win["precision"], win["recall"]) == (1.0, pytest.approx(2 / 3))      # 2/2 and 2/3
    assert win["f1"] == pytest.approx(0.8)                                        # 2*1*(2/3)/(5/3)
    assert (loss["precision"], loss["recall"], loss["f1"]) == (0.5, 0.5, 0.5)     # 1/2, 1/2
    assert (draw["precision"], draw["recall"]) == (0.5, 1.0)                      # 1/2, 1/1
    assert draw["f1"] == pytest.approx(2 / 3)
    assert report["accuracy"] == pytest.approx(4 / 6)
    assert report["macro_f1"] == pytest.approx((0.8 + 0.5 + 2 / 3) / 3)
    assert [report["per_class"][c]["support"] for c in CLASSES] == [3, 2, 1]


def test_class_that_is_never_predicted_gets_precision_zero():
    report = classification_report(["win", "loss"], ["win", "win"], CLASSES)
    assert report["per_class"]["loss"]["precision"] == 0.0
    assert report["per_class"]["draw"]["f1"] == 0.0


def test_metrics_match_sklearn_if_it_is_installed():
    sklearn_metrics = pytest.importorskip("sklearn.metrics")
    report = classification_report(TRUE, PRED, CLASSES)
    precision, recall, f1, support = sklearn_metrics.precision_recall_fscore_support(
        TRUE, PRED, labels=CLASSES, zero_division=0)
    for i, c in enumerate(CLASSES):
        assert report["per_class"][c]["precision"] == pytest.approx(precision[i])
        assert report["per_class"][c]["recall"] == pytest.approx(recall[i])
        assert report["per_class"][c]["f1"] == pytest.approx(f1[i])
    assert report["macro_f1"] == pytest.approx(sklearn_metrics.f1_score(TRUE, PRED, average="macro"))


# ----------------------------------------------------------------- EMPTY DATA
def test_empty_data_gives_none_instead_of_dividing_by_zero():
    assert percentage(0, 0) is None
    assert mean([]) is None
    assert median([]) is None
    assert percentile([], 95) is None
    assert classification_report([], [], CLASSES) is None
