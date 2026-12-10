"""Tests for the web app API (Flask test client). Every test uses a temporary database."""

import random
import re

import pytest

from src.connect_four import database
from src.connect_four.web import app as web

STATIC = database.PROJECT_ROOT / "src" / "connect_four" / "web" / "static"
TEMPLATES = database.PROJECT_ROOT / "src" / "connect_four" / "web" / "templates"


@pytest.fixture
def setup(tmp_path):
    db_path = tmp_path / "web.db"
    app = web.create_app(db_path)
    return app, app.test_client(), db_path


def new_game(client, difficulty="easy", starter="you"):
    response = client.post("/api/new-game", json={"difficulty": difficulty, "starter": starter})
    assert response.status_code == 200
    return response.get_json()


def discs(board):
    return sum(cell != 0 for row in board for cell in row)


def stored_game(app, game_id):
    return app.config["GAMES"][game_id]["game"]


def play_full_game(client, game, rng):
    """Play random legal columns until the game ends. Returns a list of (board before, response)."""
    responses, board = [], game["board"]
    while True:
        column = rng.choice([c for c in range(7) if board[0][c] == 0]) + 1
        response = client.post("/api/move", json={"game_id": game["game_id"], "column": column})
        assert response.status_code == 200
        data = response.get_json()
        responses.append((board, data))
        board = data["board"]
        if data["status"] != "playing":
            return responses


# ----------------------------------------------------------------- NEW GAME
@pytest.mark.parametrize("difficulty, depth", [("easy", 2), ("medium", 4), ("hard", 6)])
def test_new_game_for_each_difficulty(setup, difficulty, depth):
    _, client, _ = setup
    data = new_game(client, difficulty)
    assert data["depth"] == web.DIFFICULTY_DEPTHS[difficulty] == depth
    assert re.fullmatch(r"[0-9a-f]{32}", data["game_id"])
    assert discs(data["board"]) == 0 and data["status"] == "playing" and data["ai_column"] is None


def test_computer_can_start(setup):
    _, client, _ = setup
    data = new_game(client, "medium", "computer")
    assert discs(data["board"]) == 1
    assert data["board"][5][data["ai_column"] - 1] == 2 and data["ai_move_ms"] >= 0


def test_new_game_rejects_an_unknown_difficulty_or_starter(setup):
    _, client, _ = setup
    response = client.post("/api/new-game", json={"difficulty": "expert"})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Please choose a difficulty: easy, medium or hard."}
    response = client.post("/api/new-game", json={"difficulty": "easy", "starter": "nobody"})
    assert response.status_code == 400


# ----------------------------------------------------------------- MOVES
def test_valid_move_returns_a_board_with_two_more_discs(setup):
    _, client, _ = setup
    game = new_game(client)
    data = client.post("/api/move", json={"game_id": game["game_id"], "column": 4}).get_json()
    assert discs(data["board"]) == discs(game["board"]) + 2
    assert data["board"][5][3] == 1 and data["human_column"] == 4
    assert data["board"][data["ai_row"]][data["ai_column"] - 1] == 2
    assert data["status"] == "playing" and data["ai_move_ms"] >= 0


@pytest.mark.parametrize("column, message", [
    (9, "Column 9 is outside the board. Please choose a column from 1 to 7."),
    (0, "Column 0 is outside the board. Please choose a column from 1 to 7."),
    ("abc", "'abc' is not a number. Please enter a number from 1 to 7."),
    (None, "Please enter a column number from 1 to 7."),
])
def test_invalid_column_returns_400_with_a_clear_message(setup, column, message):
    _, client, _ = setup
    game = new_game(client)
    response = client.post("/api/move", json={"game_id": game["game_id"], "column": column})
    assert response.status_code == 400 and response.get_json() == {"error": message}


def test_full_column_returns_400(setup):
    app, client, _ = setup
    game_id = new_game(client)["game_id"]
    game = stored_game(app, game_id)
    for _ in range(6):
        game.play(1)  # discs 1, 2, 1, 2, 1, 2 in column 1: full, no winner, the human is to move
    response = client.post("/api/move", json={"game_id": game_id, "column": 1})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Column 1 is full. Please choose another column."}


def test_move_after_game_over_returns_400(setup):
    app, client, _ = setup
    game_id = new_game(client)["game_id"]
    game = stored_game(app, game_id)
    for column in [1, 2, 1, 2, 1, 2, 1]:  # the human gets four in column 1
        game.play(column)
    assert game.is_over
    response = client.post("/api/move", json={"game_id": game_id, "column": 3})
    assert response.status_code == 400 and response.get_json() == {"error": "The game is already over."}


@pytest.mark.parametrize("body", [{"game_id": "not-a-game", "column": 1}, {"column": 1}, {"game_id": 7}, {}])
def test_unknown_game_returns_400(setup, body):
    _, client, _ = setup
    response = client.post("/api/move", json=body)
    assert response.status_code == 400 and response.get_json() == {"error": web.UNKNOWN_GAME}


def test_request_without_json_returns_400(setup):
    _, client, _ = setup
    assert client.post("/api/move", data="not json").status_code == 400
    assert client.post("/api/new-game", data="not json").status_code == 400


def test_second_move_while_the_computer_thinks_returns_400(setup):
    app, client, _ = setup
    game_id = new_game(client)["game_id"]
    lock = app.config["GAMES"][game_id]["lock"]
    lock.acquire()
    try:
        response = client.post("/api/move", json={"game_id": game_id, "column": 4})
    finally:
        lock.release()
    assert response.status_code == 400 and response.get_json() == {"error": web.BUSY}


def test_ai_never_returns_an_illegal_column(setup):
    _, client, _ = setup
    rng = random.Random(7)
    for difficulty, starter in [("easy", "you"), ("easy", "computer"), ("medium", "you")] * 3:
        game = new_game(client, difficulty, starter)
        for before, data in play_full_game(client, game, rng):
            if data["ai_column"] is None:
                assert data["status"] != "playing"  # only when the human's move ended the game
                continue
            column = data["ai_column"] - 1
            assert 1 <= data["ai_column"] <= 7
            assert data["board"][data["ai_row"]][column] == 2
            assert discs(data["board"]) == discs(before) + 2


def test_finished_game_is_saved_to_the_database(setup):
    _, client, db_path = setup
    game = new_game(client, "medium")
    responses = play_full_game(client, game, random.Random(1))
    final = responses[-1][1]
    conn = database.connect(db_path)
    rows = database.get_games(conn, "human")
    moves = database.get_moves(conn, rows[0]["game_id"]) if rows else []
    conn.close()
    assert len(rows) == 1
    row = rows[0]
    assert (row["player1_type"], row["player2_type"], row["ai_depth"]) == ("Human", "MinimaxPlayer", 4)
    assert row["num_moves"] == discs(final["board"]) == len(moves)
    assert row["winner"] == {"human_won": 1, "ai_won": 2, "draw": 0}[final["status"]]
    assert final["save_warning"] is None
    assert all(m["move_time_ms"] is None for m in moves if m["player"] == 1)
    assert all(m["move_time_ms"] is not None for m in moves if m["player"] == 2)


def test_winning_cells_are_returned_when_someone_wins(setup):
    _, client, _ = setup
    game = new_game(client)
    final = play_full_game(client, game, random.Random(3))[-1][1]
    if final["status"] != "draw":
        winner = 1 if final["status"] == "human_won" else 2
        assert len(final["winning_cells"]) == 4
        assert all(final["board"][r][c] == winner for r, c in final["winning_cells"])


# ----------------------------------------------------------------- PAGE
def test_page_is_served(setup):
    _, client, _ = setup
    response = client.get("/")
    assert response.status_code == 200 and b"Connect Four" in response.data
    for name in ["style.css", "app.js", "fonts/Fredoka.ttf", "fonts/Nunito.ttf"]:
        assert client.get(f"/static/{name}").status_code == 200


def test_page_works_offline_without_outside_links():
    for path in [STATIC / "style.css", STATIC / "app.js", TEMPLATES / "index.html"]:
        assert "http://" not in path.read_text(encoding="utf-8")
        assert "https://" not in path.read_text(encoding="utf-8")
