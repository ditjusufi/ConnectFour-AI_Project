-- Connect Four project database schema (SQLite)
-- One row per game. source says where the game comes from:
--   'baseline' = Week 2 synthetic games (game_id 1-200)
--   'match'    = Week 3 AI matches (run_matches.py, game_id 1001 and up)
--   'human'    = games played by a person in the GUI or terminal (game_id 1001 and up)
--   'eval'     = Week 4 evaluation games (eval_matches.py, game_id 1001 and up)
--   'experiment' = Week 5 experiment games (experiment/, game_id 1001 and up)

CREATE TABLE IF NOT EXISTS games (
    game_id         INTEGER PRIMARY KEY,
    player1_type    TEXT    NOT NULL,
    player2_type    TEXT    NOT NULL,
    starting_player INTEGER NOT NULL CHECK (starting_player IN (1, 2)),
    winner          INTEGER NOT NULL CHECK (winner IN (0, 1, 2)),   -- 0 = draw
    num_moves       INTEGER NOT NULL CHECK (num_moves >= 0 AND num_moves <= 42),
    seed            INTEGER NOT NULL,
    created_at      TEXT    NOT NULL,
    source          TEXT    NOT NULL DEFAULT 'baseline' CHECK (source IN ('baseline', 'match', 'human', 'eval', 'experiment')),
    ai_depth        INTEGER CHECK (ai_depth IS NULL OR ai_depth >= 1)            -- empty for non-AI games
);

-- One row per move in a game.
CREATE TABLE IF NOT EXISTS moves (
    move_id       INTEGER PRIMARY KEY,
    game_id       INTEGER NOT NULL REFERENCES games (game_id) ON DELETE CASCADE,
    move_number   INTEGER NOT NULL CHECK (move_number >= 1 AND move_number <= 42),
    player        INTEGER NOT NULL CHECK (player IN (1, 2)),
    column_played INTEGER NOT NULL CHECK (column_played BETWEEN 0 AND 6),
    row_landed    INTEGER NOT NULL CHECK (row_landed BETWEEN 0 AND 5),
    move_time_ms  REAL CHECK (move_time_ms IS NULL OR move_time_ms >= 0),     -- empty for human moves
    UNIQUE (game_id, move_number)
);

-- Week 5: method name and search depth of both players of an experiment game.
-- player 1 plays disc 1 (X), player 2 disc 2 (O). depth is empty for RulePlayer and RandomPlayer.
CREATE TABLE IF NOT EXISTS experiment_games (
    game_id     INTEGER PRIMARY KEY REFERENCES games (game_id) ON DELETE CASCADE,
    stage       TEXT    NOT NULL CHECK (stage IN ('tournament', 'vs_random')),
    opening_id  INTEGER,                        -- empty for games against RandomPlayer
    method1     TEXT    NOT NULL,               -- e.g. 'Minimax d4' or 'RulePlayer'
    depth1      INTEGER CHECK (depth1 IS NULL OR depth1 >= 1),
    method2     TEXT    NOT NULL,
    depth2      INTEGER CHECK (depth2 IS NULL OR depth2 >= 1)
);

-- Cleaned positions from the UCI Connect-4 dataset.
-- board_string has 42 digits (0 empty, 1 = 'x', 2 = 'o'), read row by row
-- from the TOP row (row 0) to the bottom row (row 5), the same format as board.py.
-- outcome is the result for player x (the first player) with perfect play.
CREATE TABLE IF NOT EXISTS uci_positions (
    position_id  INTEGER PRIMARY KEY,
    board_string TEXT NOT NULL UNIQUE CHECK (length(board_string) = 42),
    outcome      TEXT NOT NULL CHECK (outcome IN ('win', 'loss', 'draw'))
);
