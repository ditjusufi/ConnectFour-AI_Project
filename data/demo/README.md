# Demo data

A small part of the full data. It is kept in git so that the tests and the quick
evaluation (`configs/quick.json`) work without the full database.

| File | Content |
|---|---|
| `games.csv` | 20 baseline games of RulePlayer (player 1) against RandomPlayer: game_id 1-10 (RulePlayer starts) and 101-110 (RandomPlayer starts) |
| `moves.csv` | all 338 moves of these 20 games (`column_played` and `row_landed` count from 0, row 0 is the top row) |
| `uci_positions.csv` | 100 positions of the UCI Connect-4 dataset: a stratified sample (seed 42) with the original `position_id` |

The columns are the same as in the database tables (see `data/schema.sql`).
`board_string` has 42 digits, row by row from the top row: 0 empty, 1 = x (player 1), 2 = o (player 2).

Made from the full database with `python -m src.connect_four.demo`.
A database is built from these files with `build_demo_database()` in `src/connect_four/demo.py`.

The UCI positions come from the UCI Connect-4 dataset by John Tromp
(https://archive.ics.uci.edu/dataset/26/connect+4, licence CC BY 4.0).
