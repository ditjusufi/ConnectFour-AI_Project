"""One game of Connect Four: turns, move checking, the result and saving.

Every interface (web app, terminal) and every script (dataset, evaluation) plays through
the Game class, so every move is checked by validate_move before it is played.
"""

import sqlite3
import time

from . import database
from .board import check_winner, create_board, drop_piece, is_full, validate_move, winning_cells

HUMAN = 1
COMPUTER = 2
STARTERS = {"you": HUMAN, "computer": COMPUTER}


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


def computer_move(game, player):
    """Let a computer player make the current move. Returns the move dictionary."""
    column, time_ms = timed_choice(player, game.board, game.current_player)
    error = game.play(column + 1, time_ms)
    if error:
        raise ValueError(f"{player.name} chose an illegal move: {error}")
    return game.moves[-1]


def play_game(players, starting_player=1, opening=()):
    """Play the opening moves (columns 1-7), then let players {1: ..., 2: ...} play to the end.

    Returns (game, illegal): illegal is 1 if a player chose an illegal column, which ends
    the game without playing that move, otherwise 0.
    """
    game = Game(starting_player)
    for column in opening:
        game.play(column)
    while not game.is_over:
        disc = game.current_player
        column, time_ms = timed_choice(players[disc], game.board, disc)
        if game.play(column + 1, time_ms) is not None:
            return game, 1
    return game, 0


def replay(starting_player, moves):
    """Play stored moves (with "player" and "column_played" 0-6) again through Game.play.

    Returns (game, bad_move): bad_move is None, or the first move that was played out of
    turn or rejected by validate_move (the replay stops there).
    """
    game = Game(starting_player)
    for move in moves:
        if move["player"] != game.current_player or game.play(move["column_played"] + 1) is not None:
            return game, move
    return game, None


def store_game(conn, game, player1_type, player2_type, seed, source, ai_depth=None,
               game_id=None, with_times=True):
    """Insert a finished game and its moves without committing. Returns the game_id.

    Raises sqlite3.IntegrityError if the database rejects a move.
    """
    game_id = database.insert_game(
        conn, player1_type, player2_type, game.starting_player, game.winner, len(game.moves),
        seed, game_id=game_id or database.next_game_id(conn), source=source, ai_depth=ai_depth)
    for move in game.moves:
        time_ms = move["move_time_ms"] if with_times else None
        if not database.insert_move(conn, game_id, move["move_number"], move["player"],
                                    move["column"], move["row"], time_ms):
            raise sqlite3.IntegrityError(f"move {move['move_number']} of game {game_id} was rejected")
    return game_id


def save_human_game(game, computer, db_path=database.DB_PATH):
    """Save a finished game of a person (player 1) against a Minimax computer player (player 2).

    The computer has no randomness, so the seed is stored as 0. Returns (game_id, warning).
    """
    return save_game(game, "Human", computer.name, 0, ai_depth=computer.depth, db_path=db_path)


def save_game(game, player1_type, player2_type, seed, source="human", ai_depth=None,
              db_path=database.DB_PATH):
    """Save a finished game played by a person.

    Returns (game_id, None), or (None, warning message) if the database could not be
    opened or the save failed. It never raises, so the game keeps working.
    """
    conn = None
    try:
        conn = database.create_database(db_path)
        game_id = store_game(conn, game, player1_type, player2_type, seed, source, ai_depth)
        conn.commit()
        return game_id, None
    except (sqlite3.Error, OSError) as error:
        if conn is not None:
            conn.rollback()
        return None, f"Warning: the game was not saved to the database ({error})."
    finally:
        if conn is not None:
            conn.close()
