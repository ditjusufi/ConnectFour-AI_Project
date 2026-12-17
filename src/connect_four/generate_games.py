"""Generate the synthetic dataset: 200 games of RulePlayer (player 1) against RandomPlayer (player 2).

    python -m src.connect_four.generate_games

Games 1-100: RulePlayer starts; games 101-200: RandomPlayer starts. Game i uses seed
BASE_SEED + i (RandomPlayer: seed + 10,000), so every run creates the same games. The old
baseline games are deleted first; all other games and the UCI positions are kept.
"""

from pathlib import Path

from . import database
from .game import play_game, store_game
from .players import RandomPlayer, RulePlayer

BASE_SEED = 42
GAMES_PER_STARTER = 100
RANDOM_SEED_OFFSET = 10_000


def generate_games(db_path=database.DB_PATH, base_seed=BASE_SEED,
                   games_per_starter=GAMES_PER_STARTER, export_dir=database.EXPORT_DIR):
    """Replace the baseline games with newly played ones. Returns the number of games."""
    conn = database.create_database(db_path)
    database.delete_games(conn, "baseline")
    total_games = 2 * games_per_starter
    for game_id in range(1, total_games + 1):
        seed = base_seed + game_id
        starting_player = 1 if game_id <= games_per_starter else 2
        players = {1: RulePlayer(seed), 2: RandomPlayer(seed + RANDOM_SEED_OFFSET)}
        game, _ = play_game(players, starting_player)
        store_game(conn, game, "RulePlayer", "RandomPlayer", seed, "baseline",
                   game_id=game_id, with_times=False)
    conn.commit()
    if export_dir is not None:
        database.export_table_to_csv(conn, "games", Path(export_dir) / "games.csv", source="baseline")
        database.export_table_to_csv(conn, "moves", Path(export_dir) / "moves.csv", source="baseline")
    conn.close()
    return total_games


def main():
    total = generate_games()
    conn = database.connect()
    baseline = database.get_games(conn, source="baseline")
    print(f"Baseline games: {len(baseline)} (expected {total}), "
          f"moves: {sum(game['num_moves'] for game in baseline)}")
    print(f"Other games kept: {database.count_rows(conn, 'games') - len(baseline)}, "
          f"UCI positions kept: {database.count_rows(conn, 'uci_positions')}")
    print(f"Exported: {database.EXPORT_DIR / 'games.csv'} and moves.csv")
    conn.close()


if __name__ == "__main__":
    main()
