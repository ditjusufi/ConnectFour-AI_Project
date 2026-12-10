"""Web app: play Connect Four against the computer in the browser.

    python -m src.connect_four.web.app      then open http://127.0.0.1:5000

The rules, the move check and the AI are the same Python code as the Pygame and terminal
versions: Game.play() checks every move with validate_move(), MinimaxPlayer chooses the
computer's moves and save_game() stores every finished game (source = 'human').
The human is always player 1 and the computer player 2, as in the Pygame version.
"""

import random
import threading
import uuid

from flask import Flask, jsonify, render_template, request

from .. import database
from ..ai import MinimaxPlayer
from ..game import Game, save_game, timed_choice

DIFFICULTY_DEPTHS = {"easy": 2, "medium": 4, "hard": 6}  # change these after the experiment
STARTERS = {"you": 1, "computer": 2}
HUMAN, COMPUTER = 1, 2
MAX_GAMES = 500  # the oldest games are forgotten after this many, so memory stays small
HOST, PORT = "127.0.0.1", 5000

UNKNOWN_GAME = "Unknown game. Please start a new game."
BUSY = "Please wait, the computer is still thinking."


def error(message):
    return jsonify({"error": message}), 400


def status_of(game):
    if not game.is_over:
        return "playing"
    return {HUMAN: "human_won", COMPUTER: "ai_won"}.get(game.winner, "draw")


def computer_move(entry):
    """Let the AI play one move. Returns (column 1-7, row, time in ms)."""
    game = entry["game"]
    column, time_ms = timed_choice(entry["ai"], game.board, COMPUTER)
    message = game.play(column + 1, time_ms)
    if message:
        raise RuntimeError(f"The computer chose an illegal move: {message}")
    return column + 1, game.moves[-1]["row"], round(time_ms, 1)


def game_state(game_id, entry, **extra):
    game = entry["game"]
    return {"game_id": game_id, "difficulty": entry["difficulty"], "depth": entry["ai"].depth,
            "board": game.board, "status": status_of(game),
            "winning_cells": [list(cell) for cell in game.winning_cells()], **extra}


def finish(entry, db_path):
    """Save a finished game once, like the Pygame version. Returns a warning or None."""
    if not entry["game"].is_over or entry["saved"]:
        return None
    entry["saved"] = True
    _, warning = save_game(entry["game"], "Human", entry["ai"].name, entry["seed"],
                           ai_depth=entry["ai"].depth, db_path=db_path)
    return warning


def create_app(db_path=database.DB_PATH):
    app = Flask(__name__)
    games = {}

    @app.get("/")
    def index():
        return render_template("index.html", difficulties=DIFFICULTY_DEPTHS)

    @app.post("/api/new-game")
    def new_game():
        data = request.get_json(silent=True) or {}
        difficulty, starter = data.get("difficulty"), data.get("starter", "you")
        if difficulty not in DIFFICULTY_DEPTHS:
            return error("Please choose a difficulty: easy, medium or hard.")
        if starter not in STARTERS:
            return error("Please choose who starts: 'you' or 'computer'.")
        game_id = uuid.uuid4().hex
        entry = {"game": Game(starting_player=STARTERS[starter]), "difficulty": difficulty,
                 "ai": MinimaxPlayer(DIFFICULTY_DEPTHS[difficulty]), "seed": random.randrange(1_000_000),
                 "saved": False, "lock": threading.Lock()}
        if len(games) >= MAX_GAMES:
            games.pop(next(iter(games)))
        games[game_id] = entry
        ai_column = ai_row = ai_ms = None
        if starter == "computer":
            ai_column, ai_row, ai_ms = computer_move(entry)
        return jsonify(game_state(game_id, entry, ai_column=ai_column, ai_row=ai_row, ai_move_ms=ai_ms))

    @app.post("/api/move")
    def move():
        data = request.get_json(silent=True) or {}
        entry = games.get(data.get("game_id")) if isinstance(data.get("game_id"), str) else None
        if entry is None:
            return error(UNKNOWN_GAME)
        if not entry["lock"].acquire(blocking=False):
            return error(BUSY)
        try:
            game = entry["game"]
            message = game.play(data.get("column"))
            if message:
                return error(message)
            human_column, human_row = game.moves[-1]["column"] + 1, game.moves[-1]["row"]
            ai_column = ai_row = ai_ms = None
            if not game.is_over:
                ai_column, ai_row, ai_ms = computer_move(entry)
            warning = finish(entry, db_path)
            return jsonify(game_state(data["game_id"], entry, human_column=human_column, human_row=human_row,
                                      ai_column=ai_column, ai_row=ai_row, ai_move_ms=ai_ms,
                                      save_warning=warning))
        finally:
            entry["lock"].release()

    app.config["GAMES"] = games  # the tests look at the stored games
    return app


def main():
    print(f"Connect Four is running. Open http://{HOST}:{PORT} in your browser (Ctrl+C to stop).")
    create_app().run(host=HOST, port=PORT)


if __name__ == "__main__":
    main()
