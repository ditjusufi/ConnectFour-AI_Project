"""Replay one saved game move by move, to check it by hand.

    python -m src.connect_four.replay --game 1

The stored moves are played again through Game.play. The replay checks that every disc lands
on the stored row and that the winner and the number of moves match the database.
"""

import argparse

from . import database
from .board import SYMBOLS, format_board
from .game import replay


def player_label(game_row, player):
    """For example 'Player 1 (X, RulePlayer)'."""
    player_type = game_row["player1_type"] if player == 1 else game_row["player2_type"]
    return f"Player {player} ({SYMBOLS[player]}, {player_type})"


def replay_game(game_id, db_path=database.DB_PATH):
    """Print the board after every move of one game. Returns True if everything matches."""
    conn = database.connect(db_path)
    row = database.get_game(conn, game_id)
    moves = [dict(move) for move in database.get_moves(conn, game_id)]
    conn.close()
    if row is None:
        print(f"Game {game_id} was not found in {db_path}.")
        return False
    print(f"Game {game_id}: {player_label(row, 1)} vs {player_label(row, 2)}, seed {row['seed']}")
    print(f"Starting player: {player_label(row, row['starting_player'])}\n")

    game, bad_move = replay(row["starting_player"], moves)
    for played, stored in zip(game.moves, moves):
        print(f"Move {played['move_number']}: {player_label(row, played['player'])} -> column {played['column'] + 1}")
        board = [[0] * 7 for _ in range(6)]
        for move in game.moves[:played["move_number"]]:
            board[move["row"]][move["column"]] = move["player"]
        print(format_board(board) + "\n")
    problems = []
    if bad_move is not None:
        problems.append(f"move {bad_move['move_number']} cannot be played")
    problems += [f"move {played['move_number']} landed on row {played['row']}, database says {stored['row_landed']}"
                 for played, stored in zip(game.moves, moves) if played["row"] != stored["row_landed"]]
    if (game.winner, len(game.moves)) != (row["winner"], row["num_moves"]):
        problems.append(f"replay gives winner {game.winner} after {len(game.moves)} moves, database says "
                        f"winner {row['winner']} after {row['num_moves']} moves")
    print("Result: " + ("draw" if row["winner"] == 0 else f"{player_label(row, row['winner'])} wins"))
    print("Check: " + ("; ".join(problems) if problems else "the replay matches the database."))
    return not problems


def main():
    parser = argparse.ArgumentParser(description="Replay one Connect Four game from the database.")
    parser.add_argument("--game", type=int, required=True, help="game_id to replay, e.g. 1")
    parser.add_argument("--db", default=str(database.DB_PATH), help="path to the database file")
    args = parser.parse_args()
    replay_game(args.game, args.db)


if __name__ == "__main__":
    main()
