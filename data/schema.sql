-- Connect Four database (SQLite).
-- games.source says where a game comes from:
--   baseline    the 200 synthetic games RulePlayer vs RandomPlayer (game_id 1-200)
--   human       games played by a person in the web app or the terminal
--   eval        evaluation games of the "matches" stage (an AI method against a fixed opponent)
--   experiment  evaluation games of the "tournament" stage (see experiment_games)
--   match       first AI match results (no longer created, kept for older databases)

CREATE TABLE IF NOT EXISTS games (
    game_id         INTEGER PRIMARY KEY,
    player1_type    TEXT    NOT NULL,
    player2_type    TEXT    NOT NULL,
    starting_player INTEGER NOT NULL CHECK (starting_player IN (1, 2)),
    winner          INTEGER NOT NULL CHECK (winner IN (0, 1, 2)),
    num_moves       INTEGER NOT NULL CHECK (num_moves >= 0 AND num_moves <= 42),
    seed            INTEGER NOT NULL,
    created_at      TEXT    NOT NULL,
    source          TEXT    NOT NULL DEFAULT 'baseline' CHECK (source IN ('baseline', 'match', 'human', 'eval', 'experiment')),
    ai_depth        INTEGER CHECK (ai_depth IS NULL OR ai_depth >= 1)
);

CREATE TABLE IF NOT EXISTS moves (
    move_id       INTEGER PRIMARY KEY,
    game_id       INTEGER NOT NULL REFERENCES games (game_id) ON DELETE CASCADE,
    move_number   INTEGER NOT NULL CHECK (move_number >= 1 AND move_number <= 42),
    player        INTEGER NOT NULL CHECK (player IN (1, 2)),
    column_played INTEGER NOT NULL CHECK (column_played BETWEEN 0 AND 6),
    row_landed    INTEGER NOT NULL CHECK (row_landed BETWEEN 0 AND 5),
    move_time_ms  REAL CHECK (move_time_ms IS NULL OR move_time_ms >= 0),
    UNIQUE (game_id, move_number)
);

-- The methods of a tournament game, e.g. 'Minimax d4' (depth 4) or 'RulePlayer' (no depth).
CREATE TABLE IF NOT EXISTS experiment_games (
    game_id     INTEGER PRIMARY KEY REFERENCES games (game_id) ON DELETE CASCADE,
    stage       TEXT    NOT NULL CHECK (stage IN ('tournament', 'vs_random')),
    opening_id  INTEGER,
    method1     TEXT    NOT NULL,
    depth1      INTEGER CHECK (depth1 IS NULL OR depth1 >= 1),
    method2     TEXT    NOT NULL,
    depth2      INTEGER CHECK (depth2 IS NULL OR depth2 >= 1)
);

-- Cleaned UCI Connect-4 positions. board_string has 42 digits (0 empty, 1 = x, 2 = o), read row
-- by row from the top row, as in board.py. outcome is the result for x with perfect play.
CREATE TABLE IF NOT EXISTS uci_positions (
    position_id  INTEGER PRIMARY KEY,
    board_string TEXT NOT NULL UNIQUE CHECK (length(board_string) = 42),
    outcome      TEXT NOT NULL CHECK (outcome IN ('win', 'loss', 'draw'))
);
