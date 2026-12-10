"""Run the whole Week 5 experiment with one command (about 25 minutes).

    python -m src.connect_four.experiment.run_week5

1. load the 50 openings          4. puzzles for every method
2. round-robin tournament (600)  5. UCI positions for depth 2, 4, 6
3. depth 2, 4, 6 vs Random (600) 6. tables, failure cases, model log and graphs
All results go to results/week5/. Earlier games in the database are checked to be unchanged.
"""

import time
from datetime import datetime

import pandas as pd

from .. import database
from ..ai import (CENTER_DISC_SCORE, MOVE_ORDER, OPPONENT_THREE_SCORE, OWN_THREE_SCORE,
                  OWN_TWO_SCORE, WIN_SCORE)
from ..evaluation import eval_uci, puzzles
from ..evaluation.metrics import show
from . import NOT_APPLICABLE, RESULTS_DIR, failures, game_metrics, games, graphs, openings, positions
from .methods import METHODS, MINIMAX_METHODS


def earlier_games(db_path=database.DB_PATH):
    """All games and moves that are not experiment games, to check that they never change."""
    conn = database.connect(db_path)
    game_rows = conn.execute("SELECT * FROM games WHERE source != 'experiment' ORDER BY game_id").fetchall()
    move_rows = conn.execute("SELECT m.* FROM moves m JOIN games g ON g.game_id = m.game_id "
                             "WHERE g.source != 'experiment' ORDER BY m.move_id").fetchall()
    conn.close()
    return [tuple(r) for r in game_rows], [tuple(r) for r in move_rows]


def same_as_week4_eval(conn, vs_random_games):
    """How many Minimax d4 vs Random games have exactly the moves of the Week 4 eval game with the same seed."""
    week4 = {g["seed"]: [m["column_played"] for m in database.get_moves(conn, g["game_id"])]
             for g in conn.execute("SELECT * FROM games WHERE source = 'eval' AND player2_type = 'RandomPlayer'")}
    mine = [g for g in vs_random_games if g["method1"] == "Minimax d4"]
    same = sum(week4.get(g["seed"]) == [m["column_played"] for m in g["moves"]] for g in mine)
    return same, len(mine)


def comparison_rows(crosstable, vs_random, puzzle_summary, uci_rows, time_rows):
    score = {r["method"]: r["overall_score_pct"] for r in crosstable}
    tour_games = {r["method"]: r["games"] for r in crosstable}
    random = {r["method"]: r for r in vs_random}
    solved = {r["method"]: r["solved_pct"] for r in puzzle_summary if r["category"] == "all"}
    uci = {r["model"]: r for r in uci_rows}
    times = {r["method"]: r for r in time_rows}
    rows = []
    for method, depth in METHODS.items():
        t = times[method]
        rows.append({"method": method, "depth": depth if depth else NOT_APPLICABLE,
                     "tournament_score_pct": score[method], "tournament_games": tour_games[method],
                     "win_rate_vs_random_pct": random[method]["win_rate_pct"],
                     "vs_random_games": random[method]["games"], "puzzle_solved_pct": solved[method],
                     "uci_macro_f1": uci[method]["macro_f1"], "uci_accuracy": uci[method]["accuracy"],
                     "avg_move_ms": t["avg_ms"], "median_move_ms": t["median_ms"], "p95_move_ms": t["p95_ms"],
                     "max_move_ms": t["max_ms"], "moves_under_1s_pct": t["under_1s_pct"],
                     "timed_moves": t["timed_moves"]})
    return rows


def model_log_rows(started, finished, openings_count):
    weights = (f"win {WIN_SCORE:,} + depth left; own three {OWN_THREE_SCORE}; own two {OWN_TWO_SCORE}; "
               f"opponent three {OPPONENT_THREE_SCORE}; centre disc {CENTER_DISC_SCORE}")
    order = " ".join(str(c + 1) for c in MOVE_ORDER) + " (columns 1-7, centre first)"
    rows = []
    for method, depth in METHODS.items():
        minimax = depth is not None
        rows.append({
            "method": method, "player_class": "MinimaxPlayer" if minimax else "RulePlayer",
            "depth": depth if minimax else NOT_APPLICABLE,
            "score_weights": weights if minimax else "not used (rules: win now, block, else random)",
            "move_order": order if minimax else "lowest winning / blocking column, else seeded random",
            "seeds": ("no randomness" if minimax else
                      f"tournament {games.TOURNAMENT_SEED} + 2 x opening id + game (0/1); "
                      f"puzzles {puzzles.TRY_BASE_SEED}-{puzzles.TRY_BASE_SEED + puzzles.TRIES - 1}; "
                      "vs Random: Week 2 baseline games (seed 42 + game)"),
            "opponent_random_seeds": (f"{games.VS_RANDOM_SEED}-{games.VS_RANDOM_SEED + 2 * games.GAMES_PER_STARTER - 1}"
                                      if minimax else "43-242 (Week 2 baseline)"),
            "openings": f"{openings_count} (seed {openings.OPENINGS_SEED}, data/week5_openings.json)",
            "uci_threshold": f"+/-{eval_uci.WIN_THRESHOLD}" if minimax else NOT_APPLICABLE,
            "uci_sample": "Week 4 ids (results/week4/uci_sample_ids.csv)" if minimax else NOT_APPLICABLE,
            "run_started_at": started, "run_finished_at": finished})
    return rows


def write(rows, out_dir, name):
    pd.DataFrame(rows, dtype=object).to_csv(out_dir / name, index=False)


def run(db_path=database.DB_PATH, out_dir=RESULTS_DIR, n_openings=None, pairs=games.PAIRS,
        games_per_starter=games.GAMES_PER_STARTER, uci_size=None):
    """Run every step. The optional limits are only for quick checks; the defaults are the full experiment."""
    started = datetime.now().isoformat(timespec="seconds")
    timings = {}
    clock = time.perf_counter()

    def lap(name):
        nonlocal clock
        timings[name] = time.perf_counter() - clock
        clock = time.perf_counter()

    out_dir.mkdir(parents=True, exist_ok=True)
    opening_list = openings.load_openings()[:n_openings]
    before = earlier_games(db_path)
    print(f"Openings: {len(opening_list)}. Earlier games in the database: {len(before[0])} games, "
          f"{len(before[1])} moves")
    lap("openings")

    print("\n=== Round-robin tournament ===")
    games.play_and_save(games.tournament_schedule(opening_list, pairs), db_path)
    lap("tournament")
    print("\n=== Games against RandomPlayer ===")
    games.play_and_save(games.vs_random_schedule(games_per_starter=games_per_starter), db_path)
    lap("vs_random")

    conn = database.connect(db_path)
    tournament = games.load_games(conn, "tournament")
    vs_random = games.load_games(conn, "vs_random")
    baseline = games.load_baseline_games(conn)
    week4_same = same_as_week4_eval(conn, vs_random)
    conn.close()

    print("\n=== Puzzles ===")
    puzzle_list, _ = puzzles.load_puzzles()
    puzzle_rows = positions.solve_puzzles(puzzle_list)
    puzzle_summary = positions.puzzle_summary(puzzle_rows)
    lap("puzzles")

    print("=== UCI positions ===")
    sample = positions.load_uci_sample()[:uci_size]
    uci_positions = positions.load_uci_positions(sample, db_path)
    uci_results = {}
    for method in MINIMAX_METHODS:
        start = time.perf_counter()
        uci_results.update(positions.evaluate_uci(uci_positions, [METHODS[method]]))
        print(f"  {method}: {len(uci_positions)} positions ({time.perf_counter() - start:.0f} s)", flush=True)
    uci_rows, uci_matrices = positions.uci_metric_rows(uci_results)
    lap("uci")

    print("=== Tables, failure cases and graphs ===")
    timed_games = tournament + vs_random
    time_rows = [game_metrics.move_time_row(m, game_metrics.move_times(timed_games, m)) for m in METHODS]
    pair_rows = game_metrics.pair_results(tournament, pairs)
    cross = game_metrics.crosstable(tournament)
    random_rows = game_metrics.vs_random_results(baseline + vs_random)
    failure_rows = failures.failure_cases(tournament + vs_random)
    comparison = comparison_rows(cross, random_rows, puzzle_summary, uci_rows, time_rows)

    write(game_metrics.raw_game_rows(tournament + vs_random + baseline), out_dir, "raw_games.csv")
    write(pair_rows, out_dir, "tournament_pairs.csv")
    write(cross, out_dir, "tournament_crosstable.csv")
    write(random_rows, out_dir, "vs_random_results.csv")
    write(puzzle_rows, out_dir, "puzzle_results.csv")
    write(puzzle_summary, out_dir, "puzzle_summary.csv")
    write(uci_rows, out_dir, "uci_metrics.csv")
    write(uci_matrices, out_dir, "uci_confusion_matrix.csv")
    write(time_rows, out_dir, "move_times.csv")
    write(failure_rows, out_dir, "failure_cases.csv")
    write(comparison, out_dir, "comparison_table.csv")
    saved_graphs = graphs.make_graphs(out_dir)
    lap("tables")

    unchanged = earlier_games(db_path) == before
    finished = datetime.now().isoformat(timespec="seconds")
    write(model_log_rows(started, finished, len(opening_list)), out_dir, "model_log.csv")
    return {"comparison": comparison, "cross": cross, "pairs": pair_rows, "puzzles": puzzle_summary,
            "puzzle_rows": puzzle_rows, "uci": uci_rows, "times": time_rows, "failures": failure_rows,
            "random": random_rows, "unchanged": unchanged, "earlier": before, "week4_same": week4_same,
            "graphs": saved_graphs, "timings": timings, "games": (len(tournament), len(vs_random))}


def print_summary(result, total_seconds):
    print("\n=== Summary ===")
    print(f"Games played: {result['games'][0]} tournament, {result['games'][1]} vs RandomPlayer")
    print(f"{'method':<12}{'score %':>9}{'vs Random':>11}{'puzzles':>9}{'UCI F1':>16}{'median ms':>11}{'max ms':>10}")
    for r in result["comparison"]:
        f1 = r["uci_macro_f1"] if isinstance(r["uci_macro_f1"], str) else f"{r['uci_macro_f1']:.4f}"
        print(f"{r['method']:<12}{show(r['tournament_score_pct']):>9}{show(r['win_rate_vs_random_pct']):>11}"
              f"{show(r['puzzle_solved_pct']):>9}{f1:>16}{show(r['median_move_ms']):>11}{show(r['max_move_ms']):>10}")
    reasons = pd.Series([f["reason"] for f in result["failures"]]).value_counts().to_dict()
    print(f"Minimax losses or draws: {len(result['failures'])} {reasons}")
    same, total = result["week4_same"]
    print(f"Minimax d4 vs Random games identical to the Week 4 eval games: {same}/{total}")
    print(f"Earlier games unchanged: {'yes' if result['unchanged'] else 'NO'} "
          f"({len(result['earlier'][0])} games, {len(result['earlier'][1])} moves)")
    print(f"Graphs: {len(result['graphs'])} PNG files. All results are in {RESULTS_DIR}")
    print("Time per step (s): " + ", ".join(f"{k} {v:.0f}" for k, v in result["timings"].items()))
    print(f"Total time: {total_seconds / 60:.1f} minutes ({total_seconds:.0f} s)")


def main():
    start = time.perf_counter()
    result = run()
    print_summary(result, time.perf_counter() - start)


if __name__ == "__main__":
    main()
