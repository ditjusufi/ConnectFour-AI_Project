"""Web app: play Connect Four against the computer in the browser.

    python -m src.connect_four.web.app      then open http://127.0.0.1:5000

This file only handles the requests and answers. The game itself is in game.py: Game.play()
checks every move with validate_move(), computer_move() lets the Minimax player of the chosen
level move, and save_human_game() stores every finished game (source 'human').
The person is player 1 and the computer player 2.
"""

import threading
import uuid

from flask import Flask, jsonify, render_template, request

from .. import database
from ..game import COMPUTER, HUMAN, STARTERS, Game, computer_move, save_human_game
from ..players import LEVELS, make_level_player

MAX_GAMES = 500
HOST, PORT = "127.0.0.1", 5000

UNKNOWN_GAME = "Unknown game. Please start a new game."
BUSY = "Please wait, the computer is still thinking."


def error(message):
    return jsonify({"error": message}), 400


def status_of(game):
    if not game.is_over:
        return "playing"
    return {HUMAN: "human_won", COMPUTER: "ai_won"}.get(game.winner, "draw")


def ai_move_fields(move):
    """The computer's move for the answer: column 1-7, row and time, or None values."""
    if move is None:
        return {"ai_column": None, "ai_row": None, "ai_move_ms": None}
    return {"ai_column": move["column"] + 1, "ai_row": move["row"], "ai_move_ms": round(move["move_time_ms"], 1)}


def game_state(game_id, entry, **extra):
    game = entry["game"]
    return {"game_id": game_id, "difficulty": entry["level"], "depth": entry["computer"].depth,
            "board": game.board, "status": status_of(game),
            "winning_cells": [list(cell) for cell in game.winning_cells()], **extra}


def finish(entry, db_path):
    """Save a finished game once. Returns a warning or None."""
    if not entry["game"].is_over or entry["saved"]:
        return None
    entry["saved"] = True
    _, warning = save_human_game(entry["game"], entry["computer"], db_path)
    return warning


def create_app(db_path=database.DB_PATH):
    app = Flask(__name__)
    games = {}

    @app.get("/")
    def index():
        return render_template("index.html", levels=LEVELS)

    @app.post("/api/new-game")
    def new_game():
        data = request.get_json(silent=True) or {}
        level, starter = data.get("difficulty"), data.get("starter", "you")
        if level not in LEVELS:
            return error("Please choose a level: easy, medium or hard.")
        if starter not in STARTERS:
            return error("Please choose who starts: 'you' or 'computer'.")
        game_id = uuid.uuid4().hex
        entry = {"game": Game(STARTERS[starter]), "level": level, "computer": make_level_player(level),
                 "saved": False, "lock": threading.Lock()}
        if len(games) >= MAX_GAMES:
            games.pop(next(iter(games)))
        games[game_id] = entry
        move = computer_move(entry["game"], entry["computer"]) if starter == "computer" else None
        return jsonify(game_state(game_id, entry, **ai_move_fields(move)))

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
            human = game.moves[-1]
            reply = None if game.is_over else computer_move(game, entry["computer"])
            warning = finish(entry, db_path)
            return jsonify(game_state(data["game_id"], entry, human_column=human["column"] + 1,
                                      human_row=human["row"], save_warning=warning, **ai_move_fields(reply)))
        finally:
            entry["lock"].release()

    app.config["GAMES"] = games
    return app


def main():
    print(f"Connect Four is running. Open http://{HOST}:{PORT} in your browser (Ctrl+C to stop).")
    create_app().run(host=HOST, port=PORT)


if __name__ == "__main__":
    main()
