"""The evaluation package: metrics, configs, schedules, puzzles, UCI, playtest, KPIs and a full quick run.

Every test uses temporary databases and folders. The full run uses configs/quick.json on the
demo data, so it works without the full database.
"""

import copy
import json
import random
from collections import Counter

import pandas as pd
import pytest

from src.connect_four import database
from src.connect_four.evaluation import final, games, graphs, openings, playtest, puzzles, run, uci
from src.connect_four.evaluation.config import STAGES, apply_overrides, load_config
from src.connect_four.evaluation.failures import BEYOND_HORIZON, DRAW, LOST_AT_FIRST_MOVE, decided_earlier
from src.connect_four.evaluation.methods import NOT_APPLICABLE, depth_of, make_method, player_type
from src.connect_four.evaluation.metrics import (NO_DATA, classification_report, confusion_matrix, match_row, mean,
                                                 median, move_time_row, pair_results, percentage, percentile,
                                                 replay_illegal_moves, show)
from src.connect_four.game import play_game
from src.connect_four.generate_games import generate_games
from tests.helpers import CLASSES, SIX_EXAMPLES, raised, save_one_human_game, source_counts

TRUE, PRED = SIX_EXAMPLES
QUICK_METHODS = ["RulePlayer", "Minimax d2", "Minimax d4"]
DEPTH_METHODS = ["RulePlayer", "Minimax d2", "Minimax d4", "Minimax d6"]
HEADER = "participant,games_played,games_won_by_human,clarity_score,challenge_score,fun_score,comment\n"
VALID_PUZZLE = {"id": "T1", "category": "win_now", "to_move": "X", "correct_columns": [4],
                "board": [".......", ".......", ".......", ".......", "OO.....", "XXX...O"], "explanation": "test"}


def puzzle_with(**fields):
    puzzle = copy.deepcopy(VALID_PUZZLE)
    puzzle.update(fields)
    return puzzle


def simple_game(winner, starting_player, num_moves):
    return {"winner": winner, "starting_player": starting_player, "num_moves": num_moves, "moves": [],
            "method1": "RulePlayer", "method2": "RandomPlayer", "opening_id": None}


@pytest.fixture(scope="module")
def quick_run(tmp_path_factory):
    """configs/quick.json run once into a temporary folder (demo database)."""
    out_dir = tmp_path_factory.mktemp("quick")
    config = apply_overrides(load_config("configs/quick.json"), out=str(out_dir))
    run.run(config, verbose=False)
    return config, out_dir


def test_win_rate_193_of_200(check):
    """percentage(193, 200) is 96.5."""
    check(percentage(193, 200), 96.5)


def test_median_and_nearest_rank_percentile(check):
    """Median of odd and even lists, and the nearest-rank 95th and 50th percentile."""
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    check((median([5, 1, 3]), median(values)), (3, 55))
    check((percentile(values, 95), percentile(values, 50), percentile([7], 95)), (100, 50, 7))


def test_confusion_matrix_of_six_examples(check):
    """confusion_matrix counts true (rows) against predicted (columns)."""
    check(confusion_matrix(TRUE, PRED, CLASSES), {"win": {"win": 2, "loss": 1, "draw": 0},
                                                  "loss": {"win": 0, "loss": 1, "draw": 1},
                                                  "draw": {"win": 0, "loss": 0, "draw": 1}})


def test_precision_recall_and_f1_per_class(check):
    """Precision, recall and F1 of each class of the 3x3 example, checked by hand."""
    report = classification_report(TRUE, PRED, CLASSES)
    check(", ".join(f"{c}: P={report['per_class'][c]['precision']:.3f} R={report['per_class'][c]['recall']:.3f} "
                    f"F1={report['per_class'][c]['f1']:.3f}" for c in CLASSES),
          "win: P=1.000 R=0.667 F1=0.800, loss: P=0.500 R=0.500 F1=0.500, draw: P=0.500 R=1.000 F1=0.667")
    check([report["per_class"][c]["support"] for c in CLASSES], [3, 2, 1])


def test_accuracy_and_macro_f1(check):
    """Accuracy 4/6 and macro F1 = mean of the three F1 scores."""
    report = classification_report(TRUE, PRED, CLASSES)
    check(f"accuracy={report['accuracy']:.3f}, macro_f1={report['macro_f1']:.3f}", "accuracy=0.667, macro_f1=0.656")


def test_class_that_is_never_predicted_gets_precision_zero(check):
    """A class that is never predicted gets precision 0 and F1 0 (like sklearn)."""
    report = classification_report(["win", "loss"], ["win", "win"], CLASSES)
    check((report["per_class"]["loss"]["precision"], report["per_class"]["draw"]["f1"]), (0.0, 0.0))


def test_metrics_match_sklearn_if_it_is_installed(check):
    """The hand-written metrics give the same numbers as sklearn (skipped when sklearn is not installed)."""
    sklearn_metrics = pytest.importorskip("sklearn.metrics")
    report = classification_report(TRUE, PRED, CLASSES)
    _, _, f1, _ = sklearn_metrics.precision_recall_fscore_support(TRUE, PRED, labels=CLASSES, zero_division=0)
    check([round(report["per_class"][c]["f1"], 6) for c in CLASSES], [round(v, 6) for v in f1])


def test_empty_data_gives_none_instead_of_dividing_by_zero(check):
    """Every metric returns None (shown as No data) when there is no data."""
    check((percentage(0, 0), mean([]), median([]), percentile([], 95), classification_report([], [], CLASSES)),
          (None, None, None, None, None))
    check(show(None), NO_DATA)


def test_move_time_statistics(check):
    """Median, 95th percentile, maximum and % under 1 second of the move times."""
    row = move_time_row("Minimax d4", [10, 20, 30, 40, 2000])
    check((row["median_ms"], row["p95_ms"], row["max_ms"], row["under_1s_pct"]), (30, 2000, 2000, 80.0))


def test_match_with_zero_games_has_no_division_by_zero(check):
    """A match-up without games gives empty values, not an error."""
    row = match_row("Minimax d4 vs RandomPlayer", "Minimax d4", "RandomPlayer", [])
    check((row["games"], row["win_rate_pct"], row["median_move_ms"], row["shortest_game"]), (0, None, None, None))


def test_match_numbers_for_a_small_known_example(check):
    """4 known games: wins, losses, draws, win rates per starter and game lengths."""
    sample = [simple_game(1, 1, 7), simple_game(2, 1, 10), simple_game(0, 2, 42), simple_game(1, 2, 9)]
    row = match_row("RulePlayer vs RandomPlayer", "RulePlayer", "RandomPlayer", sample)
    check((row["games"], row["wins"], row["losses"], row["draws"], row["win_rate_pct"]), (4, 2, 1, 1, 50.0))
    check((row["win_rate_method_starts_pct"], row["win_rate_opponent_starts_pct"]), (50.0, 50.0))
    check((row["avg_game_length"], row["shortest_game"], row["longest_game"]), (17.0, 7, 42))


def test_baseline_games_are_read_from_the_database(check, tmp_path):
    """The 200 baseline games are read from the database: win rate 96.5%, totals add up."""
    db_path = tmp_path / "baseline.db"
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    row = match_row("baseline", "RulePlayer", "RandomPlayer", games.load_baseline_games(conn))
    conn.close()
    check((row["games"], row["wins"] + row["losses"] + row["draws"], row["win_rate_pct"]), (200, 200, 96.5))
    check((row["timed_moves"], row["illegal_moves"]), (0, 0))
    check(7 <= row["shortest_game"] <= row["avg_game_length"] <= row["longest_game"] <= 42, True)


@pytest.mark.parametrize("name", ["baseline_eval", "depth_experiment", "quick"])
def test_configs_are_valid(check, name):
    """Every config in configs/ loads and passes the checks."""
    config = load_config(f"configs/{name}.json")
    check((config["name"], set(config["stages"]) <= set(STAGES)), (name, True))


def test_command_line_overrides(check):
    """--only, --depths, --games, --openings and --out change a copy of the config."""
    config = load_config("configs/depth_experiment.json")
    changed = apply_overrides(config, only=["puzzles", "tournament"], depths=[3, 5], games=10, openings=4, out="x")
    check(changed["stages"], ["tournament", "puzzles"])
    check(changed["methods"], ["RulePlayer", "Minimax d3", "Minimax d5"])
    check((changed["matches"]["games_per_starter"], changed["tournament"]["openings"], changed["out"]), (5, 4, "x"))
    check(config["methods"], DEPTH_METHODS)


@pytest.mark.parametrize("options", [{"games": 5}, {"only": ["dance"]}, {"depths": [0]}],
                         ids=["odd_games", "unknown_stage", "depth_0"])
def test_wrong_overrides_are_refused(check, options):
    """An odd number of games, an unknown stage or depth 0 is refused with ValueError."""
    config = load_config("configs/depth_experiment.json")
    check(raised(lambda: apply_overrides(config, **options)), "ValueError")


def test_command_line_without_config_or_final_stops(check):
    """The runner needs --config or --final."""
    try:
        run.parse_args([])
        result = "no error"
    except SystemExit as stop:
        result = f"SystemExit {stop.code}"
    check(result, "SystemExit 2")


def test_method_names(check):
    """'Minimax dN' is MinimaxPlayer with depth N; RulePlayer and RandomPlayer have no depth."""
    check([depth_of(m) for m in ["Minimax d6", "RulePlayer", "RandomPlayer"]], [6, None, None])
    check([type(make_method(m, 1)).__name__ for m in ["Minimax d2", "RulePlayer", "RandomPlayer"]],
          ["MinimaxPlayer", "RulePlayer", "RandomPlayer"])
    check((make_method("Minimax d2").depth, player_type("Minimax d2")), (2, "MinimaxPlayer"))
    check(raised(lambda: make_method("Minimax")), "ValueError")


@pytest.mark.parametrize("fields, problems", [
    pytest.param({}, [], id="valid"),
    pytest.param({"board": [".......", ".......", ".......", "X......", ".......", "OO....X"]},
                 ["T1: a disc is floating (it has an empty cell below it)"], id="floating_disc"),
    pytest.param({"board": [".......", ".......", ".......", ".......", "X......", "XXX...O"]},
                 ["T1: wrong disc counts (X to move has 4 discs, the opponent has 1; the player to move must have "
                  "the same or one fewer)"], id="wrong_disc_counts"),
    pytest.param({"board": [".......", ".......", ".......", "O......", "OO.....", "XXXX..O"], "to_move": "O",
                  "correct_columns": [5]}, ["T1: the game is already over (someone already has four in a row)"],
                 id="already_won"),
    pytest.param({"category": "win_later"}, ["T1: unknown category 'win_later'"], id="unknown_category"),
    pytest.param({"board": ["X......", "O......", "X......", "O......", "XO.....", "XOO...."], "correct_columns": [1]},
                 ["T1: correct column 1 is not a legal move (legal: [2, 3, 4, 5, 6, 7])"], id="full_column"),
])
def test_puzzle_check(check, fields, problems):
    """validate_puzzle finds floating discs, wrong counts, finished games, unknown categories and illegal answers."""
    check(puzzles.validate_puzzle(puzzle_with(**fields)), problems)


def test_puzzle_with_a_missing_field_is_rejected(check):
    """A puzzle without an explanation is rejected."""
    puzzle = puzzle_with()
    del puzzle["explanation"]
    check(puzzles.validate_puzzle(puzzle), ["T1: missing field(s) explanation"])


def test_invalid_puzzles_are_skipped_with_a_message(check, tmp_path, capsys):
    """load_puzzles keeps the valid puzzles and prints why the others are skipped."""
    path = tmp_path / "puzzles.json"
    path.write_text(json.dumps([VALID_PUZZLE, puzzle_with(id="T2", category="nonsense")]), encoding="utf-8")
    valid, _ = puzzles.load_puzzles(path)
    check([p["id"] for p in valid], ["T1"])
    check("Skipped invalid puzzle - T2: unknown category 'nonsense'" in capsys.readouterr().out, True)


def test_puzzle_results_are_the_same_every_run(check):
    """With fixed seeds the puzzle results of RulePlayer and RandomPlayer are the same every run."""
    puzzle_list, _ = puzzles.load_puzzles(database.DATA_DIR / "puzzles.json", verbose=False)
    methods = ["RulePlayer", "RandomPlayer", "Minimax d2"]
    first = puzzles.solve_puzzles(puzzle_list[:6], methods, 20, 1000)
    check(puzzles.solve_puzzles(puzzle_list[:6], methods, 20, 1000) == first, True)
    check(len(first), 18)


def test_uci_sample_is_stratified_and_the_same_every_run(check):
    """600/300/100 positions give a sample of 60 win, 30 loss, 10 draw, independent of the input order."""
    positions = [(i, "win") for i in range(600)] + [(600 + i, "loss") for i in range(300)] + \
                [(900 + i, "draw") for i in range(100)]
    first = uci.stratified_sample(positions, 100, 42)
    outcomes = Counter(o for _, o in first)
    check((outcomes["win"], outcomes["loss"], outcomes["draw"], len(set(first))), (60, 30, 10, 100))
    check(uci.stratified_sample(list(reversed(positions)), 100, 42) == first, True)


def test_uci_sample_sums_to_the_size(check):
    """The rounding of the class shares still gives exactly the asked size."""
    rng = random.Random(1)
    positions = [(i, rng.choice(["win", "win", "loss", "draw"])) for i in range(1000)]
    check(len(uci.stratified_sample(positions, 333, 42)), 333)
    check(uci.stratified_sample([], 3000, 42), [])


def test_uci_prediction_uses_the_threshold(check):
    """Above +threshold is win, below -threshold is loss, otherwise draw."""
    check([uci.predict(s, 50) for s in [51, -51, 50, -50]], ["win", "loss", "draw", "draw"])


def test_uci_evaluation_rows(check):
    """Each Minimax method gets a metric row; the baseline too; RulePlayer is 'not applicable'."""
    boards = ["".join(o["board"]).translate(str.maketrans(".XO", "012")) for o in openings.load_openings()[:2]]
    metric_rows, matrix_rows, _ = uci.evaluate([(1, boards[0], "win"), (2, boards[1], "draw")],
                                               ["RulePlayer", "Minimax d2"], 50, verbose=False)
    check([r["model"] for r in metric_rows], ["Minimax d2", uci.BASELINE, "RulePlayer"])
    check((metric_rows[0]["positions"], metric_rows[2]["macro_f1"]), (2, NOT_APPLICABLE))
    check(len(matrix_rows), 6)


def test_tournament_schedule_is_fair(check):
    """Every pair plays every opening twice, once with each method as X; every method gets every opening 6 times."""
    opening_list = openings.load_openings()
    schedule = games.tournament_schedule(DEPTH_METHODS, opening_list, 50000)
    check((len(games.tournament_pairs(DEPTH_METHODS)), len(schedule)), (6, 600))
    swapped = all(sorted((e["player1"], e["player2"]) for e in schedule
                         if e["pair"] == (a, b) and e["opening_id"] == o["id"]) == sorted([(a, b), (b, a)])
                  for a, b in games.tournament_pairs(DEPTH_METHODS) for o in opening_list)
    check(swapped, True)
    check(all(Counter(e["opening_id"] for e in schedule if m in e["pair"]) == {o["id"]: 6 for o in opening_list}
              for m in DEPTH_METHODS), True)


def test_match_schedule_seeds_and_starters(check):
    """Each Minimax method plays each opponent with seeds base + i; it starts the first half."""
    schedule = games.match_schedule(["RulePlayer", "Minimax d2"], {"RandomPlayer": 10000, "RulePlayer": 20000}, 2)
    check([(e["player1"], e["player2"], e["seed"], e["starting_player"]) for e in schedule],
          [("Minimax d2", "RandomPlayer", 10000 + i, 1 if i < 2 else 2) for i in range(4)]
          + [("Minimax d2", "RulePlayer", 20000 + i, 1 if i < 2 else 2) for i in range(4)])


def test_scores_of_a_pair_add_up(check, tmp_path):
    """RulePlayer vs Minimax d2 on 50 openings: 100 games, and wins + losses + draws = points = 100."""
    conn = database.create_database(tmp_path / "pair.db")
    methods = ["RulePlayer", "Minimax d2"]
    illegal = games.play_and_save(conn, games.tournament_schedule(methods, openings.load_openings(), 50000), False)
    row = pair_results(games.load_tournament_games(conn, methods), games.tournament_pairs(methods), illegal)[0]
    conn.close()
    check((row["games"], row["a_wins"] + row["a_losses"] + row["draws"], row["a_score"] + row["b_score"]),
          (100, 100, 100))
    check(row["illegal_moves"], 0)


def test_rule_player_plays_the_same_way_every_run(check):
    """The same tournament entry gives exactly the same game twice."""
    entry = games.tournament_schedule(["RulePlayer", "Minimax d2"], openings.load_openings()[:1], 50000)[0]

    def moves():
        players = {1: make_method(entry["player1"], entry["seed"]), 2: make_method(entry["player2"], entry["seed"])}
        return [m["column"] for m in play_game(players, 1, entry["opening_moves"])[0].moves]

    check(moves(), moves())


def test_evaluation_never_changes_baseline_or_human_games(check, tmp_path):
    """Running the matches twice replaces only their own games; baseline and human games stay the same."""
    db_path = tmp_path / "all.db"
    generate_games(db_path=db_path, export_dir=None)
    save_one_human_game(db_path)
    conn = database.connect(db_path)
    before = games.protected_snapshot(conn)
    schedule = games.match_schedule(["Minimax d2"], {"RandomPlayer": 10000, "RulePlayer": 20000}, 1)
    games.play_and_save(conn, schedule, verbose=False)
    games.play_and_save(conn, schedule, verbose=False)
    check(games.protected_snapshot(conn) == before, True)
    check(source_counts(conn), {"baseline": 200, "human": 1, "eval": 4})
    conn.close()


def test_replay_finds_an_illegal_stored_move(check):
    """A seventh disc in one column by player 1 is found as an illegal move."""
    game = {"starting_player": 1, "moves": [{"player": 1 + i % 2, "column_played": 0} for i in range(7)]}
    check(replay_illegal_moves(game), 1)


def test_missing_playtest_file_and_no_human_games_give_no_data(check, tmp_path):
    """Without playtest.csv and without human games both parts of the summary say No data."""
    conn = database.create_database(tmp_path / "empty.db")
    rows, problems = playtest.read_playtest(tmp_path / "missing.csv")
    questionnaire, human = playtest.summarize_questionnaire(rows), playtest.summarize_human_games(conn)
    conn.close()
    check((questionnaire, human), (None, None))
    check([r["value"] for r in playtest.summary_rows(questionnaire, human)], [NO_DATA, NO_DATA])
    check(playtest.format_summary(questionnaire, human, problems).count(NO_DATA), 2)


def test_playtest_template_rows_without_answers_count_as_no_data(check):
    """The empty rows of the template are ignored."""
    rows, problems = playtest.read_playtest(database.DATA_DIR / "playtest_template.csv")
    check((rows, problems, playtest.summarize_questionnaire(rows)), ([], [], None))


def test_playtest_averages_and_invalid_rows(check, tmp_path):
    """Averages use the valid rows only; a name, too many wins and a score of 6 are skipped."""
    path = tmp_path / "playtest.csv"
    path.write_text(HEADER + "P1,4,1,5,4,5,nice\nP2,2,0,3,4,3,\nAnna,3,1,5,5,5,\nP3,2,3,5,5,5,\nP4,1,0,6,5,5,\n",
                    encoding="utf-8")
    rows, problems = playtest.read_playtest(path)
    summary = playtest.summarize_questionnaire(rows)
    check((summary["participants"], summary["average_clarity_score"], summary["average_fun_score"]), (2, 4.0, 4.0))
    check((summary["average_all_scores"], round(summary["human_win_rate_pct"], 4)), (4.0, round(100 / 6, 4)))
    check(len(problems), 3)


def test_kpis_without_results_are_no_data(check, tmp_path):
    """Without result files and without a test run every KPI is NO DATA."""
    check({r["status"] for r in final.build_kpis(None, tmp_path)}, {"NO DATA"})


def test_kpis_are_met_or_not_met_from_the_csv_files(check, tmp_path):
    """The KPI table compares the measured values with the targets."""
    (tmp_path / "baseline_eval").mkdir()
    (tmp_path / "depth_experiment").mkdir()
    pd.DataFrame([
        {"matchup": "Minimax d4 vs RandomPlayer", "method": "Minimax d4", "games": 200, "win_rate_pct": 100.0,
         "illegal_moves": 0},
        {"matchup": "Minimax d4 vs RulePlayer", "method": "Minimax d4", "games": 200, "win_rate_pct": 75.0,
         "illegal_moves": 0},
    ]).to_csv(tmp_path / "baseline_eval" / "match_results.csv", index=False)
    pd.DataFrame([{"method": f"Minimax d{d}", "median_ms": ms, "max_ms": 3 * ms} for d, ms in
                  [(2, 1.0), (4, 20.0), (6, 1500.0)]]).to_csv(tmp_path / "depth_experiment" / "move_times.csv",
                                                              index=False)
    tests = {"passed": 10, "failed": 0, "skipped": 1, "ok": True}
    status = {r["kpi"]: r["status"] for r in final.build_kpis(tests, tmp_path)}
    check([status["All unit tests pass"], status["Illegal AI moves"], status["Minimax d4 win rate vs RandomPlayer"],
           status["Minimax d4 win rate vs RulePlayer"]], ["MET", "MET", "MET", "NOT MET"])
    check([status[f"Median move time, {level} (depth {d})"] for level, d in [("easy", 2), ("medium", 4), ("hard", 6)]],
          ["MET", "MET", "NOT MET"])
    check((status["Slowest move, hard (depth 6)"], status["Player score (playtest average)"]), ("MET", "NO DATA"))


def test_graphs_are_skipped_when_there_is_no_data(check, tmp_path):
    """Without CSV files no graph is drawn and all 7 are listed as skipped."""
    saved, skipped = graphs.make_graphs(tmp_path)
    check((saved, len(skipped)), ([], 7))


def test_quick_run_writes_every_result_file(check, quick_run):
    """The quick config writes every table, the model log, the config copy and 7 graphs."""
    config, out_dir = quick_run
    names = ["match_results.csv", "tournament_pairs.csv", "tournament_crosstable.csv", "move_times.csv",
             "raw_games.csv", "puzzle_results.csv", "puzzle_summary.csv", "uci_metrics.csv", "uci_confusion_matrix.csv",
             "uci_errors.csv", "uci_sample_ids.csv", "playtest_summary.csv", "failure_cases.csv",
             "comparison_table.csv", "model_log.csv", "config_used.json"]
    check([name for name in names if not (out_dir / name).exists()], [])
    check(sorted(p.name for p in out_dir.glob("*.png")),
          sorted(["win_rates.png", "move_times.png", "tournament.png", "puzzles.png", "strength_vs_speed.png",
                  "uci_f1.png", "uci_confusion.png"]))
    check(json.loads((out_dir / "config_used.json").read_text(encoding="utf-8")), config)
    check(len(pd.read_csv(out_dir / "model_log.csv")), 3)


def test_quick_run_comparison_table_is_complete(check, quick_run):
    """One row per method in config order, no empty main values, UCI 'not applicable' for RulePlayer."""
    _, out_dir = quick_run
    table = pd.read_csv(out_dir / "comparison_table.csv", dtype=object)
    main = ["tournament_score_pct", "win_rate_vs_random_pct", "puzzle_solved_pct", "uci_macro_f1", "median_move_ms",
            "max_move_ms"]
    check(list(table["method"]), QUICK_METHODS)
    check(int(table[main].isna().sum().sum()), 0)
    check(table.loc[0, "uci_macro_f1"], NOT_APPLICABLE)


def test_quick_run_gives_every_method_the_same_test_cases(check, quick_run):
    """Every method gets the same puzzles, and the matches have no illegal moves."""
    _, out_dir = quick_run
    rows = pd.read_csv(out_dir / "puzzle_results.csv")
    ids = {m: tuple(rows[rows["method"] == m]["puzzle_id"]) for m in QUICK_METHODS}
    check((len(set(ids.values())), len(ids["RulePlayer"])), (1, 20))
    matches = pd.read_csv(out_dir / "match_results.csv")
    check((len(matches), int(matches["illegal_moves"].sum()), list(matches["games"])), (5, 0, [4, 4, 4, 4, 20]))


def test_quick_run_stores_its_games_and_keeps_the_demo_games(check, quick_run):
    """The demo database keeps its 20 baseline games and gets 16 match and 12 tournament games."""
    _, out_dir = quick_run
    conn = database.connect(out_dir / "demo.db")
    check(source_counts(conn), {"baseline": 20, "eval": 16, "experiment": 12})
    stored = [tuple(r) for r in conn.execute("SELECT method1, depth1, method2, depth2 FROM experiment_games")]
    conn.close()
    check(("Minimax d4", 4, "Minimax d2", 2) in stored, True)


def test_quick_run_failure_cases_have_a_known_reason(check, quick_run):
    """Every loss or draw of a Minimax method gets one of the known explanations."""
    _, out_dir = quick_run
    reasons = set(pd.read_csv(out_dir / "failure_cases.csv", dtype=object)["reason"].dropna())
    check(reasons <= {BEYOND_HORIZON, DRAW, LOST_AT_FIRST_MOVE, decided_earlier(4)}, True)


def test_running_only_the_graphs_again_keeps_the_tables(check, quick_run):
    """--only graphs redraws the graphs from the saved CSV files without playing games again."""
    config, out_dir = quick_run
    before = (out_dir / "comparison_table.csv").read_text(encoding="utf-8")
    run.run(apply_overrides(config, only=["graphs"]), verbose=False)
    check((out_dir / "comparison_table.csv").read_text(encoding="utf-8"), before)
