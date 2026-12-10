"""The 50 opening positions of the tournament (data/week5_openings.json).

    python -m src.connect_four.experiment.openings

Each opening is 4 random moves (2 per player, X first) made with a fixed seed, so the
file is the same every time. Moves are columns 1-7 as on screen. An opening is rejected
if its board was already made (duplicate) or if a player already has three in a row
with a playable fourth cell (a win in one move).
After an opening it is X's turn (player 1), the player that "moves next".
"""

import json
import random

from ..board import COLS, board_to_string, create_board, drop_piece, legal_moves
from ..database import DATA_DIR
from ..players import winning_columns

OPENINGS_PATH = DATA_DIR / "week5_openings.json"
NUMBER_OF_OPENINGS = 50
MOVES_PER_OPENING = 4
OPENINGS_SEED = 2025
SYMBOLS = {0: ".", 1: "X", 2: "O"}


def play_opening(moves):
    """Play the moves (columns 1-7, X first) on an empty board and return the board."""
    board = create_board()
    for i, column in enumerate(moves):
        if not isinstance(column, int) or not 1 <= column <= COLS or column - 1 not in legal_moves(board):
            raise ValueError(f"move {i + 1} ({column!r}) is not a legal column")
        drop_piece(board, column - 1, 1 if i % 2 == 0 else 2)
    return board


def board_rows(board):
    return ["".join(SYMBOLS[cell] for cell in row) for row in board]


def has_open_three(board):
    """True if a player has three in a row with a playable fourth cell."""
    return any(winning_columns(board, player) for player in (1, 2))


def generate_openings(count=NUMBER_OF_OPENINGS, seed=OPENINGS_SEED):
    """Make `count` different openings. Returns (openings, {reason: number rejected})."""
    rng = random.Random(seed)
    openings, seen = [], set()
    rejected = {"duplicate": 0, "three in a row": 0}
    while len(openings) < count:
        board, moves = create_board(), []
        for i in range(MOVES_PER_OPENING):
            column = rng.choice(legal_moves(board))
            drop_piece(board, column, 1 if i % 2 == 0 else 2)
            moves.append(column + 1)
        key = board_to_string(board)
        if key in seen:
            rejected["duplicate"] += 1
        elif has_open_three(board):
            rejected["three in a row"] += 1
        else:
            seen.add(key)
            openings.append({"id": len(openings) + 1, "moves": moves, "board": board_rows(board)})
    return openings, rejected


def opening_problems(openings):
    """Return a list of problems (an empty list means every opening is valid and unique)."""
    problems, seen = [], set()
    for opening in openings:
        name = f"opening {opening.get('id')}"
        if len(opening.get("moves", [])) != MOVES_PER_OPENING:
            problems.append(f"{name}: must have {MOVES_PER_OPENING} moves")
            continue
        try:
            board = play_opening(opening["moves"])
        except ValueError as error:
            problems.append(f"{name}: {error}")
            continue
        if board_rows(board) != opening.get("board"):
            problems.append(f"{name}: the stored board does not match the moves")
        if has_open_three(board):
            problems.append(f"{name}: a player already has three in a row with a playable fourth cell")
        if board_to_string(board) in seen:
            problems.append(f"{name}: duplicate of an earlier opening")
        seen.add(board_to_string(board))
    ids = [opening.get("id") for opening in openings]
    if len(set(ids)) != len(ids):
        problems.append("opening ids are not unique")
    return problems


def save_openings(openings, path=OPENINGS_PATH, seed=OPENINGS_SEED):
    """Write the file with one opening per line, so it is easy to read."""
    lines = ",\n    ".join(json.dumps(opening) for opening in openings)
    text = (f'{{\n  "seed": {seed},\n  "moves_per_opening": {MOVES_PER_OPENING},\n'
            f'  "openings": [\n    {lines}\n  ]\n}}\n')
    path.write_text(text, encoding="utf-8")


def load_openings(path=OPENINGS_PATH):
    """Read the openings, or make and save them if the file does not exist yet.

    Raises ValueError if any opening is invalid, because every method must get the same valid set.
    """
    if not path.exists():
        save_openings(generate_openings()[0], path)
    openings = json.loads(path.read_text(encoding="utf-8"))["openings"]
    problems = opening_problems(openings)
    if problems:
        raise ValueError("Invalid openings: " + "; ".join(problems))
    return openings


def main():
    openings, rejected = generate_openings()
    save_openings(openings)
    print(f"Saved {len(openings)} openings to {OPENINGS_PATH} (seed {OPENINGS_SEED})")
    print(f"Rejected: {rejected['duplicate']} duplicates, {rejected['three in a row']} with three in a row")


if __name__ == "__main__":
    main()
