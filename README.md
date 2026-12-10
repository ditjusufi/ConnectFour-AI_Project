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

## Week 5: AI experiment and model comparison

**Week 5: AI Experiment and Model Comparison.** A controlled experiment that compares four methods
on exactly the same data and test cases: **RulePlayer** (non-AI baseline) and **MinimaxPlayer at
depth 2, 4 and 6** (depth 4 is the current AI). MinimaxPlayer itself is not changed: the same
score weights and move order, only the depth differs. All code is in `src/connect_four/experiment/`,
all results are written to `results/week5/`. Fixed seeds are used everywhere, so every run gives
the same games and numbers (only the measured move times change a little).

### Run everything with one command (about 25 minutes)

```bash
python -m src.connect_four.experiment.run_week5
```

It needs the database from steps 1 and 2 of the Startup (baseline games and UCI positions).
It runs, in order:

1. **Openings:** loads the 50 openings of `data/week5_openings.json` (made once with
   `python -m src.connect_four.experiment.openings`: 4 random moves each, seed 2025; duplicates and
   openings where a player can already win in one move are rejected).
2. **Round-robin tournament:** every pair of methods (6 pairs) plays each opening twice, once with
   each method moving next (100 games per pair, 600 in total). RulePlayer uses seed
   50,000 + 2 x opening id + game, so it plays the same way against every opponent.
3. **Games against RandomPlayer:** depth 2, 4 and 6 play 200 games each, with the same seeds and setup
   as Week 4 (100 each starts). RulePlayer vs RandomPlayer reuses the 200 Week 2 baseline games.
4. **Puzzles:** the 20 puzzles of `data/puzzles.json` (RulePlayer: 100 seeded tries, as in Week 4).
5. **UCI positions:** depth 2, 4 and 6 on the same 3,000 positions as Week 4
   (`results/week4/uci_sample_ids.csv`), same rule and threshold (+/-50); baseline = always "win".
   RulePlayer has no score, so it cannot predict outcomes ("not applicable").
6. **Tables, failure cases, model log and graphs**, then a short summary and the total time.

All new games are saved with `source = 'experiment'`; the method name and depth of both players are
stored in the `experiment_games` table. The run checks that every earlier game and move in the database
is unchanged and prints the result.

Tests and test log:
```bash
python -m pytest -v
python -m tests.run_week5_test_log      # writes tests/Week5_Test_Log.csv
```

### Results (`results/week5/`)

| File | Content |
|---|---|
| `comparison_table.csv` | one row per method, main metrics side by side: tournament score %, win rate vs RandomPlayer, puzzles solved %, UCI macro F1 and accuracy, move times (average, median, 95th percentile, max, % under 1 s) |
| `tournament_crosstable.csv` | score % of each method (row) against each other method (column), and its overall score % |
| `tournament_pairs.csv` | one row per pair: wins, losses, draws, win rate, score (win = 1, draw = 0.5), score % by who moved next, average game length |
| `vs_random_results.csv` | each method against RandomPlayer: wins, losses, draws, win rate (also by who started) |
| `raw_games.csv` | one row per game: methods, opening, who played X and moved first, seed, winner, all moves (columns 1-7) and move times |
| `puzzle_results.csv` / `puzzle_summary.csv` | one row per puzzle per method / % solved per method and category |
| `uci_metrics.csv` / `uci_confusion_matrix.csv` | accuracy, macro F1, F1 per class, time per position / confusion matrices |
| `move_times.csv` | move time statistics per method, over all its games |
| `failure_cases.csv` | every game a MinimaxPlayer lost or drew, with the losing move and the reason |
| `model_log.csv` | configuration of each method (depth, score weights, move order, seeds, UCI threshold) and the date and time of the run |
| `1_tournament_score.png` ... `4_strength_vs_speed.png` | tournament score, puzzles solved, median move time (log scale), strength vs speed |

**How the failure cases are explained:** for a lost game the moves are replayed. Going back from the end,
each move of the loser is checked with a depth-6 search: after this move, could the winner force a win?
The first move of that last losing stretch is the losing move. If the forced win was longer than the
loser's depth, the loser could not see the trap ("trap beyond its search depth"). Otherwise the loser
already saw that every move lost, so the real mistake came earlier, in a line longer than 6 plies
(or, at its first move, the opening had already decided the game).

## Web app

The game can also be played in the browser. The web app uses exactly the same Python code as the
Pygame window and the terminal game: `Game.play()` checks every move with `validate_move()`,
`MinimaxPlayer` chooses the computer's moves, and every finished game is saved with `save_game()`
(`source = 'human'`, with `ai_depth`). The Pygame and terminal versions still work as before.

### Start it (one command)

```bash
python -m src.connect_four.web.app
```

Then open **http://127.0.0.1:5000** in your browser. Stop the server with Ctrl+C.
Flask is in `requirements.txt` (`pip install -r requirements.txt`). Everything (fonts included)
is stored in the project, so it also works without an internet connection.

- Start screen: choose who goes first, then a level: **Easy** (depth 2), **Medium** (depth 4) or
  **Hard** (depth 6). The depths are the constant `DIFFICULTY_DEPTHS` at the top of
  `src/connect_four/web/app.py`, so they can be changed in one place.
- Click a column (or press keys 1-7) to drop a disc. You are coral, the computer is yellow.
- "New game" plays again at the same level, "Change difficulty" goes back to the start screen.
  The score counter (You / Computer / Draws) counts the games of this browser session.

### API

| Request | Body (JSON) | Answer |
|---|---|---|
| `POST /api/new-game` | `difficulty`: `easy` / `medium` / `hard`, `starter`: `you` / `computer` | `game_id`, `board`, `depth`, `status`; if the computer starts also its first move (`ai_column`, `ai_row`, `ai_move_ms`) |
| `POST /api/move` | `game_id`, `column` (1-7) | the new `board`, your move (`human_column`, `human_row`), the computer's answer (`ai_column`, `ai_row`, `ai_move_ms`), `status` (`playing`, `human_won`, `ai_won`, `draw`) and `winning_cells` (row, column; 0-based) |

The board is 6 rows (row 0 = top) of 7 cells: 0 empty, 1 you, 2 the computer.
Wrong input never crashes the server: a wrong or full column, a move after the game is over,
an unknown game id or a second move while the computer is still thinking returns status 400
with a clear message, for example `{"error": "Column 3 is full. Please choose another column."}`.

Tests and test log:
```bash
python -m pytest tests/test_web_app.py -v
python -m tests.run_week5_web_test_log      # writes tests/Week5_Web_Test_Log.csv
```

Screenshots (laptop and phone): `docs/web_screenshots/`.

## Data dictionary

**games** – one row per game.

| Column | Type | Meaning |
|---|---|---|
| game_id | INTEGER, primary key | 1-200 = baseline games, 1001 and up = match, human, eval and experiment games |
| player1_type | TEXT | `RulePlayer` (baseline), `MinimaxPlayer` (matches, eval) or `Human`; in experiment games the class of player 1 |
| player2_type | TEXT | `RandomPlayer`, `RulePlayer` or `MinimaxPlayer` |
| starting_player | INTEGER (1, 2) | which player made the first move |
| winner | INTEGER (0, 1, 2) | 1 or 2 = that player won, 0 = draw |
| num_moves | INTEGER (0-42) | number of moves in the game (= rows in `moves`) |
| seed | INTEGER | random seed of the game (used by Random/RulePlayer) |
| created_at | TEXT | date and time the game was saved |
| source | TEXT | `baseline` (Week 2 synthetic), `match` (run_matches.py), `human` (window/terminal), `eval` (Week 4 eval_matches.py) or `experiment` (Week 5) |
| ai_depth | INTEGER or empty | search depth of the MinimaxPlayer; empty for games without the AI. In an experiment game with two AIs it is player 1's depth (both depths are in `experiment_games`) |

**moves** – one row per move.

| Column | Type | Meaning |
|---|---|---|
| move_id | INTEGER, primary key | row number |
| game_id | INTEGER, foreign key → games | the game this move belongs to (deleted with the game) |
| move_number | INTEGER (1-42) | 1 = first move; unique together with game_id |
| player | INTEGER (1, 2) | who played the move |
| column_played | INTEGER (0-6) | column index (shown as 1-7 on screen) |
| row_landed | INTEGER (0-5) | row where the disc landed (0 = top) |
| move_time_ms | REAL or empty | how long the computer player took to choose; empty for human moves, baseline games and the 4 opening moves of a tournament game |

**experiment_games** – Week 5: one row per experiment game.

| Column | Type | Meaning |
|---|---|---|
| game_id | INTEGER, primary key, foreign key → games | the game (deleted with the game) |
| stage | TEXT | `tournament` or `vs_random` |
| opening_id | INTEGER or empty | id in `data/week5_openings.json`; empty for games against RandomPlayer |
| method1, method2 | TEXT | method of player 1 (X) and player 2 (O): `RulePlayer`, `Minimax d2`, `Minimax d4`, `Minimax d6` or `RandomPlayer` |
| depth1, depth2 | INTEGER or empty | search depth of player 1 and player 2; empty for RulePlayer and RandomPlayer |

**uci_positions** – cleaned UCI Connect-4 positions.

| Column | Type | Meaning |
|---|---|---|
| position_id | INTEGER, primary key | row number |
| board_string | TEXT (42 characters), unique | board read row by row from the top; 0 empty, 1 = x, 2 = o |
| outcome | TEXT | `win`, `loss` or `draw` for player x (the first player) with perfect play |

An existing Week 2 database gets the new columns (`source`, `ai_depth`, `move_time_ms`)
automatically the first time it is opened; old games become `source = 'baseline'`.
A Week 3 or Week 4 database is also upgraded automatically so that `source` accepts `'eval'` and
`'experiment'`: SQLite cannot change a CHECK rule, so the `games` table is copied into a new table
with the new rule (all rows and game_ids stay the same).

## Project structure

```
ConnectFour-AI_Project/
  data/
    schema.sql              SQLite schema (games, moves, experiment_games, uci_positions)
    connect_four.db         created by the scripts (not in git)
    raw/connect-4.data      original UCI file, unchanged (plus connect-4.names)
    exports/                CSV exports: games, moves, uci_positions, baseline_summary, week3_matches
    puzzles.json            20 hand-made tactical puzzles (Week 4)
    week5_openings.json     50 opening positions of the Week 5 tournament (moves and board)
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
    experiment/             Week 5 experiment
      methods.py            the four methods (RulePlayer, Minimax d2 / d4 / d6)
      openings.py           make, check and load the 50 openings
      games.py              tournament and vs-Random schedules, play and save the games
      game_metrics.py       pair results, cross table, results vs Random, move times, raw games
      positions.py          puzzles and UCI positions for every method
      failures.py           find and explain the games a MinimaxPlayer lost or drew
      graphs.py             the four PNG graphs
      run_week5.py          runs all of the above
    web/                    web app
      app.py                Flask API (new game, move) and the page; DIFFICULTY_DEPTHS
      templates/index.html  the page
      static/               style.css, app.js and the fonts (Fredoka, Nunito; SIL Open Font License)
  results/week4/            Week 4 CSV tables and PNG graphs
  results/week5/            Week 5 CSV tables and PNG graphs
  docs/web_screenshots/     screenshots of the web app
  tests/
    test_board.py, test_players.py, test_database.py, test_report.py      (Week 2)
    test_ai.py, test_validation.py, test_week3_database.py, test_gui.py   (Week 3)
    test_week4_metrics.py, test_week4_puzzles.py, test_week4_evaluation.py (Week 4)
    test_week5_experiment.py, test_web_app.py                               (Week 5)
    run_test_log.py         writes Week2_Test_Log.csv
    run_week3_test_log.py   writes Week3_Test_Log.csv
    run_week4_test_log.py   writes Week4_Test_Log.csv
    run_week5_test_log.py   writes Week5_Test_Log.csv
    run_week5_web_test_log.py writes Week5_Web_Test_Log.csv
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
