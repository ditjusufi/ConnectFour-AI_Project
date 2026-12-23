# Connect Four AI

A Connect Four game where you play against the computer. The computer uses minimax search with alpha-beta pruning. It has three levels, so it works for beginners and for stronger players.

![Game screenshot](docs/screenshots/2_in_progress_1366x768.png)

## Features

- Web app that works on a laptop and a phone
- Three levels: Easy (depth 2), Medium (depth 4), Hard (depth 6)
- Every move is checked, with friendly error messages
- Games are saved in a SQLite database
- One command to run the full evaluation
- 198 automatic tests

## Installation

You need Python 3.10 or newer. Tested on Windows with Python 3.14.

Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.connect_four.setup
```

macOS or Linux (not tested yet):

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.connect_four.setup
```

The setup script downloads the UCI Connect-4 dataset and builds the database. You only need to run it once.

## How to play

```
python -m src.connect_four.web.app
```

Open http://127.0.0.1:5000 in your browser. Choose a level, choose who starts, and click a column to drop a disc. You can also use the keys 1 to 7.

There is also a simple terminal version:

```
python -m src.connect_four.play_terminal
```

## Tests

```
pytest
```

The results are saved in `tests/test_log.csv`.

## Evaluation

```
python -m src.connect_four.evaluation.run --config configs/quick.json
```

Configs:

- `quick.json`: a short run for a demo (a few seconds)
- `baseline_eval.json`: the AI against the random and rule players
- `depth_experiment.json`: compares depths 2, 4 and 6 with the rule player

## Main results

- At depth 4, the AI won 100% of games against both non-AI players, with 0 illegal moves
- The AI solved 20 of 20 puzzles, the rule player 82.9%
- Deeper is stronger but slower: median move 1 ms (Easy), 11 ms (Medium), 95 ms (Hard)

All final results are in `results/final/`.

## Project structure

```
src/connect_four/   game, rules, AI, players, database, setup
  web/              the web app
  evaluation/       the evaluation runner
configs/            evaluation settings
data/               schema, puzzles, openings, demo data
tests/              automatic tests
docs/               screenshots, defects, regression check
results/final/      final results and graphs
```

## Data and privacy

The game data is created by the program, and the UCI Connect-4 dataset is public. The project does not use any personal data.

## AI use

I designed the project and wrote the instructions. Claude Code wrote most of the code. I ran and checked all the code and results myself.

## Author

Dita Jusufi, South East European University
