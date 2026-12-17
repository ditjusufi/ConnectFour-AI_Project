"""Play, save and load the evaluation games.

Matches: every Minimax method plays every opponent (RandomPlayer, RulePlayer). Game i uses
seed base + i for the opponent, the method is always player 1 and starts the first half of
the games. Saved with source 'eval'.
Tournament: every pair of methods plays every opening twice, once with each method as X
(X moves next after the opening). RulePlayer gets the seed base + 2 * opening_id + game.
Saved with source 'experiment' and one experiment_games row per game.
Every game is played through Game (game.play_game), so every move is checked. A game with an
illegal move is counted and not saved.
"""

import itertools
import time

from .. import database
from ..game import play_game, store_game
from .methods import depth_of, is_minimax, make_method, player_type

PROTECTED_SOURCES = ("baseline", "human", "match")


def match_pairs(methods, opponents):
    """(method, opponent) for every Minimax method and every opponent."""
    return [(method, opponent) for method in methods if is_minimax(method) for opponent in opponents]


def match_schedule(methods, opponents, games_per_starter):
    """One entry per game. opponents: {opponent: first seed}."""
    schedule = []
    for method, opponent in match_pairs(methods, opponents):
        base_seed = opponents[opponent]
        for i in range(2 * games_per_starter):
            schedule.append({"stage": "matches", "pair": (method, opponent),
                             "player1": method, "player2": opponent,
                             "starting_player": 1 if i < games_per_starter else 2,
                             "seed": base_seed + i, "opening_id": None, "opening_moves": []})
    return schedule


def tournament_pairs(methods):
    """Every pair of methods, in the order of the config (RandomPlayer does not take part)."""
    return list(itertools.combinations([m for m in methods if m != "RandomPlayer"], 2))


def tournament_schedule(methods, openings, base_seed):
    """One entry per game: who plays X (player 1) and O, the opening and the seed."""
    schedule = []
    for method_a, method_b in tournament_pairs(methods):
        for opening in openings:
            for game in (0, 1):
                player1, player2 = (method_a, method_b) if game == 0 else (method_b, method_a)
                schedule.append({"stage": "tournament", "pair": (method_a, method_b),
                                 "player1": player1, "player2": player2,
                                 "starting_player": 1, "seed": base_seed + 2 * opening["id"] + game,
                                 "opening_id": opening["id"], "opening_moves": opening["moves"]})
    return schedule


def delete_old_games(conn, schedule):
    """Delete the stored games that this schedule replaces."""
    if any(entry["stage"] == "tournament" for entry in schedule):
        database.delete_games(conn, "experiment")
    for method, opponent in {(e["player1"], e["player2"]) for e in schedule if e["stage"] == "matches"}:
        conn.execute("DELETE FROM games WHERE source = 'eval' AND player1_type = 'MinimaxPlayer' "
                     "AND ai_depth = ? AND player2_type = ?", (depth_of(method), opponent))
    conn.commit()


def save_entry(conn, game, entry):
    """Insert one played game (not committed yet)."""
    depth1, depth2 = depth_of(entry["player1"]), depth_of(entry["player2"])
    source = "eval" if entry["stage"] == "matches" else "experiment"
    game_id = store_game(conn, game, player_type(entry["player1"]), player_type(entry["player2"]),
                         entry["seed"], source, ai_depth=depth1 if depth1 is not None else depth2)
    if source == "experiment":
        database.insert_experiment_game(conn, game_id, entry["stage"], entry["opening_id"],
                                        entry["player1"], depth1, entry["player2"], depth2)


def play_and_save(conn, schedule, verbose=True):
    """Replace the old games of the schedule with new ones.

    Returns {(stage, method A, method B): illegal moves}, one key per match-up or pair.
    """
    delete_old_games(conn, schedule)
    illegal = {}
    for key, entries in itertools.groupby(schedule, key=lambda e: (e["stage"], *e["pair"])):
        start = time.perf_counter()
        entries = list(entries)
        illegal[key] = 0
        for entry in entries:
            players = {1: make_method(entry["player1"], entry["seed"]),
                       2: make_method(entry["player2"], entry["seed"])}
            game, bad = play_game(players, entry["starting_player"], entry["opening_moves"])
            illegal[key] += bad
            if not bad:
                save_entry(conn, game, entry)
        conn.commit()
        if verbose:
            print(f"  {key[0]:<10} {key[1] + ' vs ' + key[2]:<28} {len(entries)} games "
                  f"({time.perf_counter() - start:.0f} s)", flush=True)
    return illegal


def with_moves(conn, row, **extra):
    return {**dict(row), **extra, "moves": [dict(m) for m in database.get_moves(conn, row["game_id"])]}


def load_match_games(conn, method, opponent):
    """The stored games of one match-up, as dictionaries with their list of moves."""
    rows = conn.execute("SELECT * FROM games WHERE source = 'eval' AND player1_type = 'MinimaxPlayer' "
                        "AND ai_depth = ? AND player2_type = ? ORDER BY game_id",
                        (depth_of(method), opponent)).fetchall()
    return [with_moves(conn, row, stage="matches", opening_id=None, method1=method, method2=opponent)
            for row in rows]


def load_baseline_games(conn):
    """The 200 baseline games RulePlayer (player 1) vs RandomPlayer, in the same format."""
    return [with_moves(conn, row, stage="baseline", opening_id=None, method1="RulePlayer",
                       method2="RandomPlayer") for row in database.get_games(conn, "baseline")]


def load_tournament_games(conn, methods):
    """The stored tournament games between the given methods."""
    rows = conn.execute(
        "SELECT g.*, e.opening_id, e.method1, e.method2 FROM games g "
        "JOIN experiment_games e ON e.game_id = g.game_id "
        "WHERE g.source = 'experiment' AND e.stage = 'tournament' ORDER BY g.game_id").fetchall()
    return [with_moves(conn, row, stage="tournament") for row in rows
            if row["method1"] in methods and row["method2"] in methods]


def protected_snapshot(conn):
    """All baseline and human games with their moves, to check that the evaluation never changes them."""
    marks = ",".join("?" * len(PROTECTED_SOURCES))
    games = conn.execute(f"SELECT * FROM games WHERE source IN ({marks}) ORDER BY game_id",
                         PROTECTED_SOURCES).fetchall()
    moves = conn.execute(f"SELECT m.* FROM moves m JOIN games g ON g.game_id = m.game_id "
                         f"WHERE g.source IN ({marks}) ORDER BY m.move_id", PROTECTED_SOURCES).fetchall()
    return [tuple(r) for r in games], [tuple(r) for r in moves]
