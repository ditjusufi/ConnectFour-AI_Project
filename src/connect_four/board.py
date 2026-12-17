"""Connect Four rules on a plain board.

The board is a list of 6 rows of 7 cells: 0 = empty, 1 = player 1, 2 = player 2.
Row 0 is the top row and row 5 the bottom row. Columns are 0-6 in the code and 1-7 on screen.
A dropped disc falls to the lowest empty cell of its column.
"""

ROWS = 6
COLS = 7
EMPTY = 0
SYMBOLS = {0: ".", 1: "X", 2: "O"}
DIRECTIONS = [(0, 1), (1, 0), (1, 1), (1, -1)]


def create_board():
    """Return a new empty board."""
    return [[EMPTY] * COLS for _ in range(ROWS)]


def copy_board(board):
    """Return a copy of the board, so a move can be tried without changing the original."""
    return [row[:] for row in board]


def is_valid_column(col):
    """True if col is an integer from 0 to 6."""
    return isinstance(col, int) and 0 <= col < COLS


def legal_moves(board):
    """Columns (0-6) that are not full."""
    return [col for col in range(COLS) if board[0][col] == EMPTY]


def drop_piece(board, col, player):
    """Drop a disc of `player` into column `col` and return the row where it lands.

    Raises ValueError if the column or the player is not valid, or the column is full.
    """
    if not is_valid_column(col):
        raise ValueError(f"Invalid column {col!r}: must be an integer from 0 to {COLS - 1}.")
    if player not in (1, 2):
        raise ValueError(f"Invalid player {player!r}: must be 1 or 2.")
    for row in range(ROWS - 1, -1, -1):
        if board[row][col] == EMPTY:
            board[row][col] = player
            return row
    raise ValueError(f"Column {col} is full.")


def winning_cells(board):
    """The four (row, col) cells of a four in a row, or [] if there is none."""
    for row in range(ROWS):
        for col in range(COLS):
            player = board[row][col]
            if player == EMPTY:
                continue
            for d_row, d_col in DIRECTIONS:
                end_row, end_col = row + 3 * d_row, col + 3 * d_col
                if not (0 <= end_row < ROWS and 0 <= end_col < COLS):
                    continue
                cells = [(row + i * d_row, col + i * d_col) for i in range(4)]
                if all(board[r][c] == player for r, c in cells):
                    return cells
    return []


def check_winner(board):
    """1 or 2 if that player has four in a row, otherwise 0."""
    cells = winning_cells(board)
    if not cells:
        return 0
    row, col = cells[0]
    return board[row][col]


def is_full(board):
    """True if there are no empty cells left."""
    return not legal_moves(board)


def is_draw(board):
    """True if the board is full and nobody has won."""
    return is_full(board) and check_winner(board) == 0


def is_game_over(board):
    """True if someone has won or the board is full."""
    return check_winner(board) != 0 or is_full(board)


def has_floating_disc(board):
    """True if a disc has an empty cell below it, which cannot happen in a real game."""
    return any(board[row][col] != EMPTY and board[row + 1][col] == EMPTY
               for col in range(COLS) for row in range(ROWS - 1))


def validate_move(board, column):
    """Check a column typed or clicked by a user, numbered 1-7 as on screen.

    Returns (column index 0-6, None) if the move is allowed, or (None, error message).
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
    """The board as 42 digits, read row by row from the top row."""
    return "".join(str(cell) for row in board for cell in row)


def board_from_string(text):
    """Turn a 42-digit string from board_to_string back into a board."""
    if len(text) != ROWS * COLS:
        raise ValueError(f"Board string must have {ROWS * COLS} characters, got {len(text)}.")
    return [[int(text[row * COLS + col]) for col in range(COLS)] for row in range(ROWS)]


def board_to_rows(board):
    """The board as 6 strings of '.', 'X' and 'O', top row first."""
    return ["".join(SYMBOLS[cell] for cell in row) for row in board]


def board_from_rows(rows):
    """Turn 6 strings of '.', 'X' and 'O' back into a board."""
    values = {symbol: value for value, symbol in SYMBOLS.items()}
    return [[values[symbol] for symbol in row] for row in rows]


def format_board(board):
    """A text picture of the board with the columns numbered 1-7."""
    lines = [" " + " ".join(str(col + 1) for col in range(COLS))]
    lines += ["|" + " ".join(SYMBOLS[cell] for cell in row) + "|" for row in board]
    lines.append("+" + "-" * (2 * COLS - 1) + "+")
    return "\n".join(lines)
