"""The final results: the KPI table and copies of the main result files in results/final.

    python -m src.connect_four.evaluation.run --final

Reads results/baseline_eval and results/depth_experiment (run both configs first) and runs
the unit tests once. Every KPI is MET, NOT MET or NO DATA, with the file that proves it.
"""

import re
import shutil
import subprocess
import sys

import pandas as pd

from ..database import PROJECT_ROOT
from ..players import LEVELS
from .methods import is_minimax, minimax_name

RESULTS_DIR = PROJECT_ROOT / "results"
FINAL_DIR = RESULTS_DIR / "final"
RUNS = ["baseline_eval", "depth_experiment"]
COPIED_FILES = ["comparison_table.csv", "match_results.csv", "tournament_crosstable.csv", "tournament_pairs.csv",
                "puzzle_summary.csv", "uci_metrics.csv", "uci_confusion_matrix.csv", "move_times.csv",
                "playtest_summary.csv", "failure_cases.csv", "config_used.json"]
MET, NOT_MET, NO_DATA = "MET", "NOT MET", "NO DATA"
TEST_LOG = "tests/test_log.csv"


def run_unit_tests():
    """Run pytest in a separate process. Returns {"passed", "failed", "skipped", "ok"}."""
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                            cwd=PROJECT_ROOT, capture_output=True, text=True)
    last_line = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""

    def count(word):
        found = re.search(rf"(\d+) {word}", last_line)
        return int(found.group(1)) if found else 0

    return {"passed": count("passed"), "failed": count("failed") + count("error"),
            "skipped": count("skipped"), "ok": result.returncode == 0}


def read(results_dir, run, name):
    path = results_dir / run / name
    return pd.read_csv(path) if path.exists() else None


def value(df, key_column, key, column):
    """One number from a result table, or None if it is not there."""
    if df is None or key not in set(df[key_column]):
        return None
    found = df.loc[df[key_column] == key, column].iloc[0]
    found = pd.to_numeric(found, errors="coerce")
    return None if pd.isna(found) else float(found)


def kpi(name, target, measured, ok, evidence, unit=""):
    if measured is None:
        return {"kpi": name, "target": target, "measured": "No data", "status": NO_DATA, "evidence_file": evidence}
    text = measured if isinstance(measured, str) else f"{measured:g}{unit}"
    return {"kpi": name, "target": target, "measured": text, "status": MET if ok else NOT_MET,
            "evidence_file": evidence}


def illegal_ai_moves(results_dir):
    """Illegal moves of the Minimax methods in all match-ups, and all illegal moves in the tournament."""
    total, games, found = 0, 0, False
    for run in RUNS:
        matches = read(results_dir, run, "match_results.csv")
        if matches is not None:
            ai_rows = matches[[is_minimax(m) for m in matches["method"]]]
            total += int(ai_rows["illegal_moves"].sum())
            games += int(ai_rows["games"].sum())
            found = True
    pairs = read(results_dir, "depth_experiment", "tournament_pairs.csv")
    if pairs is not None:
        total += int(pairs["illegal_moves"].sum())
        games += int(pairs["games"].sum())
    return (total, games) if found else (None, 0)


def build_kpis(tests, results_dir=RESULTS_DIR):
    """tests: the result of run_unit_tests(), or None if the tests were not run."""
    base_matches = read(results_dir, "baseline_eval", "match_results.csv")
    times = read(results_dir, "depth_experiment", "move_times.csv")
    playtest = read(results_dir, "baseline_eval", "playtest_summary.csv")
    rows = []
    test_text = None if tests is None else (
        f"{tests['passed']} passed, {tests['failed']} failed, {tests['skipped']} skipped")
    rows.append(kpi("All unit tests pass", "0 failed", test_text, tests is not None and tests["ok"], TEST_LOG))
    illegal, games = illegal_ai_moves(results_dir)
    rows.append(kpi("Illegal AI moves", "= 0", None if illegal is None else f"{illegal} in {games} games",
                    illegal == 0, "results/final/*/match_results.csv, tournament_pairs.csv"))
    for opponent, target in [("RandomPlayer", 99), ("RulePlayer", 80)]:
        rate = value(base_matches, "matchup", f"Minimax d4 vs {opponent}", "win_rate_pct")
        rows.append(kpi(f"Minimax d4 win rate vs {opponent}", f">= {target}%", rate,
                        rate is not None and rate >= target, "results/final/baseline_eval/match_results.csv", "%"))
    for level, depth in LEVELS.items():
        median_ms = value(times, "method", minimax_name(depth), "median_ms")
        rows.append(kpi(f"Median move time, {level} (depth {depth})", "< 1000 ms", median_ms,
                        median_ms is not None and median_ms < 1000,
                        "results/final/depth_experiment/move_times.csv", " ms"))
    for level, depth in LEVELS.items():
        max_ms = value(times, "method", minimax_name(depth), "max_ms")
        rows.append(kpi(f"Slowest move, {level} (depth {depth})", "reported (no limit)", max_ms, True,
                        "results/final/depth_experiment/move_times.csv", " ms"))
    score = value(playtest, "metric", "average_all_scores", "value")
    rows.append(kpi("Player score (playtest average)", ">= 4 / 5", score, score is not None and score >= 4,
                    "data/playtest.csv, results/final/baseline_eval/playtest_summary.csv", " / 5"))
    return rows


def copy_results():
    """Copy the main tables and all graphs of both runs to results/final/<run>/."""
    copied = []
    for run in RUNS:
        source, target = RESULTS_DIR / run, FINAL_DIR / run
        if not source.exists():
            continue
        target.mkdir(parents=True, exist_ok=True)
        for path in [source / name for name in COPIED_FILES] + sorted(source.glob("*.png")):
            if path.exists():
                shutil.copy2(path, target / path.name)
                copied.append(target / path.name)
    return copied


def format_table(rows):
    columns = ["kpi", "target", "measured", "status"]
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in columns}
    line = "+-" + "-+-".join("-" * widths[c] for c in columns) + "-+"
    header = "| " + " | ".join(c.upper().ljust(widths[c]) for c in columns) + " |"
    body = ["| " + " | ".join(str(r[c]).ljust(widths[c]) for c in columns) + " |" for r in rows]
    return "\n".join([line, header, line, *body, line])


def make_final():
    print("Running the unit tests ...")
    rows = build_kpis(run_unit_tests())
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(FINAL_DIR / "kpi_final.csv", index=False)
    copied = copy_results()
    print(format_table(rows))
    print(f"Saved {FINAL_DIR / 'kpi_final.csv'} and {len(copied)} copied files in {FINAL_DIR}")
    return rows
