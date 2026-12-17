"""MinimaxPlayer: minimax search with alpha-beta pruning at a fixed depth.

The AI looks `depth` moves ahead (its own and the opponent's, in turn).
Positions at the end of the search are rated by score_position(), using every window of
4 cells: 3 own discs and 1 empty cell score OWN_THREE_SCORE, 2 own discs and 2 empty cells
OWN_TWO_SCORE, 3 opponent discs and 1 empty cell OPPONENT_THREE_SCORE, and every own disc in
the centre column scores CENTER_DISC_SCORE. Columns are tried centre first (MOVE_ORDER), which
makes the pruning faster and breaks ties towards the centre.
"""

import math

from .board import COLS, DIRECTIONS, EMPTY, ROWS, check_winner, copy_board, drop_piece, legal_moves

DEFAULT_DEPTH = 4

WIN_SCORE = 1_000_000
OWN_THREE_SCORE = 5
OWN_TWO_SCORE = 2
OPPONENT_THREE_SCORE = -4
CENTER_DISC_SCORE = 3

CENTER_COLUMN = COLS // 2
MOVE_ORDER = [3, 2, 4, 1, 5, 0, 6]


def all_windows():
    """Return every line of 4 cells on the board (69 in total)."""
    windows = []
    for row in range(ROWS):
        for col in range(COLS):
            for d_row, d_col in DIRECTIONS:
                end_row, end_col = row + 3 * d_row, col + 3 * d_col
                if 0 <= end_row < ROWS and 0 <= end_col < COLS:
                    windows.append([(row + i * d_row, col + i * d_col) for i in range(4)])
    return windows


WINDOWS = all_windows()


def score_window(cells, player):
    """Score one window of 4 cell values for `player`."""
    own = cells.count(player)
    opponent = cells.count(3 - player)
    empty = cells.count(EMPTY)
    if own == 3 and empty == 1:
        return OWN_THREE_SCORE
    if own == 2 and empty == 2:
        return OWN_TWO_SCORE
    if opponent == 3 and empty == 1:
        return OPPONENT_THREE_SCORE
    return 0


def score_position(board, player):
    """Rate a board without a winner from the point of view of `player`."""
    score = CENTER_DISC_SCORE * sum(1 for row in range(ROWS) if board[row][CENTER_COLUMN] == player)
    for window in WINDOWS:
        score += score_window([board[r][c] for r, c in window], player)
    return score


def ordered_moves(board):
    """Legal columns in MOVE_ORDER (centre first)."""
    legal = legal_moves(board)
    return [col for col in MOVE_ORDER if col in legal]


def minimax(board, depth, alpha, beta, maximizing, player):
    """Return the score of `board` for `player`, searching `depth` more moves.

    maximizing is True when it is `player`'s turn to move on this board.
    A win scores WIN_SCORE + depth, so a win found earlier (more depth left) scores higher.
    """
    winner = check_winner(board)
    if winner == player:
        return WIN_SCORE + depth
    if winner != 0:
        return -(WIN_SCORE + depth)
    moves = ordered_moves(board)
    if not moves:
        return 0
    if depth == 0:
        return score_position(board, player)

    disc = player if maximizing else 3 - player
    best = -math.inf if maximizing else math.inf
    for col in moves:
        child = copy_board(board)
        drop_piece(child, col, disc)
        value = minimax(child, depth - 1, alpha, beta, not maximizing, player)
        if maximizing:
            best = max(best, value)
            alpha = max(alpha, best)
        else:
            best = min(best, value)
            beta = min(beta, best)
        if alpha >= beta:
            break
    return best


class MinimaxPlayer:
    """AI player: minimax with alpha-beta pruning at a fixed depth."""

    name = "MinimaxPlayer"

    def __init__(self, depth=DEFAULT_DEPTH):
        if isinstance(depth, bool) or not isinstance(depth, int) or depth < 1:
            raise ValueError(f"depth must be a whole number of at least 1, got {depth!r}.")
        self.depth = depth

    def choose_move(self, board, player):
        """Return the column (0-6) with the best minimax score for `player`."""
        moves = ordered_moves(board)
        if not moves:
            raise ValueError("No legal moves: the board is full.")
        best_col, best_score = moves[0], -math.inf
        alpha, beta = -math.inf, math.inf
        for col in moves:
            child = copy_board(board)
            drop_piece(child, col, player)
            score = minimax(child, self.depth - 1, alpha, beta, False, player)
            if score > best_score:
                best_col, best_score = col, score
            alpha = max(alpha, best_score)
        return best_col
