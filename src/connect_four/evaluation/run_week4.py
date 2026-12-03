"""Run the whole Week 4 evaluation (steps 1-6) with one command.

    python -m src.connect_four.evaluation.run_week4
"""

import time

from . import RESULTS_DIR, eval_matches, eval_uci, kpi_summary, make_graphs, playtest, puzzles
from .metrics import show


def step(number, title, function):
    print(f"\n=== Step {number}: {title} ===")
    start = time.perf_counter()
    result = function()
    seconds = time.perf_counter() - start
    print(f"(step {number} took {seconds:.1f} s)")
    return result, seconds


def run_matches_step():
    illegal = eval_matches.play_eval_games()
    rows = eval_matches.evaluate(illegal_during_play=illegal)
    print(eval_matches.format_results(rows))
    return rows


def run_puzzles_step():
    result = puzzles.run()
    print(puzzles.format_summary(*result))
    return result


def run_uci_step():
    results, ai, baseline = eval_uci.run()
    avg_ms = sum(r["time_ms"] for r in results) / len(results) if results else None
    print(eval_uci.format_report("MinimaxPlayer depth 4", ai, avg_ms))
    print(eval_uci.format_report("Always win (baseline)", baseline))
    return ai, baseline


def run_playtest_step():
    result = playtest.run()
    print(playtest.format_summary(*result))
    return result


def run_graphs_step():
    saved, skipped = make_graphs.make_graphs()
    for path in saved:
        print(f"Saved: {path.name}")
    for message in skipped:
        print(f"Skipped {message}")
    return saved


def run_kpi_step():
    print("Running the unit tests...")
    rows = kpi_summary.run(tests=kpi_summary.run_unit_tests())
    print(kpi_summary.format_table(rows))
    return rows


def main():
    total_start = time.perf_counter()
    matches, t1 = step(1, "Match evaluation", run_matches_step)
    (puzzle_list, puzzle_rows, puzzle_summary), t2 = step(2, "Tactical puzzles", run_puzzles_step)
    (ai, baseline), t3 = step(3, "UCI positions", run_uci_step)
    _, t4 = step(4, "Playtest summary", run_playtest_step)
    graphs, t5 = step(5, "Graphs", run_graphs_step)
    kpis, t6 = step(6, "KPI summary", run_kpi_step)

    solved = {s["player"]: s["solved_pct"] for s in puzzle_summary if s["category"] == "all"}
    print("\n=== Summary ===")
    for r in matches:
        print(f"{r['matchup']:<27} win rate {show(r['win_rate_pct'], '%')}, illegal moves {r['illegal_moves']}")
    print("Puzzles solved: " + ", ".join(f"{p} {show(v, '%')}" for p, v in solved.items()))
    if ai and baseline:
        print(f"UCI macro F1: AI {ai['macro_f1']:.3f}, always-win baseline {baseline['macro_f1']:.3f}")
    statuses = [r["status"] for r in kpis]
    print("KPIs: " + ", ".join(f"{s} {statuses.count(s)}" for s in ["MET", "NOT MET", "NO DATA"]))
    print(f"Graphs: {len(graphs)} PNG files")
    print(f"All results are in {RESULTS_DIR}")
    print(f"Time per step (s): {t1:.0f}, {t2:.0f}, {t3:.0f}, {t4:.0f}, {t5:.0f}, {t6:.0f} "
          f"- total {time.perf_counter() - total_start:.0f} s")


if __name__ == "__main__":
    main()
