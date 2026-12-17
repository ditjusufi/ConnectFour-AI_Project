"""Draw the graphs from the CSV files of one evaluation run and save them as PNG.

Every method always has the same colour: RulePlayer orange, RandomPlayer pink, Minimax blue
from light (depth 2) to dark (depth 6), the always-win baseline grey. The palette was checked
for colour-blind separation, and every bar and point has its value written on it, so the
graphs can be read without telling colours apart. A graph whose CSV is missing or empty is skipped.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from .methods import NOT_APPLICABLE, is_minimax  # noqa: E402
from .metrics import ONE_SECOND_MS  # noqa: E402
from .uci import BASELINE, CLASSES  # noqa: E402

COLOURS = {"RulePlayer": "#e8894a", "RandomPlayer": "#d27aa6", "Minimax d2": "#80b6f4",
           "Minimax d4": "#4a7fcb", "Minimax d6": "#25508f", BASELINE: "#b3b3b3"}
OTHER_DEPTH_COLOUR = "#6f8fb5"
TEXT = "#333333"
GRID = "#e6e6e6"
PLAIN_NUMBERS = FuncFormatter(lambda value, _: f"{value:g}")


def colour(method):
    return COLOURS.get(method, OTHER_DEPTH_COLOUR if is_minimax(method) else "#999999")


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, color=TEXT, fontsize=13, pad=12)
    ax.set_xlabel(xlabel, color=TEXT)
    ax.set_ylabel(ylabel, color=TEXT)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    ax.tick_params(colors=TEXT)


def label_bars(ax, bars, fmt):
    for bar in bars:
        height = bar.get_height()
        ax.annotate(fmt.format(height), (bar.get_x() + bar.get_width() / 2, height), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=8, color=TEXT)


def save(fig, out_dir, name):
    path = out_dir / name
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path


def read(out_dir, name):
    """The CSV as a table, or None if it is missing or empty."""
    path = out_dir / name
    if not path.exists():
        return None
    df = pd.read_csv(path)
    return None if df.empty else df


def win_rate_graph(out_dir):
    df = read(out_dir, "match_results.csv")
    if df is None or df["win_rate_pct"].isna().all():
        return None
    fig, ax = plt.subplots(figsize=(max(7, 1.4 * len(df)), 4.8))
    labels = [m.replace(" vs ", "\nvs ") for m in df["matchup"]]
    bars = ax.bar(labels, df["win_rate_pct"], color=[colour(m) for m in df["method"]],
                  edgecolor="white", linewidth=2, width=0.6)
    label_bars(ax, bars, "{:.1f}%")
    ax.set_ylim(0, 110)
    style(ax, "Win rate per match-up (wins of the first-named method)", "Match-up", "Win rate (%)")
    methods = list(dict.fromkeys(df["method"]))
    ax.legend(handles=[Patch(color=colour(m), label=m) for m in methods], frameon=False,
              ncols=len(methods), loc="upper center", bbox_to_anchor=(0.5, -0.25))
    return save(fig, out_dir, "win_rates.png")


def bar_per_method(df, column, title, ylabel, fmt, out_dir, name, log=False):
    df = df[pd.to_numeric(df[column], errors="coerce").notna()]
    if df.empty:
        return None
    values = df[column].astype(float)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.bar(df["method"], values, color=[colour(m) for m in df["method"]],
                  edgecolor="white", linewidth=2, width=0.6)
    label_bars(ax, bars, fmt)
    if log:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(PLAIN_NUMBERS)
        ax.axhline(ONE_SECOND_MS, color=TEXT, linestyle="--", linewidth=1.2)
        ax.text(-0.4, ONE_SECOND_MS * 1.15, "1 second (1000 ms)", fontsize=9, color=TEXT)
        ax.set_ylim(values.min() / 3, ONE_SECOND_MS * 4)
    else:
        ax.set_ylim(0, 110)
    style(ax, title, "Method", ylabel)
    return save(fig, out_dir, name)


def move_time_graph(out_dir):
    df = read(out_dir, "move_times.csv")
    if df is None:
        return None
    return bar_per_method(df, "median_ms", "Median move time per method", "Median move time (ms, log scale)",
                          "{:.2f} ms", out_dir, "move_times.png", log=True)


def tournament_graph(out_dir):
    df = read(out_dir, "tournament_crosstable.csv")
    if df is None:
        return None
    return bar_per_method(df, "overall_score_pct", "Round-robin tournament: score per method",
                          "Score (%, win = 1, draw = 0.5)", "{:.1f}%", out_dir, "tournament.png")


def puzzle_graph(out_dir):
    df = read(out_dir, "puzzle_summary.csv")
    if df is None:
        return None
    categories = list(dict.fromkeys(df["category"]))
    methods = list(dict.fromkeys(df["method"]))
    width = 0.8 / len(methods)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for i, method in enumerate(methods):
        mine = df[df["method"] == method].set_index("category")["solved_pct"]
        positions = [x + (i - (len(methods) - 1) / 2) * width for x in range(len(categories))]
        bars = ax.bar(positions, [mine.get(c, 0) for c in categories], width, color=colour(method),
                      label=method, edgecolor="white", linewidth=1.5)
        label_bars(ax, bars, "{:.0f}")
    ax.set_xticks(range(len(categories)), [c.replace("_", "\n") for c in categories])
    ax.set_ylim(0, 115)
    style(ax, "Tactical puzzles solved per category", "Puzzle category", "Solved (%)")
    ax.legend(frameon=False, ncols=len(methods), loc="upper center", bbox_to_anchor=(0.5, -0.22))
    return save(fig, out_dir, "puzzles.png")


def strength_speed_graph(out_dir):
    df = read(out_dir, "comparison_table.csv")
    if df is None:
        return None
    for column in ["median_move_ms", "tournament_score_pct"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df = df.dropna(subset=["median_move_ms", "tournament_score_pct"])
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for _, row in df.iterrows():
        ax.scatter(row["median_move_ms"], row["tournament_score_pct"], s=120, color=colour(row["method"]),
                   edgecolor="white", linewidth=2, zorder=3)
        ax.annotate(f"{row['method']}\n{row['tournament_score_pct']:.1f}%, {row['median_move_ms']:.2f} ms",
                    (row["median_move_ms"], row["tournament_score_pct"]), xytext=(8, 6),
                    textcoords="offset points", fontsize=8, color=TEXT, va="bottom")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(PLAIN_NUMBERS)
    ax.set_xlim(df["median_move_ms"].min() / 3, df["median_move_ms"].max() * 8)
    ax.set_ylim(0, 110)
    style(ax, "Strength vs speed", "Median move time (ms, log scale)", "Tournament score (%)")
    ax.grid(axis="x", color=GRID)
    return save(fig, out_dir, "strength_vs_speed.png")


def uci_f1_graph(out_dir):
    df = read(out_dir, "uci_metrics.csv")
    if df is None:
        return None
    df = df[df["positions"].astype(str) != NOT_APPLICABLE]
    if df.empty:
        return None
    columns = [f"f1_{c}" for c in CLASSES] + ["macro_f1"]
    models = list(df["model"])
    width = 0.8 / len(models)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for i, model in enumerate(models):
        values = df[df["model"] == model][columns].astype(float).iloc[0]
        positions = [x + (i - (len(models) - 1) / 2) * width for x in range(len(columns))]
        bars = ax.bar(positions, values, width, color=colour(model), label=model, edgecolor="white", linewidth=1.5)
        label_bars(ax, bars, "{:.2f}")
    ax.set_xticks(range(len(columns)), CLASSES + ["macro F1"])
    ax.set_ylim(0, 1.1)
    style(ax, "UCI positions: F1 score per class", "Outcome class", "F1 score (0-1)")
    ax.legend(frameon=False, ncols=len(models), loc="upper center", bbox_to_anchor=(0.5, -0.18))
    return save(fig, out_dir, "uci_f1.png")


def uci_confusion_graph(out_dir):
    df = read(out_dir, "uci_confusion_matrix.csv")
    if df is None:
        return None
    models = [m for m in dict.fromkeys(df["model"]) if m != BASELINE]
    if not models:
        return None
    fig, axes = plt.subplots(1, len(models), figsize=(4.2 * len(models), 4.2), squeeze=False)
    for ax, model in zip(axes[0], models):
        mine = df[df["model"] == model]
        values = mine[[f"predicted_{c}" for c in CLASSES]].to_numpy()
        ax.imshow(values, cmap="Blues", vmin=0)
        for r in range(len(CLASSES)):
            for c in range(len(CLASSES)):
                ax.text(c, r, str(values[r, c]), ha="center", va="center", fontsize=11,
                        color="white" if values[r, c] > values.max() / 2 else TEXT)
        ax.set_xticks(range(len(CLASSES)), CLASSES)
        ax.set_yticks(range(len(CLASSES)), list(mine["true_outcome"]))
        ax.set_title(model, color=TEXT, fontsize=11)
        ax.set_xlabel("Predicted outcome", color=TEXT)
        ax.set_ylabel("True outcome (perfect play)", color=TEXT)
    fig.suptitle("UCI positions: confusion matrix (number of positions)", color=TEXT, fontsize=13)
    return save(fig, out_dir, "uci_confusion.png")


GRAPHS = [win_rate_graph, move_time_graph, tournament_graph, puzzle_graph, strength_speed_graph,
          uci_f1_graph, uci_confusion_graph]


def make_graphs(out_dir):
    """Draw every graph that has data. Returns (saved paths, names of the skipped graphs)."""
    saved, skipped = [], []
    for draw in GRAPHS:
        path = draw(out_dir)
        if path is None:
            skipped.append(draw.__name__)
        else:
            saved.append(path)
    return saved, skipped
