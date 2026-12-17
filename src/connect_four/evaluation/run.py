"""Run an evaluation from a config file.

    python -m src.connect_four.evaluation.run --config configs/baseline_eval.json
    python -m src.connect_four.evaluation.run --config configs/depth_experiment.json --only tournament,puzzles
    python -m src.connect_four.evaluation.run --config configs/quick.json --depths 2 4 --games 4 --out results/try
    python -m src.connect_four.evaluation.run --final

Stages (in this order): matches, tournament, puzzles, uci, playtest, failures, graphs.
Every result is a CSV file in the output folder, and config_used.json records the exact
settings. --final runs the unit tests and builds results/final from the results of
baseline_eval and depth_experiment.
"""

import argparse
import json
import time
from datetime import datetime

import pandas as pd

from .. import database
from ..demo import build_demo_database
from . import failures, final, games, graphs, openings, playtest, puzzles, summary, uci
from .config import DEMO_DATABASE, apply_overrides, load_config, project_path
from .metrics import crosstable, match_row, move_time_row, move_times, pair_results, raw_game_rows, show

BASELINE_MATCHUP = "RulePlayer vs RandomPlayer (baseline)"


def write(rows, out_dir, name):
    pd.DataFrame(rows, dtype=object).to_csv(out_dir / name, index=False)


def open_database(config, out_dir):
    """The database of the run. "demo" uses demo.db in the output folder, built from data/demo if it is missing."""
    if config.get("database") == DEMO_DATABASE:
        demo_path = out_dir / "demo.db"
        if not demo_path.exists():
            build_demo_database(demo_path).close()
        return database.create_database(demo_path)
    return database.create_database(project_path(config["database"]))


def match_results(conn, config, illegal):
    """One row per match-up, and the baseline games as the last row."""
    settings = config["matches"]
    rows, played = [], []
    for method, opponent in games.match_pairs(config["methods"], settings["opponents"]):
        mine = games.load_match_games(conn, method, opponent)
        played += mine
        rows.append(match_row(f"{method} vs {opponent}", method, opponent, mine,
                              illegal.get(("matches", method, opponent), 0)))
    if settings.get("include_baseline"):
        rows.append(match_row(BASELINE_MATCHUP, "RulePlayer", "RandomPlayer", games.load_baseline_games(conn)))
    return rows, played


def run(config, verbose=True):
    """Run the stages of the config. Returns {stage: seconds} and writes every result file."""
    say = print if verbose else (lambda *args, **kwargs: None)
    started = datetime.now().isoformat(timespec="seconds")
    out_dir = project_path(config["out"])
    out_dir.mkdir(parents=True, exist_ok=True)
    stages, methods = config["stages"], config["methods"]
    conn = open_database(config, out_dir)
    before = games.protected_snapshot(conn)
    say(f"Config: {config['name']} - methods: {', '.join(methods)} - stages: {', '.join(stages)}")
    say(f"Baseline and human games before the run: {len(before[0])} games, {len(before[1])} moves")
    timings, illegal, match_games, tournament_games = {}, {}, [], []

    def stage(name):
        say(f"\n=== {name} ===")
        return time.perf_counter()

    if "matches" in stages:
        start = stage("matches")
        settings = config["matches"]
        schedule = games.match_schedule(methods, settings["opponents"], settings["games_per_starter"])
        illegal.update(games.play_and_save(conn, schedule, verbose))
        rows, match_games = match_results(conn, config, illegal)
        write(rows, out_dir, "match_results.csv")
        for r in rows:
            say(f"  {r['matchup']:<40} win rate {show(r['win_rate_pct'], '%')}, illegal moves {r['illegal_moves']}")
        timings["matches"] = time.perf_counter() - start

    if "tournament" in stages:
        start = stage("tournament")
        settings = config["tournament"]
        opening_list = openings.load_openings(project_path(settings["openings_file"]))[:settings["openings"]]
        schedule = games.tournament_schedule(methods, opening_list, settings["seed"])
        illegal.update(games.play_and_save(conn, schedule, verbose))
        tournament_games = games.load_tournament_games(conn, methods)
        pairs = games.tournament_pairs(methods)
        write(pair_results(tournament_games, pairs, illegal), out_dir, "tournament_pairs.csv")
        cross = crosstable(tournament_games, [m for m in methods if m != "RandomPlayer"])
        write(cross, out_dir, "tournament_crosstable.csv")
        for r in cross:
            say(f"  {r['method']:<12} score {show(r['overall_score_pct'], '%')} in {r['games']} games")
        timings["tournament"] = time.perf_counter() - start

    if not match_games and "matches" in config:
        match_games = match_results(conn, config, illegal)[1]
    if "matches" in stages or "tournament" in stages:
        timed = match_games + tournament_games
        write([move_time_row(m, move_times(timed, m)) for m in methods], out_dir, "move_times.csv")
        baseline = games.load_baseline_games(conn) if config.get("matches", {}).get("include_baseline") else []
        write(raw_game_rows(match_games + tournament_games + baseline), out_dir, "raw_games.csv")

    if "puzzles" in stages:
        start = stage("puzzles")
        settings = config["puzzles"]
        puzzle_list, _ = puzzles.load_puzzles(project_path(settings["file"]), verbose)
        rows = puzzles.solve_puzzles(puzzle_list, methods, settings["tries"], settings["seed"])
        solved = puzzles.summarize(rows, methods)
        write(rows, out_dir, "puzzle_results.csv")
        write(solved, out_dir, "puzzle_summary.csv")
        say(puzzles.format_summary(puzzle_list, rows, solved, methods))
        timings["puzzles"] = time.perf_counter() - start

    if "uci" in stages:
        start = stage("uci")
        settings = config["uci"]
        positions = uci.load_sample(conn, settings, project_path)
        say(f"  {len(positions)} positions, threshold +/-{settings['threshold']}")
        metric_rows, matrix_rows, error_rows = uci.evaluate(positions, methods, settings["threshold"], verbose)
        write(metric_rows, out_dir, "uci_metrics.csv")
        write(matrix_rows, out_dir, "uci_confusion_matrix.csv")
        write(error_rows, out_dir, "uci_errors.csv")
        write([{"position_id": pid, "outcome": outcome} for pid, _, outcome in positions], out_dir, "uci_sample_ids.csv")
        for r in metric_rows:
            say(f"  {r['model']:<24} accuracy {r['accuracy']}, macro F1 {r['macro_f1']}")
        timings["uci"] = time.perf_counter() - start

    if "playtest" in stages:
        start = stage("playtest")
        rows, problems = playtest.read_playtest()
        questionnaire, human = playtest.summarize_questionnaire(rows), playtest.summarize_human_games(conn)
        write(playtest.summary_rows(questionnaire, human), out_dir, "playtest_summary.csv")
        say(playtest.format_summary(questionnaire, human, problems))
        timings["playtest"] = time.perf_counter() - start

    if "failures" in stages:
        start = stage("failures")
        if not tournament_games:
            tournament_games = games.load_tournament_games(conn, methods)
        rows = failures.failure_cases(match_games + tournament_games, config["failures"]["analysis_depth"])
        write(rows, out_dir, "failure_cases.csv")
        reasons = pd.Series([r["reason"] for r in rows], dtype=object).value_counts().to_dict()
        say(f"  Minimax losses or draws: {len(rows)} {reasons}")
        timings["failures"] = time.perf_counter() - start

    write(summary.comparison_rows(out_dir, methods), out_dir, "comparison_table.csv")
    if "graphs" in stages:
        start = stage("graphs")
        saved, skipped = graphs.make_graphs(out_dir)
        say(f"  Saved: {', '.join(p.name for p in saved)}")
        if skipped:
            say(f"  Skipped (no data): {', '.join(skipped)}")
        timings["graphs"] = time.perf_counter() - start

    unchanged = games.protected_snapshot(conn) == before
    conn.close()
    finished = datetime.now().isoformat(timespec="seconds")
    write(summary.model_log_rows(config, started, finished), out_dir, "model_log.csv")
    (out_dir / "config_used.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    say(f"\nBaseline and human games unchanged: {'yes' if unchanged else 'NO'}")
    if not unchanged:
        raise RuntimeError("The evaluation changed baseline or human games in the database.")
    say(f"Results: {out_dir}")
    say("Time per stage (s): " + ", ".join(f"{k} {v:.0f}" for k, v in timings.items()))
    return timings


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run a Connect Four evaluation from a config file.")
    parser.add_argument("--config", help="config file, e.g. configs/quick.json")
    parser.add_argument("--only", help="comma-separated stages to run, e.g. tournament,puzzles")
    parser.add_argument("--depths", type=int, nargs="+", help="Minimax depths to compare, e.g. 2 4 6")
    parser.add_argument("--games", type=int, help="games per match-up (even: half with each starter)")
    parser.add_argument("--openings", type=int, help="number of tournament openings")
    parser.add_argument("--out", help="output folder")
    parser.add_argument("--final", action="store_true",
                        help="run the unit tests and build results/final from the two main configs")
    args = parser.parse_args(argv)
    if not args.config and not args.final:
        parser.error("give --config or --final")
    return args


def main(argv=None):
    args = parse_args(argv)
    if args.config:
        config = apply_overrides(load_config(args.config), only=args.only.split(",") if args.only else None,
                                 depths=args.depths, games=args.games, openings=args.openings, out=args.out)
        start = time.perf_counter()
        run(config)
        print(f"Total time: {time.perf_counter() - start:.0f} s")
    if args.final:
        final.make_final()


if __name__ == "__main__":
    main()
