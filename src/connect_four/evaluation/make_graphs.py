"""Draw the Week 4 graphs from the CSV files in results/week4/ and save them as PNG.

    python -m src.connect_four.evaluation.make_graphs

Each player always has the same colour: AI (MinimaxPlayer) blue, RulePlayer orange,
RandomPlayer pink. The palette was checked for colour-blind separation. Every bar has
its value written on it, so the graphs can be read without telling colours apart.
"""

import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from . import RESULTS_DIR  # noqa: E402

COLOURS = {"MinimaxPlayer": "#6c9fd8", "RulePlayer": "#ee9a5c", "RandomPlayer": "#d27aa6",
           "Always win (baseline)": "#b3b3b3"}
LABELS = {"MinimaxPlayer": "AI (MinimaxPlayer, depth 4)", "RulePlayer": "RulePlayer",
          "RandomPlayer": "RandomPlayer", "Always win (baseline)": "Always predict win (baseline)"}
TEXT = "#333333"
GRID = "#e6e6e6"
ONE_SECOND_MS = 1000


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
        ax.annotate(fmt.format(height), (bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom",
                    fontsize=8, color=TEXT)


def save(fig, out_dir, name):
    path = out_dir / name
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path


def win_rate_graph(out_dir):
    df = pd.read_csv(out_dir / "match_results.csv")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.bar(df["matchup"], df["win_rate_pct"], color=[COLOURS[p] for p in df["player_a"]],
                  edgecolor="white", linewidth=2, width=0.6)
    label_bars(ax, bars, "{:.1f}%")
    ax.set_ylim(0, 110)
    style(ax, "Win rate per match-up (player A's wins)", "Match-up (player A vs player B)", "Win rate (%)")
    players = list(dict.fromkeys(df["player_a"]))
    ax.legend(handles=[Patch(color=COLOURS[p], label=f"Player A: {LABELS[p]}") for p in players],
              frameon=False, ncols=2, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    return save(fig, out_dir, "1_win_rate.png")


def move_time_graph(out_dir):
    df = pd.read_csv(out_dir / "ai_move_times.csv")
    groups = list(dict.fromkeys(df["matchup"]))
    data = [df.loc[df["matchup"] == g, "move_time_ms"] for g in groups]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    boxes = ax.boxplot(data, tick_labels=groups, patch_artist=True, widths=0.5,
                       medianprops={"color": TEXT}, flierprops={"markersize": 3, "markerfacecolor": TEXT})
    for box in boxes["boxes"]:
        box.set_facecolor(COLOURS["MinimaxPlayer"])
    for i, values in enumerate(data, start=1):
        ax.text(i + 0.3, values.median(), f"median\n{values.median():.1f} ms", va="center",
                fontsize=8, color=TEXT)
    ax.axhline(ONE_SECOND_MS, color=TEXT, linestyle="--", linewidth=1.2)
    ax.text(0.55, ONE_SECOND_MS * 0.8, "1 second (1000 ms) limit", va="top", fontsize=9, color=TEXT)
    ax.set_yscale("log")
    ax.set_xlim(0.5, len(groups) + 0.7)
    style(ax, "AI move time per match-up (depth 4)", "Match-up", "Move time (ms, log scale)")
    return save(fig, out_dir, "2_ai_move_time.png")


def puzzle_graph(out_dir):
    df = pd.read_csv(out_dir / "puzzle_summary.csv")
    df = df[df["category"] != "all"]
    categories = list(dict.fromkeys(df["category"]))
    players = ["MinimaxPlayer", "RulePlayer", "RandomPlayer"]
    width = 0.27
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for i, player in enumerate(players):
        values = [df[(df["player"] == player) & (df["category"] == c)]["solved_pct"].iloc[0] for c in categories]
        positions = [x + (i - 1) * width for x in range(len(categories))]
        bars = ax.bar(positions, values, width, color=COLOURS[player], label=LABELS[player],
                      edgecolor="white", linewidth=2)
        label_bars(ax, bars, "{:.0f}")
    ax.set_xticks(range(len(categories)), [c.replace("_", "\n") for c in categories])
    ax.set_ylim(0, 115)
    style(ax, "Tactical puzzles solved per category", "Puzzle category", "Solved (%)")
    ax.legend(frameon=False, ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    return save(fig, out_dir, "3_puzzle_success.png")


def confusion_graph(out_dir):
    df = pd.read_csv(out_dir / "uci_confusion_matrix.csv")
    df = df[df["model"] == "MinimaxPlayer depth 4"]
    classes = list(df["true_outcome"])
    values = df[[f"predicted_{c}" for c in classes]].to_numpy()
    fig, ax = plt.subplots(figsize=(5.8, 4.8))
    image = ax.imshow(values, cmap="Blues")
    for r in range(len(classes)):
        for c in range(len(classes)):
            dark_cell = values[r, c] > values.max() / 2
            ax.text(c, r, str(values[r, c]), ha="center", va="center", fontsize=12,
                    color="white" if dark_cell else TEXT)
    ax.set_xticks(range(len(classes)), classes)
    ax.set_yticks(range(len(classes)), classes)
    ax.set_title("UCI positions: confusion matrix of the AI (depth 4)", color=TEXT, fontsize=12, pad=12)
    ax.set_xlabel("Predicted outcome", color=TEXT)
    ax.set_ylabel("True outcome (perfect play)", color=TEXT)
    fig.colorbar(image, ax=ax, label="Number of positions")
    return save(fig, out_dir, "4_uci_confusion_matrix.png")


def f1_graph(out_dir):
    df = pd.read_csv(out_dir / "uci_metrics.csv")
    df = df[df["class"].isin(["win", "loss", "draw", "macro avg"])]
    models = [("MinimaxPlayer depth 4", "MinimaxPlayer"), ("Always win (baseline)", "Always win (baseline)")]
    classes = ["win", "loss", "draw", "macro avg"]
    width = 0.36
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for i, (model, key) in enumerate(models):
        values = [df[(df["model"] == model) & (df["class"] == c)]["f1"].iloc[0] for c in classes]
        positions = [x + (i - 0.5) * width for x in range(len(classes))]
        bars = ax.bar(positions, values, width, color=COLOURS[key], label=LABELS[key],
                      edgecolor="white", linewidth=2)
        label_bars(ax, bars, "{:.2f}")
    ax.set_xticks(range(len(classes)), ["win", "loss", "draw", "macro F1"])
    ax.set_ylim(0, 1.1)
    style(ax, "UCI positions: F1 score per class", "Outcome class", "F1 score (0-1)")
    ax.legend(frameon=False, loc="upper right")
    return save(fig, out_dir, "5_uci_f1_per_class.png")


GRAPHS = [("match_results.csv", win_rate_graph), ("ai_move_times.csv", move_time_graph),
          ("puzzle_summary.csv", puzzle_graph), ("uci_confusion_matrix.csv", confusion_graph),
          ("uci_metrics.csv", f1_graph)]


def make_graphs(out_dir=RESULTS_DIR):
    """Draw every graph whose CSV exists. Returns (saved paths, skipped messages)."""
    saved, skipped = [], []
    for csv_name, draw in GRAPHS:
        if (out_dir / csv_name).exists() and len(pd.read_csv(out_dir / csv_name)) > 0:
            saved.append(draw(out_dir))
        else:
            skipped.append(f"{draw.__name__}: No data ({csv_name} is missing or empty)")
    return saved, skipped


def main():
    saved, skipped = make_graphs()
    for path in saved:
        print(f"Saved: {path}")
    for message in skipped:
        print(f"Skipped {message}")


if __name__ == "__main__":
    main()
