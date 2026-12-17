"""The web app API (Flask test client) and the page. Every test uses a temporary database."""

import random
import re

import pytest

from src.connect_four import database
from src.connect_four.players import LEVELS
from src.connect_four.web import app as web
from tests.helpers import discs

WEB_DIR = database.PROJECT_ROOT / "src" / "connect_four" / "web"
PAGE_FILES = [WEB_DIR / "static" / "style.css", WEB_DIR / "static" / "app.js", WEB_DIR / "templates" / "index.html"]


@pytest.fixture
def web_app(tmp_path):
    db_path = tmp_path / "web.db"
    app = web.create_app(db_path)
    return app, app.test_client(), db_path


def new_game(client, level="easy", starter="you"):
    response = client.post("/api/new-game", json={"difficulty": level, "starter": starter})
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def move(client, game_id, column):
    return client.post("/api/move", json={"game_id": game_id, "column": column})


def answer(response):
    """Status code and error message (or 'ok') of a response."""
    return response.status_code, response.get_json().get("error", "ok")


def stored_game(app, game_id):
    return app.config["GAMES"][game_id]["game"]


def play_full_game(client, game, rng):
    """Random legal columns until the game ends. Returns a list of (board before, response data)."""
    responses, board = [], game["board"]
    while True:
        column = rng.choice([c for c in range(7) if board[0][c] == 0]) + 1
        data = move(client, game["game_id"], column).get_json()
        responses.append((board, data))
        board = data["board"]
        if data["status"] != "playing":
            return responses


@pytest.mark.parametrize("level, depth", [("easy", 2), ("medium", 4), ("hard", 6)])
def test_new_game_for_each_level(check, web_app, level, depth):
    """A new game of each level uses its depth and starts with an empty board."""
    _, client, _ = web_app
    data = new_game(client, level)
    check((data["depth"], LEVELS[level]), (depth, depth))
    check(bool(re.fullmatch(r"[0-9a-f]{32}", data["game_id"])), True)
    check((discs(data["board"]), data["status"], data["ai_column"]), (0, "playing", None))


def test_computer_can_start(check, web_app):
    """When the computer starts it plays the first disc, on the bottom row."""
    _, client, _ = web_app
    data = new_game(client, "medium", "computer")
    check((discs(data["board"]), data["board"][5][data["ai_column"] - 1], data["ai_move_ms"] >= 0), (1, 2, True))


@pytest.mark.parametrize("body, message", [
    pytest.param({"difficulty": "expert"}, "Please choose a level: easy, medium or hard.", id="unknown_level"),
    pytest.param({"difficulty": "easy", "starter": "nobody"}, "Please choose who starts: 'you' or 'computer'.",
                 id="unknown_starter"),
])
def test_new_game_refuses_an_unknown_level_or_starter(check, web_app, body, message):
    """An unknown level or starter gets a 400 answer with a clear message."""
    _, client, _ = web_app
    check(answer(client.post("/api/new-game", json=body)), (400, message))


def test_valid_move_returns_a_board_with_two_more_discs(check, web_app):
    """After a valid move the board has the person's disc and the computer's answer."""
    _, client, _ = web_app
    game = new_game(client)
    data = move(client, game["game_id"], 4).get_json()
    check((discs(data["board"]), data["board"][5][3], data["human_column"], data["human_row"]), (2, 1, 4, 5))
    check((data["board"][data["ai_row"]][data["ai_column"] - 1], data["status"], data["ai_move_ms"] >= 0),
          (2, "playing", True))


@pytest.mark.parametrize("column, message", [
    pytest.param(9, "Column 9 is outside the board. Please choose a column from 1 to 7.", id="9"),
    pytest.param(0, "Column 0 is outside the board. Please choose a column from 1 to 7.", id="0"),
    pytest.param("abc", "'abc' is not a number. Please enter a number from 1 to 7.", id="text"),
    pytest.param(None, "Please enter a column number from 1 to 7.", id="none"),
])
def test_invalid_column_returns_400_with_a_clear_message(check, web_app, column, message):
    """A column outside 1-7 or not a number gets a 400 answer with the message of validate_move."""
    _, client, _ = web_app
    check(answer(move(client, new_game(client)["game_id"], column)), (400, message))


def test_full_column_returns_400(check, web_app):
    """A move in a full column is refused."""
    app, client, _ = web_app
    game_id = new_game(client)["game_id"]
    for _ in range(6):
        stored_game(app, game_id).play(1)
    check(answer(move(client, game_id, 1)), (400, "Column 1 is full. Please choose another column."))


def test_move_after_the_game_is_over_returns_400(check, web_app):
    """No move is accepted after the game is over."""
    app, client, _ = web_app
    game_id = new_game(client)["game_id"]
    for column in [1, 2, 1, 2, 1, 2, 1]:
        stored_game(app, game_id).play(column)
    check(answer(move(client, game_id, 3)), (400, "The game is already over."))


@pytest.mark.parametrize("body", [{"game_id": "not-a-game", "column": 1}, {"column": 1}, {"game_id": 7}, {}],
                         ids=["unknown_id", "no_id", "number_id", "empty"])
def test_unknown_game_returns_400(check, web_app, body):
    """A move for a game that does not exist is refused."""
    _, client, _ = web_app
    check(answer(client.post("/api/move", json=body)), (400, web.UNKNOWN_GAME))


def test_request_without_json_returns_400(check, web_app):
    """A request that is not JSON is refused, not a crash."""
    _, client, _ = web_app
    check((client.post("/api/move", data="x").status_code, client.post("/api/new-game", data="x").status_code),
          (400, 400))


def test_second_move_while_the_computer_thinks_returns_400(check, web_app):
    """A second move while the computer is still thinking is refused."""
    app, client, _ = web_app
    game_id = new_game(client)["game_id"]
    lock = app.config["GAMES"][game_id]["lock"]
    lock.acquire()
    try:
        result = answer(move(client, game_id, 4))
    finally:
        lock.release()
    check(result, (400, web.BUSY))


def test_ai_never_returns_an_illegal_column(check, web_app):
    """In 9 full games with random moves the computer's disc is always legal and on the board."""
    _, client, _ = web_app
    rng, problems, games = random.Random(7), 0, 0
    for level, starter in [("easy", "you"), ("easy", "computer"), ("medium", "you")] * 3:
        games += 1
        for before, data in play_full_game(client, new_game(client, level, starter), rng):
            if data["ai_column"] is None:
                problems += data["status"] == "playing"
                continue
            problems += not (1 <= data["ai_column"] <= 7 and data["board"][data["ai_row"]][data["ai_column"] - 1] == 2
                             and discs(data["board"]) == discs(before) + 2)
    check((games, problems), (9, 0))


def test_finished_game_is_saved_once(check, web_app):
    """A finished game is saved once as 'human' with the level depth; only the computer's moves have a time."""
    _, client, db_path = web_app
    final = play_full_game(client, new_game(client, "medium"), random.Random(1))[-1][1]
    conn = database.connect(db_path)
    rows = database.get_games(conn, "human")
    moves = database.get_moves(conn, rows[0]["game_id"]) if rows else []
    conn.close()
    check(len(rows), 1)
    row = rows[0]
    check((row["player1_type"], row["player2_type"], row["ai_depth"]), ("Human", "MinimaxPlayer", 4))
    check((row["num_moves"], len(moves)), (discs(final["board"]), discs(final["board"])))
    check(row["winner"], {"human_won": 1, "ai_won": 2, "draw": 0}[final["status"]])
    check(final["save_warning"], None)
    check(({m["move_time_ms"] for m in moves if m["player"] == 1},
           all(m["move_time_ms"] is not None for m in moves if m["player"] == 2)), ({None}, True))


def test_winning_cells_are_returned_when_someone_wins(check, web_app):
    """When someone wins, the four winning cells hold the winner's discs."""
    _, client, _ = web_app
    final = play_full_game(client, new_game(client), random.Random(3))[-1][1]
    if final["status"] == "draw":
        check(final["winning_cells"], [])
    else:
        winner = 1 if final["status"] == "human_won" else 2
        check((len(final["winning_cells"]), {final["board"][r][c] for r, c in final["winning_cells"]}), (4, {winner}))


def test_page_and_its_files_are_served(check, web_app):
    """The page, the CSS, the JavaScript and both fonts are served by the app."""
    _, client, _ = web_app
    paths = ["/", "/static/style.css", "/static/app.js", "/static/fonts/Fredoka.ttf", "/static/fonts/Nunito.ttf"]
    check([client.get(path).status_code for path in paths], [200] * 5)
    check(b"Connect Four" in client.get("/").data, True)


def test_page_works_offline_without_outside_links(check):
    """The page uses no outside links (no CDN), so it works without internet."""
    check(sum(path.read_text(encoding="utf-8").count("http") for path in PAGE_FILES), 0)
