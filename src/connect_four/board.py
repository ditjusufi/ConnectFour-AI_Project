"""Connect Four game logic.

The board is a list of 6 rows, each row is a list of 7 cells.
    0 = empty, 1 = player 1, 2 = player 2
Row 0 is the TOP row and row 5 is the BOTTOM row.
Columns are 0-6 in the code, but shown to the user as 1-7.
A dropped disc falls to the lowest empty row of its column.
"""

ROWS = 6
COLS = 7
EMPTY = 0

# How each cell value is shown on screen.
SYMBOLS = {0: ".", 1: "X", 2: "O"}


def create_board():
    """Return a new empty 6x7 board."""
    return [[EMPTY] * COLS for _ in range(ROWS)]


def copy_board(board):
    """Return a copy of the board, so we can try a move without changing the original."""
    return [row[:] for row in board]


def is_valid_column(col):
    """True if col is an integer from 0 to 6."""
    return isinstance(col, int) and 0 <= col < COLS


def legal_moves(board):
    """Return the list of columns (0-6) that are not full.

    A column is full when its top cell (row 0) is taken.
    """
    return [col for col in range(COLS) if board[0][col] == EMPTY]


def drop_piece(board, col, player):
    """Drop a disc for `player` into column `col`.

    Changes the board and returns the row where the disc landed.
    Raises ValueError if the column is invalid or full.
    """
    if not is_valid_column(col):
        raise ValueError(f"Invalid column {col!r}: must be an integer from 0 to {COLS - 1}.")
    if player not in (1, 2):
        raise ValueError(f"Invalid player {player!r}: must be 1 or 2.")
    # Start at the bottom row and go up until we find an empty cell.
    for row in range(ROWS - 1, -1, -1):
        if board[row][col] == EMPTY:
            board[row][col] = player
            return row
    raise ValueError(f"Column {col} is full.")


def winning_cells(board):
    """Return the four (row, col) cells of a four in a row, or [] if there is none.

    Checks horizontal, vertical and both diagonal directions.
    """
    # Each direction is a (row step, column step).
    directions = [
        (0, 1),   # horizontal  -
        (1, 0),   # vertical    |
        (1, 1),   # diagonal    \  (down-right)
        (1, -1),  # diagonal    /  (down-left)
    ]
    for row in range(ROWS):
        for col in range(COLS):
            player = board[row][col]
            if player == EMPTY:
                continue
            for d_row, d_col in directions:
                end_row = row + 3 * d_row
                end_col = col + 3 * d_col
                # Skip if four cells in this direction would go off the board.
                if not (0 <= end_row < ROWS and 0 <= end_col < COLS):
                    continue
                cells = [(row + i * d_row, col + i * d_col) for i in range(4)]
                if all(board[r][c] == player for r, c in cells):
                    return cells
    return []


def check_winner(board):
    """Return 1 or 2 if that player has four in a row, otherwise 0."""
    cells = winning_cells(board)
    if not cells:
        return 0
    row, col = cells[0]
    return board[row][col]


def is_full(board):
    """True if there are no empty cells left."""
    return len(legal_moves(board)) == 0


def is_draw(board):
    """True if the board is full and nobody has won."""
    return is_full(board) and check_winner(board) == 0


def is_game_over(board):
    """True if someone has won or the board is full."""
    return check_winner(board) != 0 or is_full(board)


def validate_move(board, column):
    """Check a column chosen by a user or a player, numbered 1-7 as on screen.

    Returns (column index 0-6, None) if the move is allowed,
    or (None, error message) if it is not.
    """
    if is_game_over(board):
        return None, "The game is already over."
    if column is None or str(column).strip() == "":
        return None, "Please enter a column number from 1 to 7."
    text = str(column).strip()
    try:
        number = int(text)
    except ValueError:
        return None, f"'{text}' is not a number. Please enter a number from 1 to 7."
    if not 1 <= number <= COLS:
        return None, f"Column {number} is outside the board. Please choose a column from 1 to 7."
    if board[0][number - 1] != EMPTY:
        return None, f"Column {number} is full. Please choose another column."
    return number - 1, None


def board_to_string(board):
    """Return the board as a 42-character string of digits.

    Rows are read from top (row 0) to bottom (row 5), left to right.
    Example: an empty board is "000...0" (42 zeros).
    """
    return "".join(str(cell) for row in board for cell in row)


def board_from_string(text):
    """Inverse of board_to_string: turn a 42-character string back into a board."""
    if len(text) != ROWS * COLS:
        raise ValueError(f"Board string must have {ROWS * COLS} characters, got {len(text)}.")
    return [[int(text[row * COLS + col]) for col in range(COLS)] for row in range(ROWS)]


def format_board(board):
    """Return a readable text picture of the board, with columns numbered 1-7."""
    header = " " + " ".join(str(col + 1) for col in range(COLS))
    lines = [header]
    for row in board:
        lines.append("|" + " ".join(SYMBOLS[cell] for cell in row) + "|")
    lines.append("+" + "-" * (2 * COLS - 1) + "+")
    return "\n".join(lines)


def print_board(board):
    """Print the board (X = player 1, O = player 2, . = empty)."""
    print(format_board(board))
