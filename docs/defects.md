# Defects

Real defects found during the project, with the evidence for each one: what happened, how it
was found, the fix, and the retest. Every retest named here passed in the final run
(`tests/test_log.csv`, 2026-12-17).

Some faulty versions were fixed before they were committed. For those, git only shows the fix,
and the evidence is the fixed code together with the test that would fail on the old behaviour.
This is said in the row.

## Data and database

| # | What happened | How it was found | Fix | Retest |
|---|---|---|---|---|
| D1 | `requirements.txt` was saved as UTF-16 (it starts with the bytes `FF FE`). Git stored it as a binary file (`git show --stat f572106`: `requirements.txt Bin 0 -> 230 bytes`), and diffs of it could not be read. Not recorded. It shows in git: the file in `f572106` begins with `FF FE`. | Saved again as plain text in `d79a75a`. This week it was rewritten again without pygame-ce. | `file requirements.txt` shows `ASCII text`. The clean-copy setup in `docs/regression_check.md` was run with these requirements. |
| D2 | The CHECK rule on `games.source` only allowed the sources that existed when the database was made, so a database made in Week 3 refused the new `eval` games (Week 4), and a Week 4 database refused `experiment` games (Week 5). Reproduced this week: inserting an `eval` game into a table with the Week 3 rule gives `IntegrityError: CHECK constraint failed: source IN ('baseline', 'match', 'human')`. | When the Week 4 evaluation was added. The details were not recorded; the fix is in `38a0747`. | `allow_eval_source` (`38a0747`), now `update_source_check` in `database.py`. SQLite cannot change a CHECK rule, so the table is copied into a new table with the new rule. All rows and game_ids are kept. | `test_database.py::test_older_source_rule_is_widened_and_rows_are_kept[three_sources]` and `[four_sources]`; the real database was upgraded without losing a game. |
| D3 | Building the 200 baseline games again also deleted the cleaned UCI positions, because the whole database was rebuilt. | Week 2, fixed before the commit. Only the fix and its test are in git. | Only the baseline games are deleted and inserted again (`reset_game_tables` in `d79a75a`, now `delete_games(conn, "baseline")`). | Week 2 log `D05` (`docs/history/test_logs/Week2_Test_Log.csv`); `test_data.py::test_generating_again_keeps_uci_positions_and_other_games`. |
| D4 | Reading `data/exports/uci_positions.csv` with pandas turned the 42-digit board strings into numbers, which gave `OverflowError` (and would have dropped the leading zeros). | A Week 5 test that copies the UCI export into a test database. | The column is read as text: `dtype={"board_string": str}` (now in `demo.py`). | `test_data.py::test_demo_database_games_replay_correctly` and the quick run build the demo database from the CSV. |

## Evaluation

| # | What happened | How it was found | Fix | Retest |
|---|---|---|---|---|
| E1 | With a single seed, RulePlayer's puzzle score depended on luck. When it cannot win or block it plays a random column, so one lucky or unlucky seed changed its result per puzzle. | Week 4, fixed before the commit (`38a0747` already has `TRIES = 100`). | RulePlayer and RandomPlayer get 100 seeded tries (seeds 1000-1099), and the result is the average. Minimax has no randomness and gets 1 try. In `puzzle_results.csv` this shows as `varies (100 tries)`. This was already done when Week 4 was committed. | `test_evaluation.py::test_puzzle_results_are_the_same_every_run`; same puzzle numbers in `docs/regression_check.md`. |
| E2 | The failure analysis gave a wrong explanation when a Minimax method had already lost at its very first move (after the random opening). There was no "previous move" to blame. | Reading `failure_cases.csv` of the first Week 5 run. | A separate reason, `already lost at its first move`. | 25 such cases in `results/final/depth_experiment/failure_cases.csv`; `test_evaluation.py::test_quick_run_failure_cases_have_a_known_reason`. |

## Web app

| # | What happened | How it was found | Fix | Retest |
|---|---|---|---|---|
| W1 | On phones the error popup ("That column is full ...") covered the New game button. | Screenshot review at 390x844. | The popup is placed just above the board, over the row of hover discs (`placeToast` in `app.js`). | Layout check at 14 screen sizes (no overlap); `docs/screenshots/5_error_popup_*.png`. |
| W2 | The four winning discs were hard to see: they had a white ring on a lavender board with pastel discs. | Screenshot review of the win screen. | A dark ink outline (4 px, 5 px with reduced motion) and a pulse. | `docs/screenshots/4_win_*.png`. |
| W3 | A web test failed only when the computer started. The test's random player chose its first column from an empty board instead of the board after the computer's first move. This was a defect in the test, not in the app. | Running `pytest`. | The helper starts from `game["board"]`. | `test_web.py::test_ai_never_returns_an_illegal_column` (9 games, 3 of them with the computer starting). |
| W4 | On landscape phones (667x375) the side columns pushed the board off the screen. | Layout check script. | The 3-column layout is used only from 640 px wide. | Layout check: 667x375 and 844x390 pass in every state. |
| W5 | On wide screens the two buttons of the win card were stacked, because a rule meant for the side buttons (`width: 100%`) also matched them. | Screenshot review at 1366x768. | The rule is limited to `.actions .button`. | `docs/screenshots/4_win_1366x768.png`. |
| W6 | On touch screens a column stayed highlighted after a tap ("sticky hover"). | Testing with touch emulation. | The hover colour is only used with `@media (hover: hover)`. | Layout check with `has_touch` at the phone sizes. |
| W7 | New this week: the new header made the start screen 10-18 px too tall on landscape phones (844x390 and 667x375), so the page scrolled. | Layout check script, this week. | On screens lower than 560 px the start column uses the full width, and the title and spacing are smaller. | Layout check: 0 problems at 14 sizes × 6 states. |
| W8 | New this week: on phones the win confetti covered the text of the result card for about 4 seconds. | Screenshot review, this week (`4_win_390x844.png`). | The confetti is drawn under the card (`z-index: 3`), but still over the board. | `docs/screenshots/4_win_390x844.png`. |
