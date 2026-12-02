"""Replay one saved game move by move, to check it by hand.

    python -m src.connect_four.replay --game 1

The moves are read from the database and played again on a fresh board.
The script also checks that each disc lands on the row stored in the database
and that the final winner matches the stored winner.
"""

import argparse

from . import database
from .board import SYMBOLS, check_winner, create_board, drop_piece, print_board


def player_label(game, player):
    """Return e.g. 'Player 1 (X, RulePlayer)'."""
    player_type = game["player1_type"] if player == 1 else game["player2_type"]
    return f"Player {player} ({SYMBOLS[player]}, {player_type})"


def replay_game(game_id, db_path=database.DB_PATH):
    """Print the board after every move of one game. Returns True if everything matches."""
    conn = database.connect(db_path)
    game = database.get_game(conn, game_id)
    if game is None:
        print(f"Game {game_id} was not found in {db_path}.")
        conn.close()
        return False
    moves = database.get_moves(conn, game_id)
    conn.close()

    print(f"Game {game_id}: {player_label(game, 1)} vs {player_label(game, 2)}")
    print(f"Starting player: {player_label(game, game['starting_player'])}, seed: {game['seed']}")
    print("(Columns are shown as 1-7; the database stores them as 0-6.)\n")

    board = create_board()
    all_ok = True
    for move in moves:
        row = drop_piece(board, move["column_played"], move["player"])
        print(f"Move {move['move_number']}: {player_label(game, move['player'])} "
              f"-> column {move['column_played'] + 1}, landed on row {row}")
        if row != move["row_landed"]:
            print(f"  WARNING: database says row {move['row_landed']}, replay gives row {row}")
            all_ok = False
        print_board(board)
        print()

    replay_winner = check_winner(board)
    if game["winner"] == 0:
        print(f"Result: draw after {len(moves)} moves.")
    else:
        print(f"Result: {player_label(game, game['winner'])} wins after {len(moves)} moves.")
    if replay_winner != game["winner"] or len(moves) != game["num_moves"]:
        print(f"WARNING: stored winner={game['winner']}, num_moves={game['num_moves']}; "
              f"replay gives winner={replay_winner}, moves={len(moves)}")
        all_ok = False
    else:
        print("Check: replayed winner and number of moves match the database.")
    return all_ok


def main():
    parser = argparse.ArgumentParser(description="Replay one Connect Four game from the database.")
    parser.add_argument("--game", type=int, required=True, help="game_id to replay, e.g. 1")
    parser.add_argument("--db", default=str(database.DB_PATH), help="path to the database file")
    args = parser.parse_args()
    replay_game(args.game, args.db)


if __name__ == "__main__":
    main()
