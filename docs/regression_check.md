# Regression check (final retest, 2026-12-17)

The code was reorganised this week (one evaluation package, JSON configs, cleaner modules). The
AI, the score weights, the rules and the seeds were not changed. This check shows that the
results did not change either.

## What was compared

Before any change (step 0) two sets of old results were kept outside the project:

- **committed**: the `results/week4` and `results/week5` files of the last commit (`5b46c10`);
- **old code**: the same evaluations run again with the old code on 2026-12-17, just before the
  changes started.

After the changes, `configs/baseline_eval.json` (the Week 4 evaluation) and
`configs/depth_experiment.json` (the Week 5 experiment) were run on the same database. Every
value was compared row by row, **except move times**, which depend on the computer and its load.

Some names changed, so they were mapped before comparing:

| Old | New |
|---|---|
| `AI vs Random`, `AI vs Rule`, `Rule vs Random (baseline)` | `Minimax d4 vs RandomPlayer`, `Minimax d4 vs RulePlayer`, `RulePlayer vs RandomPlayer (baseline)` |
| `MinimaxPlayer`, `MinimaxPlayer depth 4` | `Minimax d4` |
| `player`, `player_a`, `player_b` | `method`, `opponent` |
| `win_rate_a_starts_pct`, `win_rate_b_starts_pct`, `win_rate_random_starts_pct` | `win_rate_method_starts_pct`, `win_rate_opponent_starts_pct` |
| `uci_metrics.csv` with one row per class (Week 4) | one row per model (`precision_win`, `f1_draw`, `macro_f1`, ...) |
| `uci_errors.csv` column `ai_prediction` | `prediction` (and a new `model` column) |
| `vs_random_results.csv` (Week 5) | the RandomPlayer rows of `match_results.csv` |
| failure stage `vs_random` | `matches` |

Games get new game_ids in every run, so games and failure cases were matched by stage, seed,
players and opening, and their whole move lists were compared.

## Result

| Check | Rows | Values compared | Committed | Old code |
|---|---|---|---|---|
| Matches (Minimax d4 vs Random, vs Rule, Rule vs Random) | 3 | 39 | same | same |
| Puzzles, per puzzle and method | 60 | 300 | same | same |
| Puzzle summary per category | 24 | 48 | same | same |
| UCI metrics (Minimax d4 and the "always win" baseline) | 2 | 34 | same | same |
| UCI confusion matrix | 6 | 18 | same | same |
| UCI errors (10 example positions) | 10 | 50 | same | same |
| UCI sample ids | 3000 | 3000 | same | same |
| Playtest summary | 13 | 13 | 4 different (see below) | same |
| Week 4 games move by move, from the database before Week 6 | 400 | 1600 | same | same |
| Comparison table (all non-time columns) | 4 | 36 | same | same |
| Tournament pairs | 6 | 66 | same | same |
| Tournament cross table | 4 | 24 | same | same |
| Games vs RandomPlayer per method | 4 | 32 | same | same |
| Puzzles, per puzzle and method | 80 | 400 | same | same |
| Puzzle summary per category | 32 | 64 | same | same |
| UCI metrics (depth 2, 4, 6, baseline, RulePlayer) | 5 | 35 | same | same |
| UCI confusion matrix | 12 | 36 | same | same |
| Week 5 games move by move (tournament, matches, baseline) | 1400 | 5600 | same | same |
| Failure cases (reason and explanation text included) | 315 | 3150 | same | same |
| Baseline, match and human games still in the database | 314 | 3140 | same | - |

The first nine rows are the Week 4 checks (`baseline_eval`), the next ten the Week 5 checks
(`depth_experiment`). No row was missing and no value differed, except:

- **Playtest summary against the committed Week 4 file**: 4 values in the `database` section
  differ (games against the computer 5 → 12, computer wins 5 → 11, human wins 0 → 1, median
  computer move time 29.59 → 27.08 ms). These count the human games stored in the database, and
  7 more human games were played after the Week 4 commit. The old code run at step 0 gives the
  same numbers as the new code, so the code did not cause this. The questionnaire values
  (average score 4.56 / 5) are the same.

The new code also writes some files and columns that did not exist before (for example
`win_rate_vs_rule_pct`, the `illegal_moves` column of the tournament pairs, the "not applicable"
UCI rows for RulePlayer and RandomPlayer, and `match_results.csv` in the depth experiment). They
were not part of the comparison.

## Move times (not compared, for information)

Median and slowest move in the depth experiment, in ms:

| Method | Committed median | Old code median | New median | Committed slowest | Old code slowest | New slowest |
|---|---|---|---|---|---|---|
| RulePlayer | 0.36 | 0.36 | 0.29 | 2.2 | 4.6 | 1.3 |
| Minimax d2 | 1.24 | 1.31 | 1.13 | 7.6 | 8.6 | 7.5 |
| Minimax d4 | 12.12 | 12.38 | 11.14 | 152 | 120 | 132 |
| Minimax d6 | 98.51 | 104.80 | 94.64 | 3234 | 3249 | 3590 |

The number of timed moves is the same in all three runs (2358, 4539, 4346 and 4273), so the
same moves were timed. The medians are within about 10%. The slowest move changes more from run
to run, because it is one single move and depends on what else the computer was doing.

## Clean-state setup

The project was copied to an empty folder without `.venv`, `.git`, `data/connect_four.db`,
`data/raw/`, `data/exports/` and `results/`. In the copy:

1. A new virtual environment was made with Python 3.14.7 and `pip install -r requirements.txt`
   finished without errors.
2. `python -m src.connect_four.setup` downloaded the zip from the UCI repository (399,857 bytes),
   decompressed `connect-4.data` (5,968,100 bytes), found the correct SHA-256, built the
   database, generated the 200 baseline games and saved 67,557 UCI positions (15 s).
3. Running setup a second time found the file already there with the correct hash, downloaded
   nothing and built the same database again.
4. The 200 baseline games, their 3,629 moves and the 67,557 UCI positions were identical to the
   ones in the main project database.
5. `pytest`: 198 passed, 1 skipped. `configs/quick.json` finished in 4 s.
6. Without internet (tested with an address that refuses the connection), setup stops at
   step 1 and explains where to download the zip by hand and where to put it.

## Tests in the main project

`python -m pytest`: 198 passed, 0 failed, 1 skipped (the optional comparison with sklearn,
which is not installed). Details per test are in `tests/test_log.csv`.
