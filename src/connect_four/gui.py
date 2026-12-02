"""Connect Four game window (Pygame).

    python -m src.connect_four.gui

Start screen: choose the opponent and who starts. Then click a column to play.
Keys: R = restart, M = back to the start screen, Esc = quit.
The human is player 1 (red), the opponent is player 2 (yellow).
"""

import random
import threading

import pygame

from . import database
from .ai import DEFAULT_DEPTH
from .board import COLS, ROWS, copy_board
from .game import Game, save_game, timed_choice
from .players import make_player

CELL = 90
RADIUS = 36
BOARD_TOP = 100
BOARD_BOTTOM = BOARD_TOP + ROWS * CELL
WIDTH = COLS * CELL
HEIGHT = BOARD_BOTTOM + 110
COMPUTER_DELAY_MS = 400  # short pause so the opponent's move is easy to follow

HUMAN = 1
OPPONENT = 2

BACKGROUND = (250, 244, 236)
BOARD_COLOUR = (174, 198, 232)
EMPTY_COLOUR = (250, 244, 236)
HUMAN_COLOUR = (238, 120, 120)
OPPONENT_COLOUR = (247, 214, 112)
HIGHLIGHT = (95, 180, 140)
TEXT = (70, 70, 85)
ERROR_TEXT = (196, 80, 80)
BUTTON = (255, 255, 255)
BUTTON_SELECTED = (200, 185, 230)
START_BUTTON = (178, 222, 196)

OPPONENT_OPTIONS = [("Random", "RandomPlayer"), ("Rule", "RulePlayer"), ("AI", "MinimaxPlayer")]
OPPONENT_NAMES = {"RandomPlayer": "Random player", "RulePlayer": "Rule player", "MinimaxPlayer": "AI"}
STARTER_OPTIONS = [("Me", True), ("Opponent", False)]


class App:
    """The game window: start screen, game screen and the computer's moves."""

    def __init__(self, db_path=database.DB_PATH):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Connect Four")
        self.font = pygame.font.Font(None, 30)
        self.small_font = pygame.font.Font(None, 24)
        self.big_font = pygame.font.Font(None, 64)
        self.clock = pygame.time.Clock()
        self.db_path = db_path
        self.opponent_type = "MinimaxPlayer"
        self.human_starts = True
        self.mouse_x = WIDTH // 2
        self.show_menu()

    # ------------------------------------------------------------ screens
    def show_menu(self):
        self.screen_name = "menu"
        self.game = None
        self.job = None

    def start_game(self):
        self.screen_name = "game"
        self.seed = random.randrange(1_000_000)
        self.opponent = make_player(self.opponent_type, seed=self.seed, depth=DEFAULT_DEPTH)
        self.game = Game(starting_player=HUMAN if self.human_starts else OPPONENT)
        self.job = None
        self.message = ""
        self.save_message = ""
        self.last_move_time = None
        self.turn_started = pygame.time.get_ticks()

    def opponent_name(self):
        return OPPONENT_NAMES[self.opponent_type]

    # ------------------------------------------------------------ input
    def handle_key(self, key):
        """Returns False when the program should stop."""
        if key == pygame.K_ESCAPE:
            return False
        if key == pygame.K_r and self.screen_name == "game":
            self.start_game()
        elif key == pygame.K_m:
            self.show_menu()
        return True

    def handle_click(self, pos):
        if self.screen_name == "menu":
            self.handle_menu_click(pos)
        else:
            self.handle_board_click(pos)

    def handle_menu_click(self, pos):
        for rect, kind, value in self.menu_buttons():
            if rect.collidepoint(pos):
                if kind == "opponent":
                    self.opponent_type = value
                elif kind == "starter":
                    self.human_starts = value
                else:
                    self.start_game()

    def handle_board_click(self, pos):
        x, y = pos
        if self.game.is_over:
            self.message = "The game is over. Press R to play again or M for the menu."
        elif self.game.current_player != HUMAN:
            self.message = f"Please wait, {self.opponent_name()} is thinking..."
        elif not (0 <= x < WIDTH and 0 <= y < BOARD_BOTTOM):
            self.message = "Click on a column of the board to drop a disc."
        else:
            error = self.game.play(x // CELL + 1)
            self.message = error or ""
            if not error:
                self.after_move()

    def after_move(self):
        if self.game.is_over:
            self.finish_game()
        else:
            self.turn_started = pygame.time.get_ticks()

    # ------------------------------------------------------------ computer move
    def update(self):
        """Start the computer's move in a background thread, or apply it when it is ready."""
        game = self.game
        if self.screen_name != "game" or game.is_over or game.current_player != OPPONENT:
            return
        if self.job is None:
            if pygame.time.get_ticks() - self.turn_started >= COMPUTER_DELAY_MS:
                self.start_computer_move()
        elif "result" in self.job:
            column, time_ms = self.job["result"]
            self.job = None
            error = game.play(column + 1, time_ms)
            if error:
                self.message = f"The opponent made an illegal move: {error}"
                return
            self.last_move_time = time_ms
            self.after_move()
        elif "error" in self.job:
            self.message = f"The opponent could not move: {self.job['error']}"

    def start_computer_move(self):
        job = {}
        player, board, disc = self.opponent, copy_board(self.game.board), self.game.current_player

        def work():
            try:
                job["result"] = timed_choice(player, board, disc)
            except Exception as error:
                job["error"] = str(error)

        self.job = job  # after R or M a new job replaces this one, so an old result is ignored
        threading.Thread(target=work, daemon=True).start()

    def finish_game(self):
        ai_depth = self.opponent.depth if self.opponent_type == "MinimaxPlayer" else None
        game_id, warning = save_game(self.game, "Human", self.opponent.name, self.seed,
                                     ai_depth=ai_depth, db_path=self.db_path)
        self.save_message = warning or f"Game saved (game_id {game_id})."

    # ------------------------------------------------------------ drawing
    def menu_buttons(self):
        """List of (rect, kind, value) for every button on the start screen."""
        buttons = []
        for i, (_, value) in enumerate(OPPONENT_OPTIONS):
            buttons.append((pygame.Rect(75 + i * 165, 260, 150, 60), "opponent", value))
        for i, (_, value) in enumerate(STARTER_OPTIONS):
            buttons.append((pygame.Rect(130 + i * 200, 420, 170, 60), "starter", value))
        buttons.append((pygame.Rect(WIDTH // 2 - 110, 560, 220, 70), "start", None))
        return buttons

    def draw_text(self, text, font, colour, center):
        image = font.render(text, True, colour)
        self.screen.blit(image, image.get_rect(center=center))

    def draw_menu(self):
        self.screen.fill(BACKGROUND)
        self.draw_text("Connect Four", self.big_font, TEXT, (WIDTH // 2, 110))
        self.draw_text("Choose your opponent", self.font, TEXT, (WIDTH // 2, 225))
        self.draw_text("Who starts?", self.font, TEXT, (WIDTH // 2, 385))
        labels = [label for label, _ in OPPONENT_OPTIONS] + [label for label, _ in STARTER_OPTIONS]
        labels.append("Start")
        for (rect, kind, value), label in zip(self.menu_buttons(), labels):
            selected = ((kind == "opponent" and value == self.opponent_type)
                        or (kind == "starter" and value == self.human_starts))
            colour = START_BUTTON if kind == "start" else BUTTON_SELECTED if selected else BUTTON
            pygame.draw.rect(self.screen, colour, rect, border_radius=14)
            pygame.draw.rect(self.screen, TEXT, rect, width=2, border_radius=14)
            self.draw_text(label, self.font, TEXT, rect.center)
        self.draw_text("You are red, the opponent is yellow.", self.small_font, TEXT,
                       (WIDTH // 2, 700))
        self.draw_text("R = restart   M = menu   Esc = quit", self.small_font, TEXT,
                       (WIDTH // 2, 730))

    def draw_game(self):
        self.screen.fill(BACKGROUND)
        game = self.game
        board_rect = pygame.Rect(0, BOARD_TOP, WIDTH, ROWS * CELL)
        pygame.draw.rect(self.screen, BOARD_COLOUR, board_rect, border_radius=16)
        colours = {0: EMPTY_COLOUR, HUMAN: HUMAN_COLOUR, OPPONENT: OPPONENT_COLOUR}
        winning = game.winning_cells()
        for row in range(ROWS):
            for col in range(COLS):
                center = (col * CELL + CELL // 2, BOARD_TOP + row * CELL + CELL // 2)
                pygame.draw.circle(self.screen, colours[game.board[row][col]], center, RADIUS)
                if (row, col) in winning:
                    pygame.draw.circle(self.screen, HIGHLIGHT, center, RADIUS + 3, width=7)

        human_turn = not game.is_over and game.current_player == HUMAN
        if human_turn:
            x = min(max(self.mouse_x, RADIUS), WIDTH - RADIUS)
            pygame.draw.circle(self.screen, HUMAN_COLOUR, (x, BOARD_TOP // 2), RADIUS)

        self.draw_text(self.status_text(), self.font, TEXT, (WIDTH // 2, BOARD_BOTTOM + 25))
        if self.message:
            self.draw_text(self.message, self.small_font, ERROR_TEXT, (WIDTH // 2, BOARD_BOTTOM + 55))
        elif self.save_message:
            self.draw_text(self.save_message, self.small_font, TEXT, (WIDTH // 2, BOARD_BOTTOM + 55))
        info = "R = restart   M = menu   Esc = quit"
        if self.last_move_time is not None:
            info = f"{self.opponent_name()} move time: {self.last_move_time:.0f} ms      " + info
        self.draw_text(info, self.small_font, TEXT, (WIDTH // 2, BOARD_BOTTOM + 88))

    def status_text(self):
        game = self.game
        if game.is_over:
            if game.winner == HUMAN:
                return "You win!"
            if game.winner == OPPONENT:
                return f"{self.opponent_name()} wins!"
            return "Draw!"
        if game.current_player == HUMAN:
            return "Your turn - click a column."
        return f"{self.opponent_name()} is thinking..."

    def draw(self):
        if self.screen_name == "menu":
            self.draw_menu()
        else:
            self.draw_game()

    # ------------------------------------------------------------ main loop
    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    running = self.handle_key(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)
                elif event.type == pygame.MOUSEMOTION:
                    self.mouse_x = event.pos[0]
            self.update()
            self.draw()
            pygame.display.flip()
            self.clock.tick(60)
        pygame.quit()


def main():
    App().run()


if __name__ == "__main__":
    main()
