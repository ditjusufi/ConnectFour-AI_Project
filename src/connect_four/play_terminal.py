"""Play Connect Four in the terminal against RandomPlayer or RulePlayer.

    python -m src.connect_four.play_terminal

You are player 1 (X), the computer is player 2 (O).
Type a column number 1-7 to drop a disc, or q to quit.
"""

from .board import check_winner, create_board, drop_piece, is_full, legal_moves, print_board
from .players import RandomPlayer, RulePlayer

HUMAN = 1
COMPUTER = 2


def ask_choice(question, options):
    """Ask until the user types one of the options. Returns the chosen key."""
    while True:
        answer = input(question).strip().lower()
        if answer in options:
            return answer
        print(f"Please type one of: {', '.join(options)}")


def ask_human_move(board):
    """Ask the human for a column (1-7). Returns 0-6, or None to quit."""
    while True:
        answer = input("Your move (1-7, q to quit): ").strip().lower()
        if answer == "q":
            return None
        if not answer.isdigit() or not 1 <= int(answer) <= 7:
            print("Please type a number from 1 to 7.")
            continue
        col = int(answer) - 1
        if col not in legal_moves(board):
            print(f"Column {answer} is full, choose another one.")
            continue
        return col


def main():
    print("Connect Four - you are X (player 1), the computer is O (player 2).")
    opponent_choice = ask_choice("Opponent: 1 = RandomPlayer, 2 = RulePlayer: ", ["1", "2"])
    computer = RandomPlayer() if opponent_choice == "1" else RulePlayer()
    starter_choice = ask_choice("Who starts? 1 = you, 2 = computer: ", ["1", "2"])
    current = HUMAN if starter_choice == "1" else COMPUTER
    print(f"\nYou are playing against {computer.name}.\n")

    board = create_board()
    print_board(board)
    while True:
        if current == HUMAN:
            col = ask_human_move(board)
            if col is None:
                print("Game stopped.")
                return
        else:
            col = computer.choose_move(board, COMPUTER)
            print(f"{computer.name} plays column {col + 1}.")
        drop_piece(board, col, current)
        print_board(board)

        winner = check_winner(board)
        if winner == HUMAN:
            print("You win!")
            return
        if winner == COMPUTER:
            print(f"{computer.name} wins!")
            return
        if is_full(board):
            print("Draw - the board is full.")
            return
        current = COMPUTER if current == HUMAN else HUMAN


if __name__ == "__main__":
    main()
