"""Run the important web app test cases and write tests/Week5_Web_Test_Log.csv.

    python -m tests.run_week5_web_test_log

Each case really calls the API with Flask's test client. actual_result is what the
API returned, and status is PASS only if it equals expected_result.
A case that crashes is logged as FAIL with the error message.
All databases are temporary; the real data/connect_four.db is never touched.
"""

import csv
import random
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))  # so this file also works as: python tests/run_week5_web_test_log.py

from src.connect_four import database  # noqa: E402
from src.connect_four.web import app as web  # noqa: E402

LOG_PATH = PROJECT_ROOT / "tests" / "Week5_Web_Test_Log.csv"
COLUMNS = ["test_id", "category", "description", "input", "expected_result",
           "actual_result", "status", "date"]
TEMP_DIR = Path(tempfile.mkdtemp(prefix="c4_web_log_"))
WEB_DIR = PROJECT_ROOT / "src" / "connect_four" / "web"


def make_client(name):
    app = web.create_app(TEMP_DIR / f"{name}.db")
    return app, app.test_client()


def new_game(client, difficulty="easy", starter="you"):
    return client.post("/api/new-game", json={"difficulty": difficulty, "starter": starter}).get_json()


def discs(board):
    return sum(cell != 0 for row in board for cell in row)


def answer(response):
    return f"{response.status_code}: {response.get_json().get('error', 'ok')}"


def move(client, game_id, column):
    return client.post("/api/move", json={"game_id": game_id, "column": column})


def play_full_game(client, game, rng):
    """Random legal human moves until the end. Returns a list of (board before, response data)."""
    responses, board = [], game["board"]
    while True:
        column = rng.choice([c for c in range(7) if board[0][c] == 0]) + 1
        data = move(client, game["game_id"], column).get_json()
        responses.append((board, data))
        board = data["board"]
        if data["status"] != "playing":
            return responses


# ----------------------------------------------------------------- CASES
def case_difficulties():
    _, client = make_client("levels")
    games = {d: new_game(client, d) for d in ["easy", "medium", "hard"]}
    depths = ", ".join(f"{d}={g['depth']}" for d, g in games.items())
    return f"{depths}, empty_boards={all(discs(g['board']) == 0 for g in games.values())}"


def case_computer_starts():
    _, client = make_client("starts")
    data = new_game(client, "medium", "computer")
    return f"discs={discs(data['board'])}, ai_disc_on_bottom_row={data['board'][5][data['ai_column'] - 1] == 2}"


def case_valid_move():
    _, client = make_client("valid")
    game = new_game(client)
    data = move(client, game["game_id"], 4).get_json()
    return f"discs_before={discs(game['board'])}, discs_after={discs(data['board'])}, status={data['status']}"


def case_column(column):
    _, client = make_client("column")
    return answer(move(client, new_game(client)["game_id"], column))


def case_full_column():
    app, client = make_client("full")
    game_id = new_game(client)["game_id"]
    for _ in range(6):
        app.config["GAMES"][game_id]["game"].play(1)
    return answer(move(client, game_id, 1))


def case_game_over():
    app, client = make_client("over")
    game_id = new_game(client)["game_id"]
    for column in [1, 2, 1, 2, 1, 2, 1]:
        app.config["GAMES"][game_id]["game"].play(column)
    return answer(move(client, game_id, 3))


def case_unknown_game():
    _, client = make_client("unknown")
    return answer(move(client, "not-a-game", 1))


def case_bad_difficulty():
    _, client = make_client("difficulty")
    return answer(client.post("/api/new-game", json={"difficulty": "expert"}))


def case_busy():
    app, client = make_client("busy")
    game_id = new_game(client)["game_id"]
    lock = app.config["GAMES"][game_id]["lock"]
    lock.acquire()
    try:
        return answer(move(client, game_id, 4))
    finally:
        lock.release()


def case_ai_legal():
    _, client = make_client("legal")
    rng, illegal, games = random.Random(7), 0, 0
    for difficulty, starter in [("easy", "you"), ("easy", "computer"), ("medium", "you")] * 3:
        games += 1
        for before, data in play_full_game(client, new_game(client, difficulty, starter), rng):
            if data["ai_column"] is None:
                continue
            ok = (1 <= data["ai_column"] <= 7 and data["board"][data["ai_row"]][data["ai_column"] - 1] == 2
                  and discs(data["board"]) == discs(before) + 2)
            illegal += not ok
    return f"games={games}, illegal_ai_columns={illegal}"


def case_saved():
    db_path = TEMP_DIR / "saved.db"
    client = web.create_app(db_path).test_client()
    final = play_full_game(client, new_game(client, "medium"), random.Random(1))[-1][1]
    conn = database.connect(db_path)
    rows = database.get_games(conn, "human")
    row = rows[0]
    moves = database.get_moves(conn, row["game_id"])
    conn.close()
    return (f"saved_games={len(rows)}, source={row['source']}, player2={row['player2_type']}, "
            f"ai_depth={row['ai_depth']}, moves_match={row['num_moves'] == discs(final['board']) == len(moves)}")


def case_offline_page():
    client = web.create_app(TEMP_DIR / "page.db").test_client()
    codes = [client.get(path).status_code for path in
             ["/", "/static/style.css", "/static/app.js", "/static/fonts/Fredoka.ttf", "/static/fonts/Nunito.ttf"]]
    files = [WEB_DIR / "static" / "style.css", WEB_DIR / "static" / "app.js", WEB_DIR / "templates" / "index.html"]
    links = sum(f.read_text(encoding="utf-8").count("http") for f in files)
    return f"status_codes={codes}, outside_links={links}"


# (test_id, category, description, input, expected_result, function)
CASES = [
    ("W01", "New game", "New game for each difficulty uses the right depth", "easy, medium, hard; you start",
     "easy=2, medium=4, hard=6, empty_boards=True", case_difficulties),
    ("W02", "New game", "When the computer starts it plays the first disc", "medium, computer starts",
     "discs=1, ai_disc_on_bottom_row=True", case_computer_starts),
    ("W03", "Move", "A valid move returns a board with 2 more discs", "column 4 on an empty board",
     "discs_before=0, discs_after=2, status=playing", case_valid_move),
    ("W04", "Invalid input", "Column outside the board", "column 9",
     "400: Column 9 is outside the board. Please choose a column from 1 to 7.", lambda: case_column(9)),
    ("W05", "Invalid input", "Column that is not a number", "column 'abc'",
     "400: 'abc' is not a number. Please enter a number from 1 to 7.", lambda: case_column("abc")),
    ("W06", "Invalid input", "Full column", "column 1 with 6 discs",
     "400: Column 1 is full. Please choose another column.", case_full_column),
    ("W07", "Invalid input", "Move after the game is over", "human already has four in column 1",
     "400: The game is already over.", case_game_over),
    ("W08", "Invalid input", "Unknown game id", "game_id 'not-a-game'",
     "400: Unknown game. Please start a new game.", case_unknown_game),
    ("W09", "Invalid input", "Unknown difficulty", "difficulty 'expert'",
     "400: Please choose a difficulty: easy, medium or hard.", case_bad_difficulty),
    ("W10", "Invalid input", "Second move while the computer is still thinking", "move while the game is locked",
     "400: Please wait, the computer is still thinking.", case_busy),
    ("W11", "AI", "The AI never returns an illegal column", "9 full games, random human moves (seed 7)",
     "games=9, illegal_ai_columns=0", case_ai_legal),
    ("W12", "Database", "A finished game is saved like the Pygame version", "1 full game on medium",
     "saved_games=1, source=human, player2=MinimaxPlayer, ai_depth=4, moves_match=True", case_saved),
    ("W13", "Page", "Page, CSS, JavaScript and fonts are served locally (works offline)", "GET /, /static/...",
     "status_codes=[200, 200, 200, 200, 200], outside_links=0", case_offline_page),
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
