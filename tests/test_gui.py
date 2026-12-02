"""Week 3 tests for the game window, run without a screen (SDL dummy video driver)."""

import os
import time

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from src.connect_four import database  # noqa: E402
from src.connect_four.gui import BOARD_BOTTOM, CELL, HUMAN, App  # noqa: E402


@pytest.fixture
def app(tmp_path):
    application = App(db_path=tmp_path / "gui.db")
    yield application
    pygame.quit()


def click_column(app, col):
    app.handle_click((col * CELL + CELL // 2, BOARD_BOTTOM - 10))


def wait_for_opponent(app, timeout=20):
    end = time.time() + timeout
    while not app.game.is_over and app.game.current_player != HUMAN and time.time() < end:
        app.update()
        time.sleep(0.01)


def play_until_over(app):
    while not app.game.is_over:
        if app.game.current_player == HUMAN:
            click_column(app, next(c for c in range(7) if app.game.board[0][c] == 0))
        wait_for_opponent(app)


def test_start_screen_starts_a_game_with_the_chosen_options(app):
    app.handle_menu_click(app.menu_buttons()[1][0].center)   # "Rule"
    app.handle_menu_click(app.menu_buttons()[4][0].center)   # "Opponent" starts
    app.handle_menu_click(app.menu_buttons()[5][0].center)   # "Start"
    assert app.screen_name == "game"
    assert app.opponent.name == "RulePlayer"
    assert app.game.starting_player == 2


def test_full_game_against_ai_ends_and_is_saved(app):
    app.start_game()
    play_until_over(app)
    app.draw()
    assert app.status_text() in ("You win!", "AI wins!", "Draw!")
    assert app.save_message.startswith("Game saved")
    conn = database.connect(app.db_path)
    assert database.count_rows(conn, "games") == 1
    conn.close()


def test_invalid_clicks_show_a_message_and_never_crash(app):
    app.start_game()
    app.handle_click((10, BOARD_BOTTOM + 40))
    assert app.message == "Click on a column of the board to drop a disc."

    click_column(app, 3)
    app.draw()
    assert app.status_text() == "AI is thinking..."
    click_column(app, 3)
    assert app.message == "Please wait, AI is thinking..."
    wait_for_opponent(app)

    while app.game.board[0][0] == 0 and not app.game.is_over:
        click_column(app, 0)
        wait_for_opponent(app)
    if not app.game.is_over:
        click_column(app, 0)
        assert app.message == "Column 1 is full. Please choose another column."

    play_until_over(app)
    click_column(app, 6)
    assert app.message == "The game is over. Press R to play again or M for the menu."


def test_game_window_shows_warning_when_database_cannot_be_opened(tmp_path):
    app = App(db_path=tmp_path)  # a folder, so SQLite cannot open it
    app.opponent_type = "RandomPlayer"
    app.start_game()
    play_until_over(app)
    app.draw()
    assert app.save_message.startswith("Warning: the game was not saved")
    pygame.quit()


def test_keys_restart_menu_and_quit(app):
    app.start_game()
    click_column(app, 3)
    assert app.handle_key(pygame.K_r) is True
    assert app.game.moves == [] and app.screen_name == "game"
    app.handle_key(pygame.K_m)
    assert app.screen_name == "menu"
    assert app.handle_key(pygame.K_ESCAPE) is False
