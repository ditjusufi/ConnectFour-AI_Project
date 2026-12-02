"""First results: MinimaxPlayer against the two baseline players.

    python -m src.connect_four.run_matches

For each opponent (RandomPlayer, RulePlayer): 50 games, the AI starts 25 and the
opponent starts 25. The AI is always player 1. Game i of a match-up uses seed
base_seed + i for the opponent, so every run plays the same games.
The games are saved with source = 'match' (the old match games are replaced first),
so they are never mixed with the Week 2 baseline games.
"""

import statistics
from pathlib import Path

import pandas as pd

from . import database
from .ai import DEFAULT_DEPTH, MinimaxPlayer
from .game import Game, save_game, timed_choice
from .players import make_player

GAMES_PER_STARTER = 25
OPPONENTS = {"RandomPlayer": 3000, "RulePlayer": 4000}  # opponent type -> base seed
AI = 1
EXPORT_PATH = database.EXPORT_DIR / "week3_matches.csv"
NO_DATA = "No data"

EXPORT_QUERY = """
SELECT g.game_id, g.player1_type AS ai_player, g.ai_depth, g.player2_type AS opponent,
       g.starting_player, g.seed,
       CASE g.winner WHEN 1 THEN 'win' WHEN 2 THEN 'loss' ELSE 'draw' END AS ai_result,
       g.num_moves,
       ROUND(AVG(m.move_time_ms), 2) AS avg_ai_move_ms,
       ROUND(MAX(m.move_time_ms), 2) AS max_ai_move_ms
FROM games g
LEFT JOIN moves m ON m.game_id = g.game_id AND m.player = 1
WHERE g.source = 'match'
GROUP BY g.game_id
ORDER BY g.game_id
"""


def play_one_game(ai, opponent, starting_player):
    """Play AI (player 1) against opponent (player 2). Returns (game, illegal move count)."""
    game = Game(starting_player)
    players = {1: ai, 2: opponent}
    illegal = 0
    while not game.is_over:
        disc = game.current_player
        column, time_ms = timed_choice(players[disc], game.board, disc)
        if game.play(column + 1, time_ms) is not None:
            illegal += 1
            break
    return game, illegal


def run_matchup(opponent_type, base_seed, depth=DEFAULT_DEPTH,
                games_per_starter=GAMES_PER_STARTER, db_path=database.DB_PATH):
    """Play one match-up, save every game and return one result dictionary per game."""
    results = []
    for i in range(2 * games_per_starter):
        seed = base_seed + i
        starting_player = AI if i < games_per_starter else 2
        ai = MinimaxPlayer(depth)
        opponent = make_player(opponent_type, seed=seed)
        game, illegal = play_one_game(ai, opponent, starting_player)

        warning = None
        if illegal == 0:
            _, warning = save_game(game, ai.name, opponent.name, seed, source="match",
                                   ai_depth=depth, db_path=db_path)
        if warning:
            print(warning)
        results.append({
            "result": {AI: "win", 0: "draw"}.get(game.winner, "loss"),
            "ai_times": [m["move_time_ms"] for m in game.moves if m["player"] == AI],
            "illegal": illegal,
        })
    return results


def summarize(results):
    """Return the statistics of one match-up, or None if there are no games."""
    if not results:
        return None
    outcomes = [r["result"] for r in results]
    times = [t for r in results for t in r["ai_times"]]
    return {
        "games": len(results),
        "wins": outcomes.count("win"),
        "losses": outcomes.count("loss"),
        "draws": outcomes.count("draw"),
        "win_rate": 100 * outcomes.count("win") / len(results),
        "avg_ms": statistics.mean(times) if times else 0.0,
        "median_ms": statistics.median(times) if times else 0.0,
        "max_ms": max(times) if times else 0.0,
        "illegal": sum(r["illegal"] for r in results),
    }


def format_summary(title, summary):
    """Text block for one match-up, or "No data" if there were no games."""
    if summary is None:
        return f"{title}\n  {NO_DATA}"
    return "\n".join([
        title,
        f"  Games:        {summary['games']}",
        f"  AI wins:      {summary['wins']}",
        f"  AI losses:    {summary['losses']}",
        f"  Draws:        {summary['draws']}",
        f"  AI win rate:  {summary['win_rate']:.2f}%",
        f"  AI move time: average {summary['avg_ms']:.1f} ms, median {summary['median_ms']:.1f} ms, "
        f"slowest {summary['max_ms']:.1f} ms",
        f"  Illegal moves: {summary['illegal']}",
    ])


def export_matches(db_path=database.DB_PATH, csv_path=EXPORT_PATH):
    """Save one row per match game to a CSV file. Returns the number of rows."""
    conn = database.connect(db_path)
    df = pd.read_sql_query(EXPORT_QUERY, conn)
    conn.close()
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)
    return len(df)


def run_all(depth=DEFAULT_DEPTH, games_per_starter=GAMES_PER_STARTER,
            db_path=database.DB_PATH, csv_path=EXPORT_PATH):
    """Replace the old match games, play every match-up and return the report text."""
    conn = database.create_database(db_path)
    database.delete_games(conn, "match")
    conn.close()

    blocks = []
    for opponent_type, base_seed in OPPONENTS.items():
        results = run_matchup(opponent_type, base_seed, depth, games_per_starter, db_path)
        title = f"MinimaxPlayer (depth {depth}) vs {opponent_type}"
        blocks.append(format_summary(title, summarize(results)))
    if csv_path is not None:
        export_matches(db_path, csv_path)
    return "\n\n".join(blocks)


def main():
    print(run_all())
    print(f"\nExported: {EXPORT_PATH}")


if __name__ == "__main__":
    main()
