"""KPI summary: every target with the measured value and MET / NOT MET / NO DATA.

    python -m src.connect_four.evaluation.kpi_summary

Reads match_results.csv and playtest_summary.csv from results/week4/ and runs the
unit tests (pytest) once. Result: results/week4/kpi_summary.csv.
"""

import re
import subprocess
import sys

import pandas as pd

from ..database import PROJECT_ROOT
from . import RESULTS_DIR

MET, NOT_MET, NO_DATA = "MET", "NOT MET", "NO DATA"
AI_MATCHUPS = {"random": "AI vs Random", "rule": "AI vs Rule"}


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


def read_csv(path):
    return pd.read_csv(path) if path.exists() else None


def matchup_value(matches, name, column):
    if matches is None or name not in set(matches["matchup"]):
        return None
    value = matches.loc[matches["matchup"] == name, column].iloc[0]
    return None if pd.isna(value) else float(value)


def kpi(name, target, measured, ok, unit=""):
    if measured is None:
        return {"kpi": name, "target": target, "measured": "No data", "status": NO_DATA}
    text = measured if isinstance(measured, str) else f"{measured:g}{unit}"
    return {"kpi": name, "target": target, "measured": text, "status": MET if ok else NOT_MET}


def build_kpis(tests, results_dir=RESULTS_DIR):
    """tests: the result of run_unit_tests(), or None if the tests were not run."""
    matches = read_csv(results_dir / "match_results.csv")
    playtest = read_csv(results_dir / "playtest_summary.csv")

    test_text = None if tests is None else (
        f"{tests['passed']} passed, {tests['failed']} failed, {tests['skipped']} skipped")
    illegal = [matchup_value(matches, m, "illegal_moves") for m in AI_MATCHUPS.values()]
    illegal_total = None if None in illegal else sum(illegal)
    win_random = matchup_value(matches, AI_MATCHUPS["random"], "win_rate_pct")
    win_rule = matchup_value(matches, AI_MATCHUPS["rule"], "win_rate_pct")
    medians = [matchup_value(matches, m, "median_move_ms") for m in AI_MATCHUPS.values()]
    slowest_median = None if None in medians else max(medians)
    score = None
    if playtest is not None:
        row = playtest[playtest["metric"] == "average_all_scores"]
        score = None if row.empty else float(row["value"].iloc[0])

    return [
        kpi("All unit tests pass", "0 failed", test_text, tests is not None and tests["ok"]),
        kpi("Illegal AI moves", "= 0", illegal_total, illegal_total == 0),
        kpi("AI win rate vs RandomPlayer", ">= 99%", win_random, win_random is not None and win_random >= 99, "%"),
        kpi("AI win rate vs RulePlayer", ">= 80%", win_rule, win_rule is not None and win_rule >= 80, "%"),
        kpi("Median AI move time (slower match-up)", "< 1000 ms", slowest_median,
            slowest_median is not None and slowest_median < 1000, " ms"),
        kpi("Player average score (playtest)", ">= 4 / 5", score, score is not None and score >= 4, " / 5"),
    ]


def format_table(rows):
    columns = ["kpi", "target", "measured", "status"]
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in columns}
    line = "+-" + "-+-".join("-" * widths[c] for c in columns) + "-+"
    header = "| " + " | ".join(c.upper().ljust(widths[c]) for c in columns) + " |"
    body = ["| " + " | ".join(str(r[c]).ljust(widths[c]) for c in columns) + " |" for r in rows]
    return "\n".join([line, header, line, *body, line])


def run(results_dir=RESULTS_DIR, tests=None):
    rows = build_kpis(tests, results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(results_dir / "kpi_summary.csv", index=False)
    return rows


def main():
    print("Running the unit tests...")
    rows = run(tests=run_unit_tests())
    print(format_table(rows))
    print(f"\nSaved: {RESULTS_DIR / 'kpi_summary.csv'}")


if __name__ == "__main__":
    main()
