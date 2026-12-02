# ConnectFour-AI_Project
Connect Four game with an AI opponent – Intro to AI course project.

**Week 2: Dataset, Data Model, Baseline System.** This week has no AI (no minimax). It contains:
the game logic, two baseline players (random and rule-based), a SQLite database,
a synthetic dataset of 200 games, the cleaned UCI Connect-4 dataset, a baseline report and tests.

## Startup

Run every command from the project folder (`ConnectFour-AI_Project`).

### 1. Activate the virtual environment and install packages

Windows (PowerShell):
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If PowerShell blocks the script, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

macOS / Linux:
```bash
python3 -m venv .venv        # only if .venv does not exist yet on this computer
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run the project (same commands on every system, in this order)

```bash
# 1. Build the database and generate the 200 synthetic games (also exports games.csv, moves.csv)
python -m src.connect_four.generate_games

# 2. Download (first time only) and preprocess the UCI Connect-4 dataset (exports uci_positions.csv)
python -m src.connect_four.uci_preprocess

# 3. Show the baseline report (also saves data/exports/baseline_summary.csv)
python -m src.connect_four.report

# 4. Replay one game move by move, to check it by hand
python -m src.connect_four.replay --game 1

# 5. Play against RandomPlayer or RulePlayer in the terminal
python -m src.connect_four.play_terminal

# 6. Run the tests
python -m pytest -v

# 7. Write the test log (tests/Week2_Test_Log.csv)
python -m tests.run_test_log
```

Note: step 1 deletes and recreates only the `games` and `moves` tables, so they never contain
duplicate data. The `uci_positions` table is kept, so steps 1 and 2 can be run again in any order.
Step 2 replaces all rows of `uci_positions` each time it runs.

The database file `data/connect_four.db` is not in git (see `.gitignore`), because the scripts
create it. The CSV files in `data/exports/` are in the repo so the dataset can be read without
running anything. To rebuild the database after cloning, run steps 1 and 2.

The tests and the test log always use temporary databases and never change `data/connect_four.db`.

## Project structure

```
ConnectFour-AI_Project/
  data/
    schema.sql              SQLite schema (games, moves, uci_positions)
    connect_four.db         created by the scripts
    raw/connect-4.data      original UCI file, unchanged (plus connect-4.names)
    exports/                CSV exports: games, moves, uci_positions, baseline_summary
  src/connect_four/
    board.py                game logic (board, legal moves, drop, winner, draw, printing)
    players.py              RandomPlayer and RulePlayer (no search, no AI)
    database.py             create the database, insert, read, export CSV
    generate_games.py       200 games RulePlayer vs RandomPlayer (fixed seeds)
    uci_preprocess.py       download, check and clean the UCI dataset
    report.py               baseline results summary
    play_terminal.py        human vs baseline player in the terminal
    replay.py               replay one stored game move by move
  tests/
    test_board.py, test_players.py, test_database.py, test_report.py
    run_test_log.py         runs the main cases and writes Week2_Test_Log.csv
    Week2_Test_Log.csv
  pytest.ini                lets pytest find the src package
  requirements.txt
```

## Design notes

- **Board:** 6 rows x 7 columns, `0` empty, `1` player 1 (X), `2` player 2 (O). Row 0 is the top.
  Columns are 0-6 in the code and in the database, and 1-7 on screen.
- **RulePlayer:** (1) win in one move if possible, (2) otherwise block the opponent's win in one move,
  (3) otherwise a seeded random legal move. With several winning/blocking columns it takes the lowest one.
- **Synthetic games:** player 1 is always RulePlayer and player 2 always RandomPlayer;
  `starting_player` says who moved first (games 1-100: RulePlayer, games 101-200: RandomPlayer).
  Game *i* uses seed 42 + *i*, so every run creates the same 200 games.
- **UCI data:** stored as one 42-character `board_string` instead of 42 columns. It is simpler,
  it makes the `UNIQUE` duplicate check one column, and it converts directly back to a board
  with `board_from_string`. The string is read row by row from the top row, the same format as `board.py`.
  In the UCI file, `a`-`g` are the columns and `1`-`6` the rows counted from the **bottom**,
  so UCI cell `<column><row>` becomes our `board[6 - row][column]`. `x` = 1, `o` = 2, `b` = 0.
  The outcome (`win`/`loss`/`draw`) is the result for player x (the first player) with perfect play.
