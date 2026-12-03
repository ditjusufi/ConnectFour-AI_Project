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

Note: step 1 deletes and recreates only the baseline games (`source = 'baseline'`, game_id 1-200)
and their moves, so they never contain duplicate data. Week 3 match and human games and the
`uci_positions` table are kept, so the steps can be run again in any order.
Step 2 replaces all rows of `uci_positions` each time it runs.

The database file `data/connect_four.db` is not in git (see `.gitignore`), because the scripts
create it. The CSV files in `data/exports/` are in the repo so the dataset can be read without
running anything. To rebuild the database after cloning, run steps 1 and 2.

The tests and the test logs always use temporary databases and never change `data/connect_four.db`.

## Week 3: AI player and game window

**Week 3: Functional Prototype Development.** Adds the AI (`MinimaxPlayer`: minimax with
alpha-beta pruning, depth 4), one input check for every move (`validate_move`), a Pygame
game window and a first comparison of the AI against the two baseline players.

### Install Pygame

Pygame is in `requirements.txt`, so `pip install -r requirements.txt` installs it.
We use **pygame-ce** (the community edition). It is imported exactly like Pygame
(`import pygame`), and it has ready-made packages for Python 3.14, which the original
`pygame` package does not have yet. To install only Pygame:
```bash
pip install pygame-ce==2.5.8
```

### Commands (run from the project folder with the virtual environment active)

```bash
# Play in the game window: choose the opponent (Random, Rule, AI) and who starts, then click a column.
# Keys: R = restart, M = back to the start screen, Esc = quit.
python -m src.connect_four.gui

# Play in the terminal (now also against the AI)
python -m src.connect_four.play_terminal

# First results: MinimaxPlayer (depth 4) vs RandomPlayer and vs RulePlayer, 50 games each
# (also exports data/exports/week3_matches.csv; takes about 20 seconds)
python -m src.connect_four.run_matches

# Run all tests (Week 2 and Week 3)
python -m pytest -v

# Write the Week 3 test log (tests/Week3_Test_Log.csv)
python -m tests.run_week3_test_log
```

Every finished game from the window or the terminal is saved with `source = 'human'`.
If the database cannot be opened or saving fails, the game still works and a warning is shown.

### How a move works

1. The user clicks a column (window) or types a number (terminal).
2. `Game.play()` checks it with `validate_move()`; an invalid move shows a message and nothing changes.
3. The disc is dropped, and the game checks for a win or a draw.
4. The opponent (Random, Rule or AI) chooses a column. In the window this runs in the background,
   so "AI is thinking..." is shown and clicks are still answered. Its move is checked the same way.
5. The result is shown ("You win", "AI wins", "Draw", with the four winning discs highlighted),
   and the game and its moves are saved to the database.

### AI score function (constants at the top of `ai.py`)

For every window of 4 cells (horizontal, vertical, both diagonals):
own 3 + 1 empty = **+5**, own 2 + 2 empty = **+2**, opponent 3 + 1 empty = **-4**.
Each own disc in the centre column = **+3**. A win is worth 1,000,000 + the remaining depth,
so a faster win scores higher (and a loss is the negative). Columns are searched in the order
3, 2, 4, 1, 5, 0, 6 (centre first), which makes alpha-beta faster and breaks ties the same way every time.

## Week 4: Results, metrics and evaluation

**Week 4: Results, Metrics and Evaluation.** A full evaluation of the depth-4 AI.
The AI itself is not changed. All code is in `src/connect_four/evaluation/`, all results
(CSV tables and PNG graphs) are written to `results/week4/`. Fixed seeds are used everywhere,
so every run gives the same numbers (only the measured times change a little).

### Run everything with one command (about 3 minutes)

```bash
python -m src.connect_four.evaluation.run_week4
```

It runs these six steps in order (each step can also be run on its own):

| Step | Command | What it does |
|---|---|---|
| 1 | `python -m src.connect_four.evaluation.eval_matches` | 200 games AI vs RandomPlayer and 200 vs RulePlayer (100 each starts), saved with `source = 'eval'`; compared with the 200 baseline games from the database |
| 2 | `python -m src.connect_four.evaluation.puzzles` | 20 hand-made tactical puzzles (`data/puzzles.json`), solved by the AI, RulePlayer and RandomPlayer |
| 3 | `python -m src.connect_four.evaluation.eval_uci` | 3,000 UCI positions (stratified sample, seed 42): the AI's search score predicts win/loss/draw; baseline = always "win" |
| 4 | `python -m src.connect_four.evaluation.playtest` | summary of `data/playtest.csv` and of the human games against the AI |
| 5 | `python -m src.connect_four.evaluation.make_graphs` | draws the five graphs from the CSV files |
| 6 | `python -m src.connect_four.evaluation.kpi_summary` | runs the unit tests and checks every KPI (MET / NOT MET / NO DATA) |

Tests and test log:
```bash
python -m pytest -v
python -m tests.run_week4_test_log      # writes tests/Week4_Test_Log.csv
```

### Results (`results/week4/`)

| File | Content |
|---|---|
| `match_results.csv` | one row per match-up: wins, losses, draws, win rate (also by who started), illegal moves, game length, AI move times (average, median, 95th percentile, max, % under 1 s) |
| `ai_move_times.csv` | every AI move time of the evaluation games |
| `puzzle_results.csv` | one row per puzzle per player: chosen column, correct or not, % correct |
| `puzzle_summary.csv` | % solved per player, per category and overall |
| `uci_sample_ids.csv` | the 3,000 sampled `position_id`s |
| `uci_metrics.csv` | accuracy, precision, recall, F1 per class and macro F1, average time per position |
| `uci_confusion_matrix.csv` | confusion matrix of the AI and of the baseline |
| `uci_errors.csv` | 10 positions the AI got wrong (board, true and predicted outcome, score) |
| `playtest_summary.csv` | questionnaire averages and human games against the AI |
| `kpi_summary.csv` | every KPI with target, measured value and status |
| `1_win_rate.png` ... `5_uci_f1_per_class.png` | the five graphs |

### How to fill in the playtest file

1. Copy `data/playtest_template.csv` to `data/playtest.csv`.
2. Write one row per participant. Use only `P1`, `P2`, ... in the `participant` column -
   **no names or other personal data**, also not in the comment.
3. `games_played` and `games_won_by_human` are whole numbers (won ≤ played);
   `clarity_score`, `challenge_score` and `fun_score` are whole numbers from 1 to 5.
4. Run step 4 (or `run_week4`). Invalid rows are skipped with a message;
   empty rows are ignored. Without the file the summary says "No data".

## Data dictionary

**games** – one row per game.

| Column | Type | Meaning |
|---|---|---|
| game_id | INTEGER, primary key | 1-200 = baseline games, 1001 and up = match, human and eval games |
| player1_type | TEXT | `RulePlayer` (baseline), `MinimaxPlayer` (matches, eval) or `Human` |
| player2_type | TEXT | `RandomPlayer`, `RulePlayer` or `MinimaxPlayer` |
| starting_player | INTEGER (1, 2) | which player made the first move |
| winner | INTEGER (0, 1, 2) | 1 or 2 = that player won, 0 = draw |
| num_moves | INTEGER (0-42) | number of moves in the game (= rows in `moves`) |
| seed | INTEGER | random seed of the game (used by Random/RulePlayer) |
| created_at | TEXT | date and time the game was saved |
| source | TEXT | `baseline` (Week 2 synthetic), `match` (run_matches.py), `human` (window/terminal) or `eval` (Week 4 eval_matches.py) |
| ai_depth | INTEGER or empty | search depth of the MinimaxPlayer; empty for games without the AI |

**moves** – one row per move.

| Column | Type | Meaning |
|---|---|---|
| move_id | INTEGER, primary key | row number |
| game_id | INTEGER, foreign key → games | the game this move belongs to (deleted with the game) |
| move_number | INTEGER (1-42) | 1 = first move; unique together with game_id |
| player | INTEGER (1, 2) | who played the move |
| column_played | INTEGER (0-6) | column index (shown as 1-7 on screen) |
| row_landed | INTEGER (0-5) | row where the disc landed (0 = top) |
| move_time_ms | REAL or empty | how long the computer player took to choose; empty for human moves and baseline games |

**uci_positions** – cleaned UCI Connect-4 positions.

| Column | Type | Meaning |
|---|---|---|
| position_id | INTEGER, primary key | row number |
| board_string | TEXT (42 characters), unique | board read row by row from the top; 0 empty, 1 = x, 2 = o |
| outcome | TEXT | `win`, `loss` or `draw` for player x (the first player) with perfect play |

An existing Week 2 database gets the new columns (`source`, `ai_depth`, `move_time_ms`)
automatically the first time it is opened; old games become `source = 'baseline'`.
A Week 3 database is also upgraded automatically so that `source` accepts `'eval'`: SQLite cannot
change a CHECK rule, so the `games` table is copied into a new table with the new rule
(all rows and game_ids stay the same).

## Project structure

```
ConnectFour-AI_Project/
  data/
    schema.sql              SQLite schema (games, moves, uci_positions)
    connect_four.db         created by the scripts (not in git)
    raw/connect-4.data      original UCI file, unchanged (plus connect-4.names)
    exports/                CSV exports: games, moves, uci_positions, baseline_summary, week3_matches
    puzzles.json            20 hand-made tactical puzzles (Week 4)
    playtest_template.csv   empty playtest form; copy to playtest.csv and fill in
  src/connect_four/
    board.py                game logic (board, legal moves, drop, winner, draw, validate_move, printing)
    players.py              RandomPlayer and RulePlayer, make_player() for all player types
    ai.py                   MinimaxPlayer: minimax with alpha-beta pruning, score function
    game.py                 Game class (turns, checked moves, result) and save_game()
    database.py             create the database, insert, read, export CSV
    generate_games.py       200 games RulePlayer vs RandomPlayer (fixed seeds)
    uci_preprocess.py       download, check and clean the UCI dataset
    report.py               baseline results summary
    run_matches.py          Week 3 first results: AI vs Random and AI vs Rule
    gui.py                  Pygame game window
    play_terminal.py        human vs Random/Rule/AI in the terminal
    replay.py               replay one stored game move by move
    evaluation/             Week 4 evaluation
      metrics.py            win rate, median, percentile, confusion matrix, precision/recall/F1
      eval_matches.py       400 evaluation games + baseline comparison
      puzzles.py            tactical puzzle check and solver
      eval_uci.py           UCI position prediction
      playtest.py           playtest questionnaire and human games
      make_graphs.py        the five PNG graphs
      kpi_summary.py        KPI table
      run_week4.py          runs all of the above
  results/week4/            Week 4 CSV tables and PNG graphs
  tests/
    test_board.py, test_players.py, test_database.py, test_report.py      (Week 2)
    test_ai.py, test_validation.py, test_week3_database.py, test_gui.py   (Week 3)
    test_week4_metrics.py, test_week4_puzzles.py, test_week4_evaluation.py (Week 4)
    run_test_log.py         writes Week2_Test_Log.csv
    run_week3_test_log.py   writes Week3_Test_Log.csv
    run_week4_test_log.py   writes Week4_Test_Log.csv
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
