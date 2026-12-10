"""Play and store the experiment games: the round-robin tournament and the games against RandomPlayer.

Tournament: every pair of methods plays every opening twice. In game 1 method A is X and
moves next after the opening, in game 2 method B does. RulePlayer gets the seed
TOURNAMENT_SEED + 2 * opening_id + game (0 or 1), so it plays the same way against every opponent.
Against RandomPlayer: the same seeds and setup as Week 4 (seed 10,000 + i, the AI is player 1,
the AI starts games 0-99 and RandomPlayer starts games 100-199).
Every game is saved with source = 'experiment'; experiment_games stores the method names and depths.
"""

import itertools
import sqlite3
import time

from .. import database
from ..evaluation import eval_matches
from ..game import Game, timed_choice
from .methods import METHODS, MINIMAX_METHODS, RANDOM, depth_of, make_method, player_type

PAIRS = list(itertools.combinations(METHODS, 2))
TOURNAMENT_SEED = 50_000
VS_RANDOM_SEED = eval_matches.EVAL_SEEDS["RandomPlayer"]
GAMES_PER_STARTER = eval_matches.GAMES_PER_STARTER


def tournament_schedule(openings, pairs=PAIRS):
    """One entry per game: who plays X (player 1) and O, the opening and the seed."""
    schedule = []
    for method_a, method_b in pairs:
        for opening in openings:
            for game in (0, 1):
                player1, player2 = (method_a, method_b) if game == 0 else (method_b, method_a)
                schedule.append({"stage": "tournament", "opening_id": opening["id"],
                                 "opening_moves": opening["moves"], "player1": player1,
                                 "player2": player2, "starting_player": 1,
                                 "seed": TOURNAMENT_SEED + 2 * opening["id"] + game})
    return schedule


def vs_random_schedule(methods=MINIMAX_METHODS, games_per_starter=GAMES_PER_STARTER):
    schedule = []
    for method in methods:
        for i in range(2 * games_per_starter):
            schedule.append({"stage": "vs_random", "opening_id": None, "opening_moves": [],
                             "player1": method, "player2": RANDOM,
                             "starting_player": 1 if i < games_per_starter else 2,
                             "seed": VS_RANDOM_SEED + i})
    return schedule


def play_game(entry):
    """Play the opening moves (no time), then let the two methods play to the end."""
    game = Game(entry["starting_player"])
    for column in entry["opening_moves"]:
        game.play(column)
    players = {1: make_method(entry["player1"], entry["seed"]),
               2: make_method(entry["player2"], entry["seed"])}
    while not game.is_over:
        disc = game.current_player
        column, time_ms = timed_choice(players[disc], game.board, disc)
        error = game.play(column + 1, time_ms)
        if error:
            raise RuntimeError(f"{entry[f'player{disc}']} chose an illegal move: {error}")
    return game


def save_game(conn, game, entry):
    """Insert the game, its moves and its experiment_games row (not committed yet)."""
    depth1, depth2 = depth_of(entry["player1"]), depth_of(entry["player2"])
    game_id = database.insert_game(
        conn, player_type(entry["player1"]), player_type(entry["player2"]), game.starting_player,
        game.winner, len(game.moves), entry["seed"], game_id=database.next_game_id(conn),
        source="experiment", ai_depth=depth1 if depth1 is not None else depth2)
    for move in game.moves:
        if not database.insert_move(conn, game_id, move["move_number"], move["player"],
                                    move["column"], move["row"], move["move_time_ms"]):
            raise sqlite3.IntegrityError(f"move {move['move_number']} of game {game_id} was rejected")
    database.insert_experiment_game(conn, game_id, entry["stage"], entry["opening_id"],
                                    entry["player1"], depth1, entry["player2"], depth2)
    return game_id


def play_and_save(schedule, db_path=database.DB_PATH, verbose=True):
    """Replace the old games of these stages with new ones. Returns the number of games saved."""
    conn = database.create_database(db_path)
    for stage in sorted({entry["stage"] for entry in schedule}):
        database.delete_experiment_stage(conn, stage)
    groups = itertools.groupby(schedule, key=lambda e: (e["stage"], *sorted((e["player1"], e["player2"]))))
    saved = 0
    for (stage, *names), entries in groups:
        start = time.perf_counter()
        entries = list(entries)
        for entry in entries:
            save_game(conn, play_game(entry), entry)
        conn.commit()
        saved += len(entries)
        if verbose:
            print(f"  {stage:<10} {' vs '.join(names):<26} {len(entries)} games "
                  f"({time.perf_counter() - start:.0f} s)", flush=True)
    conn.close()
    return saved


def load_games(conn, stage):
    """Experiment games of one stage, each a dictionary with its list of moves."""
    rows = conn.execute(
        "SELECT g.*, e.stage, e.opening_id, e.method1, e.depth1, e.method2, e.depth2 "
        "FROM games g JOIN experiment_games e ON e.game_id = g.game_id "
        "WHERE g.source = 'experiment' AND e.stage = ? ORDER BY g.game_id", (stage,)).fetchall()
    return [{**dict(row), "moves": [dict(m) for m in database.get_moves(conn, row["game_id"])]}
            for row in rows]


def load_baseline_games(conn):
    """The 200 Week 2 games RulePlayer (player 1) vs RandomPlayer, in the same format."""
    rows = database.get_games(conn, "baseline")
    return [{**dict(row), "stage": "vs_random", "opening_id": None, "method1": "RulePlayer",
             "depth1": None, "method2": RANDOM, "depth2": None,
             "moves": [dict(m) for m in database.get_moves(conn, row["game_id"])]}
            for row in rows]
