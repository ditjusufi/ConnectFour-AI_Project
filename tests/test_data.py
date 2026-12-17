"""The data: the 200 baseline games, the UCI cleaning, setup, the data files, the demo data and replay.

Every test uses temporary databases. Tests that need the full UCI file (data/raw/connect-4.data,
made by python -m src.connect_four.setup) are skipped when it is missing.
"""

import json
import shutil
import zipfile

import pandas as pd
import pytest

from src.connect_four import database, demo, setup, uci_preprocess
from src.connect_four.board import board_from_rows, board_to_rows, check_winner, create_board, drop_piece, legal_moves
from src.connect_four.evaluation import openings, puzzles
from src.connect_four.evaluation.uci import stratified_sample
from src.connect_four.generate_games import generate_games
from src.connect_four.players import winning_columns
from src.connect_four.replay import replay_game
from tests.helpers import source_counts

RAW_FILE = database.RAW_DIR / "connect-4.data"
needs_raw_file = pytest.mark.skipif(not RAW_FILE.exists(),
                                    reason="data/raw/connect-4.data is missing: run python -m src.connect_four.setup")
OFFLINE_URL = "http://127.0.0.1:9/connect+4.zip"


@pytest.fixture(scope="module")
def generated_db(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("games") / "games.db"
    generate_games(db_path=db_path, export_dir=None)
    return db_path


@pytest.fixture(scope="module")
def setup_twice(tmp_path_factory):
    """setup() run twice on a copy of the raw file; returns (second summary, database, output)."""
    if not RAW_FILE.exists():
        pytest.skip("data/raw/connect-4.data is missing: run python -m src.connect_four.setup")
    folder = tmp_path_factory.mktemp("setup")
    raw_dir = folder / "raw"
    raw_dir.mkdir()
    shutil.copy(RAW_FILE, raw_dir / setup.DATA_NAME)
    first = setup.setup(raw_dir, folder / "c4.db", export_dir=None, url=OFFLINE_URL)
    second = setup.setup(raw_dir, folder / "c4.db", export_dir=None, url=OFFLINE_URL)
    return first, second, folder / "c4.db"


@pytest.fixture(scope="module")
def demo_db(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("demo") / "demo.db"
    demo.build_demo_database(db_path).close()
    return db_path


def test_generating_twice_gives_the_same_200_games(check, tmp_path):
    """generate_games run twice gives exactly the same 200 games, not 400."""
    db_path = tmp_path / "twice.db"
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    first = [tuple(row) for row in conn.execute("SELECT * FROM moves")]
    conn.close()
    generate_games(db_path=db_path, export_dir=None)
    conn = database.connect(db_path)
    check(database.count_rows(conn, "games"), 200)
    check([tuple(row) for row in conn.execute("SELECT * FROM moves")] == first, True)
    conn.close()


def test_generating_again_keeps_uci_positions_and_other_games(check, tmp_path):
    """generate_games only replaces the baseline games: UCI rows and other games stay."""
    db_path = tmp_path / "keep.db"
    conn = database.create_database(db_path)
    database.insert_uci_positions(conn, [("0" * 41 + "1", "win"), ("0" * 41 + "2", "loss")])
    database.insert_game(conn, "Human", "MinimaxPlayer", 1, 2, 7, 0, game_id=1001, source="human", ai_depth=4)
    conn.commit()
    conn.close()
    generate_games(db_path=db_path, export_dir=tmp_path)
    generate_games(db_path=db_path, export_dir=tmp_path)
    conn = database.connect(db_path)
    check((database.count_rows(conn, "uci_positions"), source_counts(conn)), (2, {"baseline": 200, "human": 1}))
    conn.close()
    check(len(pd.read_csv(tmp_path / "games.csv")), 200)


def test_dataset_has_100_games_per_starting_player(check, generated_db):
    """Games 1-100 RulePlayer starts, games 101-200 RandomPlayer starts."""
    conn = database.connect(generated_db)
    counts = dict(conn.execute("SELECT starting_player, COUNT(*) FROM games GROUP BY starting_player").fetchall())
    conn.close()
    check(counts, {1: 100, 2: 100})


def test_every_game_replays_to_its_stored_result(check, generated_db):
    """Every stored game replays move by move: alternating players, stored rows, winner and length match."""
    conn = database.connect(generated_db)
    problems = 0
    for game in database.get_games(conn):
        moves = database.get_moves(conn, game["game_id"])
        board, ok = create_board(), moves[0]["player"] == game["starting_player"] and game["num_moves"] == len(moves)
        for i, move in enumerate(moves):
            ok &= move["move_number"] == i + 1 and (i == 0 or move["player"] != moves[i - 1]["player"])
            ok &= drop_piece(board, move["column_played"], move["player"]) == move["row_landed"]
            ok &= i == len(moves) - 1 or check_winner(board) == 0
        problems += not (ok and check_winner(board) == game["winner"])
    conn.close()
    check(problems, 0)


def test_export_writes_every_row(check, generated_db, tmp_path):
    """export_table_to_csv writes all 200 games."""
    conn = database.connect(generated_db)
    check(database.export_table_to_csv(conn, "games", tmp_path / "games.csv"), 200)
    conn.close()
    check(len(pd.read_csv(tmp_path / "games.csv")), 200)


def test_uci_cells_are_mapped_with_the_bottom_row_last(check):
    """UCI a1 is the bottom-left cell (board[5][0]), a6 the top-left, g1 the bottom-right."""
    cells = ["b"] * 42
    cells[0], cells[5], cells[36] = "x", "o", "o"
    df = uci_preprocess.map_cells(pd.DataFrame([cells + ["win"]], columns=uci_preprocess.ALL_COLUMN_NAMES))
    board = uci_preprocess.uci_row_to_board(list(df.iloc[0][uci_preprocess.CELL_NAMES]))
    check((board[5][0], board[0][0], board[5][6], sum(c != 0 for row in board for c in row)), (1, 2, 2, 3))


def test_missing_value_check_finds_a_missing_cell(check):
    """count_missing_values counts an empty cell."""
    df = pd.DataFrame([["b"] * 42 + ["win"]], columns=uci_preprocess.ALL_COLUMN_NAMES)
    df.iloc[0, 3] = None
    check(uci_preprocess.count_missing_values(df), (1, 0))


def test_setup_without_internet_explains_the_manual_download(check, tmp_path, capsys):
    """Without internet setup stops with instructions to place the file by hand."""
    check(setup.setup(tmp_path / "raw", tmp_path / "c4.db", export_dir=None, url=OFFLINE_URL), None)
    out = capsys.readouterr().out
    check(["The download failed" in out, setup.UCI_PAGE in out, str(tmp_path / "raw" / setup.ZIP_NAME) in out],
          [True, True, True])
    check((tmp_path / "c4.db").exists(), False)


def test_setup_refuses_a_file_with_the_wrong_hash(check, tmp_path, capsys):
    """A zip placed by hand with a changed connect-4.data fails the SHA-256 check."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    with zipfile.ZipFile(raw_dir / setup.ZIP_NAME, "w") as archive:
        archive.writestr(setup.DATA_NAME, "b,b,b\n")
    check(setup.get_raw_file(raw_dir, OFFLINE_URL), False)
    check("is not the original UCI file" in capsys.readouterr().out, True)


@needs_raw_file
def test_setup_uses_a_zip_placed_by_hand(check, tmp_path):
    """A zip placed in data/raw by hand is decompressed and accepted when its hash is right."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    with zipfile.ZipFile(raw_dir / setup.ZIP_NAME, "w") as archive:
        archive.write(RAW_FILE, setup.DATA_NAME)
    check(setup.get_raw_file(raw_dir, OFFLINE_URL), True)
    check(setup.sha256_of(raw_dir / setup.DATA_NAME), setup.RAW_SHA256)


def test_setup_twice_is_safe(check, setup_twice):
    """Running setup twice gives the same database: 200 baseline games and the same UCI rows."""
    first, second, db_path = setup_twice
    conn = database.connect(db_path)
    check((source_counts(conn), database.count_rows(conn, "uci_positions")), ({"baseline": 200}, first["rows_saved"]))
    conn.close()
    check(second["rows_saved"], first["rows_saved"])


def test_uci_cleaning_numbers(check, setup_twice):
    """The UCI file has no missing values, every board has gravity and 4 discs each, no duplicates remain."""
    _, summary, db_path = setup_twice
    conn = database.connect(db_path)
    total, distinct = conn.execute("SELECT COUNT(*), COUNT(DISTINCT board_string) FROM uci_positions").fetchone()
    conn.close()
    check((summary["missing_values"], summary["unexpected_values"]), (0, 0))
    check((summary["boards_with_floating_discs"], summary["boards_not_4_and_4"]), (0, 0))
    check((total, distinct), (summary["rows_after_cleaning"], summary["rows_after_cleaning"]))
    check(total, summary["rows_loaded"] - summary["duplicate_rows_removed"] - summary["conflicting_rows_removed"])


def test_uci_sample_file_is_the_stratified_sample_of_seed_42(check, setup_twice):
    """data/uci_sample_ids.csv holds 3,000 unique ids: the stratified sample (seed 42) of a fresh setup."""
    _, _, db_path = setup_twice
    conn = database.connect(db_path)
    positions = [tuple(row) for row in conn.execute("SELECT position_id, outcome FROM uci_positions")]
    conn.close()
    sample = pd.read_csv(database.DATA_DIR / "uci_sample_ids.csv")
    check((len(sample), sample["position_id"].nunique()), (3000, 3000))
    check(list(sample.itertuples(index=False, name=None)), stratified_sample(positions, 3000, 42))


def test_every_puzzle_in_the_file_is_valid(check):
    """data/puzzles.json: 20 valid puzzles with unique ids that cover every category."""
    data = json.loads((database.DATA_DIR / "puzzles.json").read_text(encoding="utf-8"))
    check((len(data), len({p["id"] for p in data})), (20, 20))
    check([p["id"] for p in data if puzzles.validate_puzzle(p)], [])
    check({p["category"] for p in data}, set(puzzles.CATEGORIES))


def test_win_and_block_puzzles_have_the_right_answer(check):
    """Win puzzles list exactly the winning columns; block puzzles exactly the opponent's winning columns."""
    wrong = []
    for p in json.loads((database.DATA_DIR / "puzzles.json").read_text(encoding="utf-8")):
        board, me = board_from_rows(p["board"]), puzzles.PLAYER_NUMBERS[p["to_move"]]
        mine = [c + 1 for c in winning_columns(board, me)]
        theirs = [c + 1 for c in winning_columns(board, 3 - me)]
        if p["category"] in ("win_now", "win_before_block") and p["correct_columns"] != mine:
            wrong.append(p["id"])
        if p["category"] == "block_now" and (mine or p["correct_columns"] != theirs):
            wrong.append(p["id"])
        if p["category"] == "win_before_block" and not theirs:
            wrong.append(p["id"])
        if any(c - 1 not in legal_moves(board) for c in p["correct_columns"]):
            wrong.append(p["id"])
    check(wrong, [])


def test_openings_file_is_valid_and_made_again_from_the_seed(check):
    """data/openings.json: 50 unique valid openings of 4 moves, the same as generated from seed 2025."""
    opening_list = openings.load_openings()
    check((len(opening_list), {len(o["moves"]) for o in opening_list}), (50, {4}))
    check((len({tuple(o["board"]) for o in opening_list}), openings.opening_problems(opening_list)), (50, []))
    made, rejected = openings.generate_openings()
    check((made == opening_list, rejected), (True, {"duplicate": 2, "three in a row": 0}))


def test_bad_openings_are_rejected(check):
    """The opening check finds a duplicate, a wrong length and a playable three in a row."""
    good = {"id": 1, "moves": [4, 4, 3, 3], "board": board_to_rows(openings.play_opening([4, 4, 3, 3]))}
    check(openings.opening_problems([good, {**good, "id": 2}, {**good, "id": 3, "moves": [4, 4, 3]}]),
          ["opening 2: duplicate of an earlier opening", "opening 3: must have 4 moves"])
    check(openings.has_open_three(openings.play_opening([1, 1, 2, 2, 3, 3])), True)


def test_demo_data_matches_its_description(check):
    """data/demo: 20 baseline games (ids 1-10 and 101-110) with all moves, and 100 UCI positions."""
    games = pd.read_csv(demo.DEMO_DIR / "games.csv")
    moves = pd.read_csv(demo.DEMO_DIR / "moves.csv")
    uci = pd.read_csv(demo.DEMO_DIR / "uci_positions.csv")
    check((list(games["game_id"]), set(games["source"])), (demo.DEMO_GAME_IDS, {"baseline"}))
    check(len(moves), int(games["num_moves"].sum()))
    check((len(uci), uci["position_id"].nunique()), (100, 100))
    check((demo.DEMO_DIR / "README.md").exists(), True)


def test_demo_database_games_replay_correctly(check, demo_db, capsys):
    """Every game of the demo database replays to its stored result with the replay tool."""
    check([replay_game(game_id, demo_db) for game_id in demo.DEMO_GAME_IDS], [True] * 20)
    check(capsys.readouterr().out.count("the replay matches the database"), 20)


def test_replay_finds_a_changed_move(check, demo_db, tmp_path, capsys):
    """If a stored row is changed, the replay reports the difference."""
    db_path = tmp_path / "changed.db"
    shutil.copy(demo_db, db_path)
    conn = database.connect(db_path)
    conn.execute("UPDATE moves SET row_landed = 0 WHERE game_id = 1 AND move_number = 1")
    conn.commit()
    conn.close()
    check(replay_game(1, db_path), False)
    check("move 1 landed on row 5, database says 0" in capsys.readouterr().out, True)
    check(replay_game(999, db_path), False)
