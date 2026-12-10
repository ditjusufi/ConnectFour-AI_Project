"""Draw the Week 5 graphs from results/week5/comparison_table.csv.

Same pastel style as Week 4: RulePlayer orange, MinimaxPlayer blue from light (depth 2)
to dark (depth 6). The palette was checked for colour-blind separation, and every bar
and point has its value or name written on it.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from ..evaluation.make_graphs import ONE_SECOND_MS, TEXT, label_bars, save, style  # noqa: E402
from . import RESULTS_DIR  # noqa: E402

PLAIN_NUMBERS = FuncFormatter(lambda value, _: f"{value:g}")
COLOURS = {"RulePlayer": "#e8894a", "Minimax d2": "#80b6f4", "Minimax d4": "#4a7fcb", "Minimax d6": "#25508f"}


def bar_graph(df, column, title, ylabel, fmt, out_dir, name, log=False):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.bar(df["method"], df[column], color=[COLOURS[m] for m in df["method"]],
                  edgecolor="white", linewidth=2, width=0.6)
    label_bars(ax, bars, fmt)
    if log:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(PLAIN_NUMBERS)
        ax.axhline(ONE_SECOND_MS, color=TEXT, linestyle="--", linewidth=1.2)
        ax.text(-0.4, ONE_SECOND_MS * 1.15, "1 second (1000 ms)", fontsize=9, color=TEXT)
        ax.set_ylim(df[column].min() / 3, ONE_SECOND_MS * 4)
    else:
        ax.set_ylim(0, 110)
    style(ax, title, "Method", ylabel)
    return save(fig, out_dir, name)


def strength_speed_graph(df, out_dir):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for _, row in df.iterrows():
        ax.scatter(row["median_move_ms"], row["tournament_score_pct"], s=120, color=COLOURS[row["method"]],
                   edgecolor="white", linewidth=2, zorder=3)
        ax.annotate(f"{row['method']}\n{row['tournament_score_pct']:.1f}%, {row['median_move_ms']:.2f} ms",
                    (row["median_move_ms"], row["tournament_score_pct"]), xytext=(8, 6),
                    textcoords="offset points", fontsize=8, color=TEXT, va="bottom")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(PLAIN_NUMBERS)
    ax.set_xlim(df["median_move_ms"].min() / 3, df["median_move_ms"].max() * 8)
    ax.set_ylim(0, 110)
    style(ax, "Strength vs speed", "Median move time (ms, log scale)", "Tournament score (%)")
    ax.grid(axis="x", color="#e6e6e6")
    return save(fig, out_dir, "4_strength_vs_speed.png")


def make_graphs(out_dir=RESULTS_DIR):
    df = pd.read_csv(out_dir / "comparison_table.csv")
    return [
        bar_graph(df, "tournament_score_pct", "Round-robin tournament: score per method",
                  "Score (%, win = 1, draw = 0.5)", "{:.1f}%", out_dir, "1_tournament_score.png"),
        bar_graph(df, "puzzle_solved_pct", "Tactical puzzles solved per method (20 puzzles)",
                  "Solved (%)", "{:.1f}%", out_dir, "2_puzzle_success.png"),
        bar_graph(df, "median_move_ms", "Median move time per method", "Median move time (ms, log scale)",
                  "{:.2f} ms", out_dir, "3_median_move_time.png", log=True),
        strength_speed_graph(df, out_dir),
    ]
