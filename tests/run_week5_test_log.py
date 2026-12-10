"""Run the important Week 5 test cases and write tests/Week5_Test_Log.csv.

    python -m tests.run_week5_test_log

Each case really runs the project code. actual_result is the value the code
produced, and status is PASS only if it equals expected_result.
A case that crashes is logged as FAIL with the error message.
All databases are temporary; the real data/connect_four.db is never touched.
"""

import contextlib
import csv
import io
import json
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))  # so this file also works as: python tests/run_week5_test_log.py

import pandas as pd  # noqa: E402

from src.connect_four import database, run_matches  # noqa: E402
from src.connect_four.ai import MinimaxPlayer  # noqa: E402
from src.connect_four.evaluation import eval_matches, puzzles  # noqa: E402
from src.connect_four.experiment import failures, game_metrics, games, openings, positions, run_week5  # noqa: E402
from src.connect_four.experiment.methods import METHODS  # noqa: E402
from src.connect_four.game import Game, save_game  # noqa: E402
from src.connect_four.generate_games import generate_games  # noqa: E402
from src.connect_four.players import RandomPlayer  # noqa: E402

LOG_PATH = PROJECT_ROOT / "tests" / "Week5_Test_Log.csv"
COLUMNS = ["test_id", "category", "description", "input", "expected_result",
           "actual_result", "status", "date"]
TEMP_DIR = Path(tempfile.mkdtemp(prefix="c4_week5_log_"))
SMALL_RUN = {}


def small_run():
    """A small version of the whole experiment on a database with every earlier kind of game (run once)."""
    if not SMALL_RUN:
        db_path, out_dir = TEMP_DIR / "experiment.db", TEMP_DIR / "results"
        generate_games(db_path=db_path, export_dir=None)
        game, opponent = Game(), RandomPlayer(seed=5)
        while not game.is_over:
            column = (next(c for c in range(7) if game.board[0][c] == 0) if game.current_player == 1
                      else opponent.choose_move(game.board, 2))
            game.play(column + 1)
        save_game(game, "Human", "RandomPlayer", 5, db_path=db_path)
        run_matches.run_all(games_per_starter=1, db_path=db_path, csv_path=None)
        eval_matches.play_eval_games(db_path, games_per_starter=1)
        df = pd.read_csv(database.EXPORT_DIR / "uci_positions.csv", dtype={"board_string": str})
        df = df.sort_values("position_id")
        conn = database.create_database(db_path)
        database.insert_uci_positions(conn, list(zip(df["board_string"], df["outcome"])))
        conn.close()
        before = run_week5.earlier_games(db_path)
        with contextlib.redirect_stdout(io.StringIO()):  # hide the progress lines
            result = run_week5.run(db_path, out_dir, n_openings=1, games_per_starter=1, uci_size=3)
        SMALL_RUN.update(db_path=db_path, out_dir=out_dir, before=before, result=result)
    return SMALL_RUN


# ----------------------------------------------------------------- TEST DATA
def case_openings_valid():
    o = openings.load_openings()
    lengths = sorted({len(x["moves"]) for x in o})
    unique = len({tuple(x["board"]) for x in o})
    return f"openings={len(o)}, unique_boards={unique}, moves={lengths}, problems={len(openings.opening_problems(o))}"


def case_openings_repeatable():
    made, rejected = openings.generate_openings()
    return f"same_as_file={made == openings.load_openings()}, rejected={rejected}"


def case_bad_openings_rejected():
    good = {"id": 1, "moves": [4, 4, 3, 3], "board": openings.board_rows(openings.play_opening([4, 4, 3, 3]))}
    problems = openings.opening_problems([good, {**good, "id": 2}, {**good, "id": 3, "moves": [4, 4, 3]}])
    return "; ".join(problems)


def case_same_openings():
    o = openings.load_openings()
    schedule = games.tournament_schedule(o)
    same = all(Counter(e["opening_id"] for e in schedule if m in (e["player1"], e["player2"]))
               == {x["id"]: 6 for x in o} for m in METHODS)
    return f"games={len(schedule)}, every_method_every_opening_6_times={same}"


def case_same_puzzles():
    rows = small_run()["result"]["puzzle_rows"]
    ids = {m: tuple(r["puzzle_id"] for r in rows if r["method"] == m) for m in METHODS}
    return f"methods={len(ids)}, puzzles_each={len(ids['RulePlayer'])}, same={len(set(ids.values())) == 1}"


def case_same_uci_ids():
    sample = positions.load_uci_sample()
    week4 = list(pd.read_csv(PROJECT_ROOT / "results" / "week4" / "uci_sample_ids.csv")["position_id"])
    return f"ids={len(sample)}, unique={len(set(sample))}, same_as_week4={[p for p, _ in sample] == week4}"


# ----------------------------------------------------------------- TOURNAMENT
def case_swap():
    schedule = games.tournament_schedule(openings.load_openings())
    swapped = all(sorted((e["player1"], e["player2"]) for e in schedule
                         if {e["player1"], e["player2"]} == {a, b} and e["opening_id"] == i) == sorted([(a, b), (b, a)])
                  for a, b in games.PAIRS for i in range(1, 51))
    return f"pairs={len(games.PAIRS)}, each_opening_played_both_ways={swapped}"


def case_pair_adds_up():
    db_path = TEMP_DIR / "pair.db"
    pair = [("RulePlayer", "Minimax d2")]
    games.play_and_save(games.tournament_schedule(openings.load_openings(), pair), db_path, verbose=False)
    conn = database.connect(db_path)
    r = game_metrics.pair_results(games.load_games(conn, "tournament"), pair)[0]
    conn.close()
    return (f"games={r['games']}, wins+losses+draws={r['a_wins'] + r['a_losses'] + r['draws']}, "
            f"score_a+score_b={r['a_score'] + r['b_score']:g}")


# ----------------------------------------------------------------- RESULTS
def case_comparison_table():
    table = pd.read_csv(small_run()["out_dir"] / "comparison_table.csv")
    main = ["tournament_score_pct", "win_rate_vs_random_pct", "puzzle_solved_pct", "uci_macro_f1",
            "median_move_ms", "max_move_ms"]
    return f"rows={len(table)}, methods={list(table['method'])}, empty_main_values={int(table[main].isna().sum().sum())}"


def case_winning_move():
    by_id = {p["id"]: p for p in json.loads(puzzles.PUZZLES_PATH.read_text(encoding="utf-8"))}
    parts = []
    for puzzle_id in ["P01", "P02", "P03", "P07", "P08", "P09"]:
        p = by_id[puzzle_id]
        board, player = puzzles.parse_board(p["board"]), puzzles.PLAYER_NUMBERS[p["to_move"]]
        parts.append(f"{puzzle_id}: d4={MinimaxPlayer(4).choose_move(board, player) + 1} "
                     f"d6={MinimaxPlayer(6).choose_move(board, player) + 1}")
    return ", ".join(parts)


def case_forced_win():
    board = openings.play_opening([1, 1, 2, 2, 3, 3])
    return f"win_now={failures.forced_win_plies(board, 1)}, empty_board={failures.forced_win_plies(openings.play_opening([]), 1)}"


# ----------------------------------------------------------------- DATABASE
def case_earlier_unchanged():
    run = small_run()
    conn = database.connect(run["db_path"])
    counts = dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
    conn.close()
    return (f"unchanged={run_week5.earlier_games(run['db_path']) == run['before']}, "
            f"baseline={counts['baseline']}, match={counts['match']}, eval={counts['eval']}, "
            f"human={counts['human']}, experiment={counts['experiment']}")


def case_week4_upgrade():
    db_path = TEMP_DIR / "week4.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(database.SCHEMA_PATH.read_text(encoding="utf-8").replace(
        database.SOURCE_CHECK, database.WEEK4_SOURCE_CHECK))
    conn.execute("INSERT INTO games VALUES (1001, 'MinimaxPlayer', 'RandomPlayer', 1, 1, 7, 10000, 'x', 'eval', 4)")
    conn.commit()
    conn.close()
    conn = database.connect(db_path)
    conn.execute("INSERT INTO games VALUES (1002, 'a', 'b', 1, 0, 0, 1, 'x', 'experiment', 4)")
    rows = [tuple(r) for r in conn.execute("SELECT game_id, source FROM games ORDER BY game_id")]
    conn.close()
    return str(rows)


# (test_id, category, description, input, expected_result, function)
CASES = [
    ("T01", "Test-data", "Every opening is valid, unique and has 4 moves", "data/week5_openings.json",
     "openings=50, unique_boards=50, moves=[4], problems=0", case_openings_valid),
    ("T02", "Test-data", "Openings are made again the same from the fixed seed", "generate_openings(seed 2025)",
     "same_as_file=True, rejected={'duplicate': 2, 'three in a row': 0}", case_openings_repeatable),
    ("T03", "Test-data", "Duplicate and too short openings are rejected", "same board twice, opening with 3 moves",
     "opening 2: duplicate of an earlier opening; opening 3: must have 4 moves", case_bad_openings_rejected),
    ("T04", "Test-data", "Every method gets exactly the same openings", "tournament schedule, 4 methods",
     "games=600, every_method_every_opening_6_times=True", case_same_openings),
    ("T05", "Test-data", "Every method gets exactly the same puzzles", "data/puzzles.json, 4 methods",
     "methods=4, puzzles_each=20, same=True", case_same_puzzles),
    ("T06", "Test-data", "UCI positions are the same 3,000 ids as Week 4", "results/week4/uci_sample_ids.csv",
     "ids=3000, unique=3000, same_as_week4=True", case_same_uci_ids),
    ("R01", "Tournament", "Every pair plays every opening once with each method moving next", "6 pairs x 50 openings",
     "pairs=6, each_opening_played_both_ways=True", case_swap),
    ("R02", "Tournament", "The scores of a pair add up to 100 games", "RulePlayer vs Minimax d2, 50 openings x 2",
     "games=100, wins+losses+draws=100, score_a+score_b=100", case_pair_adds_up),
    ("C01", "Results", "Comparison table has one row per method and no empty main values", "small experiment run",
     "rows=4, methods=['RulePlayer', 'Minimax d2', 'Minimax d4', 'Minimax d6'], empty_main_values=0",
     case_comparison_table),
    ("C02", "Results", "Depth 4 and depth 6 choose a winning move when there is one", "puzzles P01-P03, P07-P09",
     "P01: d4=4 d6=4, P02: d4=6 d6=6, P03: d4=4 d6=4, P07: d4=4 d6=4, P08: d4=2 d6=2, P09: d4=6 d6=6",
     case_winning_move),
    ("C03", "Results", "Failure analysis finds a win in one ply and nothing on an empty board",
     "X three in a row on the bottom; empty board", "win_now=1, empty_board=None", case_forced_win),
    ("D01", "Data-integrity", "Earlier results (baseline, match, eval, human games) are unchanged",
     "temp DB with 200 baseline, 4 match, 4 eval, 1 human game; small experiment",
     "unchanged=True, baseline=200, match=4, eval=4, human=1, experiment=18", case_earlier_unchanged),
    ("D02", "Data-integrity", "A Week 4 database is upgraded and accepts experiment games",
     "games table with the Week 4 CHECK rule and 1 eval game", "[(1001, 'eval'), (1002, 'experiment')]",
     case_week4_upgrade),
]


def run_cases():
    rows = []
    today = date.today().isoformat()
    for test_id, category, description, test_input, expected, function in CASES:
        try:
            actual = str(function())
        except Exception as error:  # a crash is a FAIL, not hidden
            actual = f"ERROR: {type(error).__name__}: {error}"
        status = "PASS" if actual == expected else "FAIL"
        rows.append({"test_id": test_id, "category": category, "description": description,
                     "input": test_input, "expected_result": expected, "actual_result": actual,
                     "status": status, "date": today})
    return rows


def main():
    try:
        rows = run_cases()
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    with open(LOG_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(f"{row['test_id']}  {row['status']}  {row['description']}  ->  {row['actual_result']}")
    passed = sum(row["status"] == "PASS" for row in rows)
    print(f"\n{passed}/{len(rows)} passed. Log written to {LOG_PATH}")


if __name__ == "__main__":
    main()
