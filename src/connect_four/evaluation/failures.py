"""Find and explain the games that a Minimax method lost or drew.

For a lost game the moves are replayed. Going back from the end, every move of the loser is
checked with a search of `analysis_depth`: after this move, could the winner force a win, and
in how many plies (single moves)? The earliest move of that last losing stretch is the
"turning point".
  - If the forced win was longer than the loser's search depth, the loser could not see it
    (the trap was beyond its horizon).
  - Otherwise the loser already saw that every move lost. If it was its first move, the
    opening and the opponent's reply had already decided the game. If not, its previous move
    was the mistake: it allowed a forced win longer than the analysis depth.
"""

from ..ai import WIN_SCORE
from ..board import copy_board, create_board, drop_piece
from .methods import depth_of
from .metrics import method_of, winner_of
from .uci import best_move_and_score

BEYOND_HORIZON = "trap beyond its search depth"
LOST_AT_FIRST_MOVE = "already lost at its first move"
DRAW = "draw"


def decided_earlier(analysis_depth):
    return f"mistake earlier than {analysis_depth} plies"


def forced_win_plies(board, player, depth):
    """Plies until `player` (to move) wins by force, or None if no win is found within `depth`."""
    _, score = best_move_and_score(board, player, depth)
    if score < WIN_SCORE:
        return None
    return depth - (score - WIN_SCORE)


def plies_text(n):
    return f"{n} ply" if n == 1 else f"{n} plies"


def turning_point(game, loser_disc, analysis_depth):
    """The move that lost the game: (move number, column 1-7, winner's forced-win plies after it,
    the loser's previous move as (move number, column), or None if it was the loser's first move)."""
    board, after_loser_moves = create_board(), []
    for move in game["moves"]:
        drop_piece(board, move["column_played"], move["player"])
        if move["player"] == loser_disc and move["move_time_ms"] is not None:
            after_loser_moves.append((move["move_number"], move["column_played"] + 1, copy_board(board)))
    found = None
    for i in range(len(after_loser_moves) - 1, -1, -1):
        move_number, column, after = after_loser_moves[i]
        plies = forced_win_plies(after, 3 - loser_disc, analysis_depth)
        if plies is None:
            break
        previous = after_loser_moves[i - 1][:2] if i > 0 else None
        found = (move_number, column, plies, previous)
    return found


def explain_loss(method, opponent, move_number, column, plies, previous, analysis_depth):
    depth = depth_of(method)
    if plies + 1 > depth:
        opponent_saw = depth_of(opponent) is not None and depth_of(opponent) >= plies
        return BEYOND_HORIZON, (
            f"After move {move_number} (column {column}) {opponent} could force a win in {plies_text(plies)} "
            f"({(plies + 1) // 2} of its own moves). {method} looks only {depth} plies ahead, so it needed "
            f"{plies + 1} to see the trap" + (f"; {opponent} searches deep enough to see it." if opponent_saw else "."))
    if previous is None:
        return LOST_AT_FIRST_MOVE, (
            f"At its first move (move {move_number}) every column already lost: the random opening and "
            f"{opponent}'s reply left a forced win in {plies_text(plies)} that no move could stop.")
    return decided_earlier(analysis_depth), (
        f"At move {move_number} {method} saw that every move lost (forced win in {plies_text(plies)}). "
        f"The mistake was its move {previous[0]} (column {previous[1]}) or earlier: it allowed a forced win "
        f"longer than {analysis_depth} plies, too deep for {method} to see, and its score function misjudged it.")


def failure_cases(games, analysis_depth):
    """One row per game in which a Minimax method lost or drew."""
    rows = []
    for g in games:
        winner = winner_of(g)
        for disc in (1, 2):
            method, opponent = method_of(g, disc), method_of(g, 3 - disc)
            if depth_of(method) is None or winner == method:
                continue
            row = {"game_id": g["game_id"], "stage": g["stage"], "method": method, "opponent": opponent,
                   "opening_id": g["opening_id"], "method_played": "X" if disc == 1 else "O",
                   "result": "draw" if winner is None else "loss", "num_moves": g["num_moves"],
                   "turning_move": None, "turning_column": None, "opponent_forced_win_plies": None}
            if winner is None:
                row["reason"] = DRAW
                row["explanation"] = (f"The board filled up after {g['num_moves']} moves without four in a row; "
                                      f"neither side found a forced win within its search depth.")
            else:
                move_number, column, plies, previous = turning_point(g, disc, analysis_depth)
                row.update(turning_move=move_number, turning_column=column, opponent_forced_win_plies=plies)
                row["reason"], row["explanation"] = explain_loss(method, opponent, move_number, column,
                                                                 plies, previous, analysis_depth)
            rows.append(row)
    return rows
