"""Play Connect Four in the terminal against RandomPlayer, RulePlayer or the AI.

    python -m src.connect_four.play_terminal

You are player 1 (X), the computer is player 2 (O).
Type a column number 1-7 to drop a disc, or q to quit.
Finished games are saved to the database (source = 'human').
"""

import random

from . import database
from .ai import DEFAULT_DEPTH
from .board import print_board
from .game import Game, save_game, timed_choice
from .players import make_player

HUMAN = 1
COMPUTER = 2
OPPONENT_CHOICES = {"1": "RandomPlayer", "2": "RulePlayer", "3": "MinimaxPlayer"}


def ask_choice(question, options):
    """Ask until the user types one of the options. Returns the chosen key."""
    while True:
        answer = input(question).strip().lower()
        if answer in options:
            return answer
        print(f"Please type one of: {', '.join(options)}")


def play(db_path=database.DB_PATH):
    print("Connect Four - you are X (player 1), the computer is O (player 2).")
    choice = ask_choice("Opponent: 1 = RandomPlayer, 2 = RulePlayer, 3 = AI (MinimaxPlayer): ",
                        list(OPPONENT_CHOICES))
    seed = random.randrange(1_000_000)
    computer = make_player(OPPONENT_CHOICES[choice], seed=seed, depth=DEFAULT_DEPTH)
    starter = ask_choice("Who starts? 1 = you, 2 = computer: ", ["1", "2"])
    game = Game(starting_player=HUMAN if starter == "1" else COMPUTER)
    print(f"\nYou are playing against {computer.name}.\n")
    print_board(game.board)

    while not game.is_over:
        if game.current_player == HUMAN:
            answer = input("Your move (1-7, q to quit): ").strip()
            if answer.lower() == "q":
                print("Game stopped.")
                return
            error = game.play(answer)
            if error:
                print(error)
                continue
        else:
            column, time_ms = timed_choice(computer, game.board, COMPUTER)
            error = game.play(column + 1, time_ms)
            if error:
                print(f"{computer.name} made an illegal move: {error}")
                return
            print(f"{computer.name} plays column {column + 1} ({time_ms:.0f} ms).")
        print_board(game.board)

    if game.winner == HUMAN:
        print("You win!")
    elif game.winner == COMPUTER:
        print(f"{computer.name} wins!")
    else:
        print("Draw - the board is full.")

    ai_depth = computer.depth if computer.name == "MinimaxPlayer" else None
    game_id, warning = save_game(game, "Human", computer.name, seed, ai_depth=ai_depth,
                                 db_path=db_path)
    print(warning or f"Game saved to the database (game_id {game_id}).")


def main():
    try:
        play()
    except (EOFError, KeyboardInterrupt):
        print("\nGame stopped.")


if __name__ == "__main__":
    main()
