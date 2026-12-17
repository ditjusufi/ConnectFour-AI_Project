"""Clean the UCI Connect-4 dataset (UCI id 26) and save it to the uci_positions table.

    python -m src.connect_four.uci_preprocess

The raw file data/raw/connect-4.data is downloaded by: python -m src.connect_four.setup

UCI board layout (from connect-4.names):
    - 42 attributes in the order a1, a2, ..., a6, b1, ..., g6, then the class.
    - The letter a-g is the board COLUMN (left to right).
    - The number 1-6 is the ROW counted from the BOTTOM (1 = bottom row).
    - Values: x = player x, o = player o, b = blank.
    - Class: win / loss / draw = the game result for player x (the first player)
      with perfect play from this position.

Our board format (board.py): row 0 is the TOP. So UCI row r (1-6) becomes our row 6 - r,
and UCI column letter number c (a=0 ... g=6) stays column c.
"""

import pandas as pd

from . import database
from .board import (COLS, ROWS, board_from_string, board_to_string, create_board,
                    format_board, has_floating_disc)

RAW_DATA_PATH = database.RAW_DIR / "connect-4.data"
COLUMN_LETTERS = "abcdefg"
CELL_NAMES = [f"{letter}{row}" for letter in COLUMN_LETTERS for row in range(1, ROWS + 1)]
ALL_COLUMN_NAMES = CELL_NAMES + ["outcome"]

CELL_MAPPING = {"x": 1, "o": 2, "b": 0}
OUTCOMES = ["win", "loss", "draw"]


def load_raw_data(raw_path=RAW_DATA_PATH):
    """Read the raw file (no header line) into a DataFrame with named columns."""
    return pd.read_csv(raw_path, header=None, names=ALL_COLUMN_NAMES, dtype=str)


def count_missing_values(df):
    """Return (number of empty/NaN cells, number of cells with an unexpected value)."""
    missing = int(df.isna().sum().sum())
    bad_cells = int((~df[CELL_NAMES].isin(CELL_MAPPING.keys()) & df[CELL_NAMES].notna()).sum().sum())
    bad_outcomes = int((~df["outcome"].isin(OUTCOMES) & df["outcome"].notna()).sum())
    return missing, bad_cells + bad_outcomes


def map_cells(df):
    """Return a copy where 'x' -> 1, 'o' -> 2, 'b' -> 0 in the 42 cell columns."""
    mapped = df.copy()
    for name in CELL_NAMES:
        mapped[name] = mapped[name].map(CELL_MAPPING)
    return mapped


def uci_row_to_board(cells):
    """Convert 42 cell values in UCI order (a1..a6, b1..b6, ...) to our 6x7 board.

    UCI cell <letter c><row r> goes to our board[6 - r][c] (row 0 = top).
    """
    board = create_board()
    for col in range(COLS):
        for uci_row in range(1, ROWS + 1):
            value = cells[col * ROWS + (uci_row - 1)]
            board[ROWS - uci_row][col] = int(value)
    return board


def disc_counts(board):
    """Return (number of player-1 discs, number of player-2 discs)."""
    cells = [cell for row in board for cell in row]
    return cells.count(1), cells.count(2)


def preprocess(raw_path=RAW_DATA_PATH, db_path=database.DB_PATH,
               export_path=database.EXPORT_DIR / "uci_positions.csv", verbose=True):
    """Run every cleaning step, save to uci_positions and export a CSV.

    Returns a dictionary with the numbers of each step (used by the tests).
    """
    say = print if verbose else (lambda *args, **kwargs: None)
    summary = {}

    df = load_raw_data(raw_path)
    summary["rows_loaded"], summary["columns_loaded"] = df.shape
    say("Step 1 - Load raw file")
    say(f"  File: {raw_path}")
    say(f"  Rows loaded: {df.shape[0]}, columns: {df.shape[1]} (42 cells + 1 outcome)")

    missing, unexpected = count_missing_values(df)
    summary["missing_values"], summary["unexpected_values"] = missing, unexpected
    say("Step 2 - Check for missing values")
    say(f"  Missing (empty) cells: {missing}")
    say(f"  Cells with a value other than x/o/b (or win/loss/draw): {unexpected}")
    if missing or unexpected:
        before = len(df)
        df = df.dropna()
        df = df[df[CELL_NAMES].isin(CELL_MAPPING.keys()).all(axis=1) & df["outcome"].isin(OUTCOMES)]
        say(f"  Removed {before - len(df)} rows with missing or unexpected values.")

    df = map_cells(df)
    say("Step 3 - Map symbols to numbers")
    say(f"  Mapping used: {CELL_MAPPING}  (x = player 1, o = player 2, b = empty)")
    value_counts = pd.Series(df[CELL_NAMES].values.ravel()).value_counts().sort_index()
    say("  Cell value counts after mapping: "
        + ", ".join(f"{value}: {count}" for value, count in value_counts.items()))

    boards = [uci_row_to_board(cells) for cells in df[CELL_NAMES].itertuples(index=False)]
    df["board_string"] = [board_to_string(board) for board in boards]
    floating = sum(has_floating_disc(board) for board in boards)
    summary["boards_with_floating_discs"] = floating
    say("Step 4 - Convert each row to a 6x7 board (row 0 = top, as in board.py)")
    say("  Rule: UCI cell <column letter a-g><row 1-6 from bottom> -> our board[6 - row][column]")
    first = df.iloc[0]
    non_blank = [f"{name}={'x' if first[name] == 1 else 'o'}" for name in CELL_NAMES if first[name] != 0]
    say(f"  Example, first row of the file: {', '.join(non_blank)}  outcome={first['outcome']}")
    say("  Converted board (X = x = 1, O = o = 2):")
    for line in format_board(boards[0]).splitlines():
        say("    " + line)
    say(f"  Board string: {first['board_string']}")
    say(f"  Gravity check over all {len(boards)} boards: {floating} boards have a disc above an empty cell"
        + (" -> orientation is correct." if floating == 0 else " -> CHECK ORIENTATION!"))

    duplicate_rows = int(df.duplicated(subset=CELL_NAMES + ["outcome"]).sum())
    df = df.drop_duplicates(subset=CELL_NAMES + ["outcome"]).reset_index(drop=True)
    conflicting = int(df.duplicated(subset=["board_string"], keep=False).sum())
    if conflicting:
        df = df.drop_duplicates(subset=["board_string"], keep=False).reset_index(drop=True)
    summary["duplicate_rows_removed"] = duplicate_rows
    summary["conflicting_rows_removed"] = conflicting
    summary["rows_after_cleaning"] = len(df)
    say("Step 5 - Remove exact duplicate rows")
    say(f"  Exact duplicate rows found and removed: {duplicate_rows}")
    say(f"  Rows with the same board but a different outcome (removed): {conflicting}")
    say(f"  Rows left: {len(df)}")

    counts = df["outcome"].value_counts()
    summary["outcome_counts"] = {outcome: int(counts.get(outcome, 0)) for outcome in OUTCOMES}
    say("Step 6 - Outcome counts (result for player x)")
    for outcome in OUTCOMES:
        count = summary["outcome_counts"][outcome]
        percent = 100 * count / len(df) if len(df) else 0.0
        say(f"  {outcome:<5} {count:>6}  ({percent:.2f}%)")

    pairs = [disc_counts(board_from_string(text)) for text in df["board_string"]]
    wrong = sum(1 for ones, twos in pairs if (ones, twos) != (4, 4))
    summary["boards_not_4_and_4"] = wrong
    say("Step 7 - Check disc counts")
    say(f"  Boards with exactly 4 x-discs and 4 o-discs (8 total): {len(pairs) - wrong}")
    say(f"  Boards with a different count: {wrong}")

    conn = database.create_database(db_path)
    database.insert_uci_positions(conn, list(zip(df["board_string"], df["outcome"])))
    summary["rows_saved"] = database.count_rows(conn, "uci_positions")
    if export_path is not None:
        database.export_table_to_csv(conn, "uci_positions", export_path)
    conn.close()
    say("Step 8 - Save")
    say(f"  Rows saved in uci_positions: {summary['rows_saved']}")
    if export_path is not None:
        say(f"  Exported: {export_path}")
    return summary


def main():
    if not RAW_DATA_PATH.exists():
        print(f"{RAW_DATA_PATH} is missing. Run: python -m src.connect_four.setup")
        return
    preprocess()


if __name__ == "__main__":
    main()
