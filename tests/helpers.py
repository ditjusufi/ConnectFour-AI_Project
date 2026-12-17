"""Small helpers shared by the tests."""

from src.connect_four.ai import MinimaxPlayer
from src.connect_four.board import create_board, drop_piece
from src.connect_four.game import Game, save_game
from src.connect_four.players import RandomPlayer

DRAW_ROWS = ["1122112", "2211221"] * 3
SIX_EXAMPLES = (["win", "win", "win", "loss", "loss", "draw"], ["win", "win", "loss", "loss", "draw", "draw"])
CLASSES = ["win", "loss", "draw"]


def raised(function):
    """The name of the exception that function() raises, or 'no error'."""
    try:
        function()
    except Exception as error:
        return type(error).__name__
    return "no error"


def board_with(moves):
    """A board after dropping discs: moves is a list of (column 0-6, player)."""
    board = create_board()
    for col, player in moves:
        drop_piece(board, col, player)
    return board


def draw_board():
    """A full board (21 discs each) without four in a row."""
    return [[int(ch) for ch in row] for row in DRAW_ROWS]


def discs(board):
    return sum(cell != 0 for row in board for cell in row)


def first_open_column(board):
    return next(c for c in range(7) if board[0][c] == 0)


def finished_game_against(computer, time_ms=None):
    """A finished game: the person (player 1) always plays the first open column."""
    game = Game()
    while not game.is_over:
        if game.current_player == 1:
            game.play(first_open_column(game.board) + 1)
        else:
            game.play(computer.choose_move(game.board, 2) + 1, move_time_ms=time_ms)
    return game


def finished_ai_game():
    return finished_game_against(MinimaxPlayer(), time_ms=5.0)


def save_one_human_game(db_path):
    """Save one game of a person against RandomPlayer (seed 5)."""
    save_game(finished_game_against(RandomPlayer(seed=5)), "Human", "RandomPlayer", 5, db_path=db_path)


def source_counts(conn):
    return dict(conn.execute("SELECT source, COUNT(*) FROM games GROUP BY source").fetchall())
