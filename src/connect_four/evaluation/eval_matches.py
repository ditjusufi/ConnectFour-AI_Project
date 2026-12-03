"""Match evaluation of MinimaxPlayer (depth 4).

    python -m src.connect_four.evaluation.eval_matches

Plays 200 games against RandomPlayer and 200 against RulePlayer (100 each starts,
fixed seeds) and saves them with source = 'eval'. The 200 baseline games
(RulePlayer vs RandomPlayer) are read from the database for comparison.
Results: results/week4/match_results.csv and results/week4/ai_move_times.csv.
"""

import pandas as pd

from .. import database
from ..ai import DEFAULT_DEPTH, MinimaxPlayer
from ..game import Game, save_game
from ..players import make_player
from ..run_matches import play_one_game
from . import NO_DATA, RESULTS_DIR
from .metrics import mean, median, percentage, percentile, rounded, show

GAMES_PER_STARTER = 100
EVAL_SEEDS = {"RandomPlayer": 10_000, "RulePlayer": 20_000}  # opponent -> first seed
ONE_SECOND_MS = 1000

# (name, source, player A, player B). Player A is the player being evaluated (always player 1).
MATCHUPS = [
    ("AI vs Random", "eval", "MinimaxPlayer", "RandomPlayer"),
    ("AI vs Rule", "eval", "MinimaxPlayer", "RulePlayer"),
    ("Rule vs Random (baseline)", "baseline", "RulePlayer", "RandomPlayer"),
]


def play_eval_games(db_path=database.DB_PATH, games_per_starter=GAMES_PER_STARTER,
                    depth=DEFAULT_DEPTH):
    """Replace the old eval games with new ones.

    Returns {opponent: illegal moves rejected during play} (those games are not saved).
    """
    conn = database.create_database(db_path)
    database.delete_games(conn, "eval")
    conn.close()
    illegal = {}
    for opponent_type, base_seed in EVAL_SEEDS.items():
        illegal[opponent_type] = 0
        for i in range(2 * games_per_starter):
            seed = base_seed + i
            starting_player = 1 if i < games_per_starter else 2
            ai, opponent = MinimaxPlayer(depth), make_player(opponent_type, seed=seed)
            game, rejected = play_one_game(ai, opponent, starting_player)
            illegal[opponent_type] += rejected
            if rejected == 0:
                _, warning = save_game(game, ai.name, opponent.name, seed, source="eval",
                                       ai_depth=depth, db_path=db_path)
                if warning:
                    print(warning)
    return illegal


def load_games(conn, source, player_a, player_b):
    """Games of one match-up with their moves: list of (game row, list of move rows)."""
    games = conn.execute(
        "SELECT * FROM games WHERE source = ? AND player1_type = ? AND player2_type = ? "
        "ORDER BY game_id", (source, player_a, player_b)).fetchall()
    return [(game, database.get_moves(conn, game["game_id"])) for game in games]


def replay_illegal_moves(game, moves):
    """Replay the stored moves on a new board.

    Returns 1 if a player-1 move is played out of turn or rejected by validate_move, else 0.
    The replay stops at the first bad move, because the board after it would be wrong.
    """
    replay = Game(game["starting_player"])
    for move in moves:
        wrong_turn = move["player"] != replay.current_player
        error = None if wrong_turn else replay.play(move["column_played"] + 1)
        if wrong_turn or error:
            return 1 if move["player"] == 1 else 0
    return 0


def matchup_metrics(name, player_a, player_b, games, illegal_during_play=0):
    """All numbers for one match-up, from player A's point of view."""
    results = [g["winner"] for g, _ in games]
    lengths = [g["num_moves"] for g, _ in games]
    a_moves = [m for _, moves in games for m in moves if m["player"] == 1]
    times = [m["move_time_ms"] for m in a_moves if m["move_time_ms"] is not None]
    illegal = illegal_during_play + sum(replay_illegal_moves(g, moves) for g, moves in games)

    def win_rate_when(starter):
        started = [g["winner"] for g, _ in games if g["starting_player"] == starter]
        return percentage(started.count(1), len(started))

    return {
        "matchup": name,
        "player_a": player_a,
        "player_b": player_b,
        "games": len(games),
        "wins": results.count(1),
        "losses": results.count(2),
        "draws": results.count(0),
        "win_rate_pct": rounded(percentage(results.count(1), len(games))),
        "win_rate_a_starts_pct": rounded(win_rate_when(1)),
        "win_rate_b_starts_pct": rounded(win_rate_when(2)),
        "illegal_moves": illegal,
        "illegal_move_rate_pct": rounded(percentage(illegal, len(a_moves) + illegal_during_play)),
        "avg_game_length": rounded(mean(lengths)),
        "shortest_game": min(lengths) if lengths else None,
        "longest_game": max(lengths) if lengths else None,
        "timed_moves": len(times),
        "avg_move_ms": rounded(mean(times)),
        "median_move_ms": rounded(median(times)),
        "p95_move_ms": rounded(percentile(times, 95)),
        "max_move_ms": rounded(max(times) if times else None),
        "moves_under_1s_pct": rounded(percentage(sum(t < ONE_SECOND_MS for t in times), len(times))),
    }


def evaluate(db_path=database.DB_PATH, illegal_during_play=None, out_dir=RESULTS_DIR):
    """Compute the metrics of every match-up from the database and save the CSV files."""
    illegal_during_play = illegal_during_play or {}
    conn = database.connect(db_path)
    rows, times = [], []
    for name, source, player_a, player_b in MATCHUPS:
        games = load_games(conn, source, player_a, player_b)
        extra = illegal_during_play.get(player_b, 0) if source == "eval" else 0
        rows.append(matchup_metrics(name, player_a, player_b, games, extra))
        for game, moves in games:
            for m in moves:
                if m["player"] == 1 and m["move_time_ms"] is not None:
                    times.append({"matchup": name, "game_id": game["game_id"],
                                  "move_number": m["move_number"], "move_time_ms": m["move_time_ms"]})
    conn.close()
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(out_dir / "match_results.csv", index=False)
        pd.DataFrame(times, columns=["matchup", "game_id", "move_number", "move_time_ms"]).to_csv(
            out_dir / "ai_move_times.csv", index=False)
    return rows


def format_results(rows):
    lines = []
    for r in rows:
        lines.append(f"{r['matchup']} ({r['player_a']} vs {r['player_b']})")
        if r["games"] == 0:
            lines.append(f"  {NO_DATA}")
            continue
        lines.append(f"  Games {r['games']}: {r['wins']} wins, {r['losses']} losses, {r['draws']} draws"
                     f" -> win rate {show(r['win_rate_pct'], '%')}"
                     f" (A starts {show(r['win_rate_a_starts_pct'], '%')},"
                     f" B starts {show(r['win_rate_b_starts_pct'], '%')})")
        lines.append(f"  Illegal moves by A: {r['illegal_moves']} ({show(r['illegal_move_rate_pct'], '%')})")
        lines.append(f"  Game length: average {show(r['avg_game_length'])}, shortest {r['shortest_game']},"
                     f" longest {r['longest_game']}")
        if r["timed_moves"]:
            lines.append(f"  Move time (ms): average {show(r['avg_move_ms'])}, median {show(r['median_move_ms'])},"
                         f" 95th percentile {show(r['p95_move_ms'])}, max {show(r['max_move_ms'])},"
                         f" under 1 s {show(r['moves_under_1s_pct'], '%')}")
        else:
            lines.append("  Move time: not recorded for these games")
    return "\n".join(lines)


def main(db_path=database.DB_PATH):
    illegal = play_eval_games(db_path)
    print(format_results(evaluate(db_path, illegal)))
    print(f"\nSaved: {RESULTS_DIR / 'match_results.csv'}")


if __name__ == "__main__":
    main()
