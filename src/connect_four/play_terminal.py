"""Play Connect Four in the terminal against the computer.

    python -m src.connect_four.play_terminal

You are X (player 1), the computer is O (player 2). Type a column number 1-7 to drop a disc,
or q to quit. The game itself (turns, move checks, the result, saving) is in game.py; this file
only asks questions and prints the board.
"""

from . import database
from .board import format_board
from .game import COMPUTER, HUMAN, STARTERS, Game, computer_move, save_human_game
from .players import LEVELS, make_level_player


def ask_choice(question, options):
    """Ask until the user types one of the options. Returns the answer."""
    while True:
        answer = input(question).strip().lower()
        if answer in options:
            return answer
        print(f"Please type one of: {', '.join(options)}")


def play(db_path=database.DB_PATH):
    """Play one game. Returns the finished Game, or None if the player quit."""
    print("Connect Four - you are X (player 1), the computer is O (player 2).")
    level = ask_choice(f"Level ({', '.join(LEVELS)}): ", list(LEVELS))
    starter = ask_choice(f"Who starts ({', '.join(STARTERS)}): ", list(STARTERS))
    computer = make_level_player(level)
    game = Game(STARTERS[starter])
    print(f"\nLevel {level}: the computer looks {computer.depth} moves ahead.\n")
    print(format_board(game.board))

    while not game.is_over:
        if game.current_player == HUMAN:
            answer = input("Your move (1-7, q to quit): ").strip()
            if answer.lower() == "q":
                print("Game stopped.")
                return None
            error = game.play(answer)
            if error:
                print(error)
                continue
        else:
            move = computer_move(game, computer)
            print(f"The computer plays column {move['column'] + 1} ({move['move_time_ms']:.0f} ms).")
        print(format_board(game.board))

    print({HUMAN: "You win!", COMPUTER: "The computer wins!"}.get(game.winner, "Draw - the board is full."))
    game_id, warning = save_human_game(game, computer, db_path)
    print(warning or f"Game saved to the database (game_id {game_id}).")
    return game


def main():
    try:
        play()
    except (EOFError, KeyboardInterrupt):
        print("\nGame stopped.")


if __name__ == "__main__":
    main()
