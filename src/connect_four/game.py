"""One game of Connect Four: turns, move checking, result and saving.

The GUI, the terminal game and run_matches.py all use this module, so every move
(from a human or a computer player) is checked by validate_move before it is played.
"""

import sqlite3
import time

from . import database
from .board import check_winner, create_board, drop_piece, is_full, validate_move, winning_cells


class Game:
    """The board, whose turn it is, the list of moves and the result."""

    def __init__(self, starting_player=1):
        if starting_player not in (1, 2):
            raise ValueError(f"starting_player must be 1 or 2, got {starting_player!r}.")
        self.board = create_board()
        self.starting_player = starting_player
        self.current_player = starting_player
        self.moves = []
        self.winner = 0
        self.is_over = False

    def play(self, column, move_time_ms=None):
        """Play `column` (1-7, as typed or clicked) for the current player.

        Returns None if the move was played, otherwise the error message.
        """
        index, error = validate_move(self.board, column)
        if error:
            return error
        player = self.current_player
        row = drop_piece(self.board, index, player)
        self.moves.append({"move_number": len(self.moves) + 1, "player": player,
                           "column": index, "row": row, "move_time_ms": move_time_ms})
        self.winner = check_winner(self.board)
        self.is_over = self.winner != 0 or is_full(self.board)
        if not self.is_over:
            self.current_player = 3 - player
        return None

    def winning_cells(self):
        """The four (row, col) cells of the winning line, or [] if nobody has won."""
        return winning_cells(self.board)


def timed_choice(player, board, disc):
    """Ask a computer player for a column. Returns (column 0-6, time in ms)."""
    start = time.perf_counter()
    column = player.choose_move(board, disc)
    return column, (time.perf_counter() - start) * 1000


def save_game(game, player1_type, player2_type, seed, source="human", ai_depth=None,
              db_path=database.DB_PATH):
    """Save a finished game and its moves.

    Returns (game_id, None) if it was saved, or (None, warning message) if the database
    could not be opened or the save failed. It never raises, so the game keeps working.
    """
    conn = None
    try:
        conn = database.create_database(db_path)
        game_id = database.insert_game(
            conn, player1_type, player2_type, game.starting_player, game.winner,
            len(game.moves), seed, game_id=database.next_game_id(conn),
            source=source, ai_depth=ai_depth)
        for move in game.moves:
            saved = database.insert_move(conn, game_id, move["move_number"], move["player"],
                                         move["column"], move["row"], move["move_time_ms"])
            if not saved:
                raise sqlite3.IntegrityError(f"move {move['move_number']} was rejected")
        conn.commit()
        return game_id, None
    except (sqlite3.Error, OSError) as error:
        if conn is not None:
            conn.rollback()
        return None, f"Warning: the game was not saved to the database ({error})."
    finally:
        if conn is not None:
            conn.close()
