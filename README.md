# Connect Four with a Minimax AI

A Connect Four game you play in the browser against a computer opponent. The computer uses
Minimax search with alpha-beta pruning at three levels (Easy, Medium, Hard). The project also
tests the AI: matches, a tournament, tactical puzzles, the UCI Connect-4 dataset and a small
player questionnaire.

![The game in progress](docs/screenshots/2_in_progress_1366x768.png)

## Features

- Web game (Flask): choose a level and who starts; play with the mouse, touch or keys 1-7; the
  last move and the winning four are marked; a "How to play" popup and friendly error messages.
- A terminal version of the same game (`play_terminal.py`).
- The rules, the move checks and the game state are in one place (`board.py` and `game.py`). The
  web app and the terminal are thin layers on top.
- Every game is stored in SQLite (`data/schema.sql`) and can be replayed move by move.
- One evaluation runner with JSON configs and fixed seeds, so every run gives the same numbers.
- 199 pytest tests; every run writes `tests/test_log.csv`.

## Installation

You need Python 3 (tested with Python 3.14).

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m src.connect_four.setup
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.connect_four.setup
```

`setup` downloads the UCI Connect-4 dataset, checks its SHA-256 hash, builds
`data/connect_four.db`, generates the 200 baseline games and cleans the UCI data. You can run it
again safely. Without internet it tells you where to download the file by hand and where to put it.

## How to play

```bash
python -m src.connect_four.web.app
```

Open http://127.0.0.1:5000, choose a level and who starts, and click a column, or press 1-7.
Get four discs in a row (across, down or diagonally) before the computer does.

Other commands: `python -m src.connect_four.play_terminal` (play in the terminal) and
`python -m src.connect_four.replay --game 1` (replay a stored game).

## Tests

```bash
python -m pytest
```

The tests are grouped by area: rules, players, ai, validation, database, data, evaluation, web.
Each run writes `tests/test_log.csv` with the test id, area, description, expected value,
actual value, status (PASS / FAIL / SKIP) and date.

## Evaluation

```bash
python -m src.connect_four.evaluation.run --config configs/<name>.json
```

| Config | What it does | Time |
|---|---|---|
| `quick.json` | a small run on the demo data in `data/demo/` (no setup needed) | under 1 min (about 6 s) |
| `baseline_eval.json` | Minimax depth 4 against RandomPlayer and RulePlayer (200 games each), 20 puzzles, 3,000 UCI positions, questionnaire | about 1.5 min |
| `depth_experiment.json` | RulePlayer and Minimax depth 2, 4 and 6: tournament on 50 openings, games against RandomPlayer, puzzles, UCI, failure analysis | about 25 min |

Options: `--only tournament,puzzles`, `--depths 2 4 6`, `--games 200`, `--out results/test`.
`--final` runs the tests and builds `results/final/` (KPI table and copies of the main results)
from the last two full runs. Results are written to `results/<config name>/`.

## Main results

Full tables and graphs: [`results/final/`](results/final/). The KPI table is
[`results/final/kpi_final.csv`](results/final/kpi_final.csv).

- Minimax depth 4 won 200 of 200 games against RandomPlayer and 200 of 200 against RulePlayer,
  with 0 illegal moves.
- It solved all 20 tactical puzzles. RulePlayer solved 82.9% on average over 100 seeded tries.
- Tournament score: depth 6 78.7%, depth 4 66.5%, depth 2 52.8%, RulePlayer 2.0%.
- Median move time: Easy 1.1 ms, Medium 11.1 ms, Hard 94.6 ms. The slowest Hard move took 3.6 s.
- Predicting win/loss/draw from the search score worked poorly on the UCI positions (macro F1
  0.11, against 0.26 for always guessing "win"). A depth-4 score says little about the final result.
- Questionnaire: average score 4.56 out of 5, but only 3 players took part.

## Project structure

```
configs/                 evaluation configs (quick, baseline_eval, depth_experiment)
data/                    schema.sql, puzzles.json, openings.json, playtest.csv, uci_sample_ids.csv, demo/
docs/                    defects.md, regression_check.md, screenshots/, history/ (older weekly material)
results/final/           final KPI table, tables and graphs
src/connect_four/
  board.py, game.py      rules, move checks and game state
  ai.py, players.py      Minimax AI, RandomPlayer, RulePlayer and the three levels
  database.py            SQLite access
  setup.py               download, check and build all data
  web/                   Flask app (app.py, templates/, static/)
  play_terminal.py       terminal game
  evaluation/            the runner and its stages (matches, tournament, puzzles, uci, ...)
tests/                   pytest tests by area, conftest.py writes test_log.csv
```

## Data and privacy

The UCI Connect-4 dataset (CC BY 4.0) is downloaded by `setup` and is not stored in git. The
questionnaire in `data/playtest.csv` has no names, only participant codes (P1, P2, ...).

## AI-use disclosure

I designed the project and wrote the instructions, Claude Code wrote most of the code, and I ran
and verified everything.
