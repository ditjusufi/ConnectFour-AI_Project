"""Generate the synthetic dataset: 200 games of RulePlayer vs RandomPlayer.

    python -m src.connect_four.generate_games

- Player 1 (disc 1, X) is always RulePlayer, player 2 (disc 2, O) is always RandomPlayer.
- Games 1-100: RulePlayer starts. Games 101-200: RandomPlayer starts.
- Game number i uses seed BASE_SEED + i, so every run creates the same 200 games.
- The old baseline games (source = 'baseline') and their moves are deleted first, so there
  is never duplicate data. Week 3 match/human games and uci_positions are kept as they are.
"""

from pathlib import Path

from . import database
from .board import check_winner, create_board, drop_piece, is_full
from .players import RandomPlayer, RulePlayer

BASE_SEED = 42
GAMES_PER_STARTER = 100  # 100 games where RulePlayer starts + 100 where RandomPlayer starts


def play_game(player1, player2, starting_player):
    """Play one full game and return (winner, moves).

    winner is 1, 2 or 0 (draw).
    moves is a list of (move_number, player, column, row) tuples.
    """
    board = create_board()
    players = {1: player1, 2: player2}
    current = starting_player
    moves = []
    winner = 0
    while True:
        col = players[current].choose_move(board, current)
        row = drop_piece(board, col, current)
        moves.append((len(moves) + 1, current, col, row))
        winner = check_winner(board)
        if winner != 0 or is_full(board):
            break
        current = 3 - current  # switch player
    return winner, moves


def generate_games(db_path=database.DB_PATH, base_seed=BASE_SEED,
                   games_per_starter=GAMES_PER_STARTER, export_dir=database.EXPORT_DIR):
    """Delete the old baseline games and create the synthetic games again.

    Returns the number of games created.
    """
    conn = database.create_database(db_path)  # creates the file and tables if missing
    database.delete_games(conn, "baseline")
    total_games = 2 * games_per_starter
    for game_id in range(1, total_games + 1):
        seed = base_seed + game_id
        starting_player = 1 if game_id <= games_per_starter else 2
        rule_player = RulePlayer(seed=seed)
        random_player = RandomPlayer(seed=seed + 10_000)  # different seed than RulePlayer
        winner, moves = play_game(rule_player, random_player, starting_player)

        database.insert_game(conn, rule_player.name, random_player.name, starting_player,
                             winner, len(moves), seed, game_id=game_id)
        for move_number, player, col, row in moves:
            database.insert_move(conn, game_id, move_number, player, col, row)
    conn.commit()

    if export_dir is not None:
        export_dir = Path(export_dir)
        database.export_table_to_csv(conn, "games", export_dir / "games.csv", source="baseline")
        database.export_table_to_csv(conn, "moves", export_dir / "moves.csv", source="baseline")
    conn.close()
    return total_games


def main():
    total = generate_games()
    conn = database.connect()
    baseline = database.get_games(conn, source="baseline")
    print(f"Baseline games recreated in: {database.DB_PATH}")
    print(f"Baseline games saved: {len(baseline)} (expected {total})")
    print(f"Baseline moves saved: {sum(game['num_moves'] for game in baseline)}")
    print(f"Other games kept (Week 3 matches and human games): "
          f"{database.count_rows(conn, 'games') - len(baseline)}")
    print(f"uci_positions kept unchanged: {database.count_rows(conn, 'uci_positions')} rows")
    print(f"Exported: {database.EXPORT_DIR / 'games.csv'}")
    print(f"Exported: {database.EXPORT_DIR / 'moves.csv'}")
    conn.close()


if __name__ == "__main__":
    main()
