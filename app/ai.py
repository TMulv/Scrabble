"""
AI opponent: greedy best-move strategy.
Tries all valid placements for all permutations of rack tiles and picks highest score.
"""

from itertools import permutations
from .game import Board, BOARD_SIZE, score_move, RACK_SIZE


def _anchor_squares(board):
    """Return set of squares adjacent to existing tiles (or center if board empty)."""
    if board.is_empty():
        return {(7, 7)}
    anchors = set()
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            if board.get(r, c) is not None:
                for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
                    nr, nc = r+dr, c+dc
                    if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE and board.get(nr, nc) is None:
                        anchors.add((nr, nc))
    return anchors


def _candidate_placements(board, rack, dictionary, max_word_len=7):
    """
    Generate valid placements by trying words through each anchor square.
    Returns list of (score, placements, words).
    """
    anchors = _anchor_squares(board)
    candidates = []
    seen = set()

    unique_rack = list(set(rack))  # Deduplicate for efficiency

    for length in range(1, min(len(rack), max_word_len) + 1):
        for perm in set(permutations(unique_rack, length)):
            letters = list(perm)
            for anchor_r, anchor_c in anchors:
                for horizontal in [True, False]:
                    dr, dc = (0, 1) if horizontal else (1, 0)
                    # Try placing letters starting at various offsets from anchor
                    for start_offset in range(length):
                        start_r = anchor_r - start_offset * dr
                        start_c = anchor_c - start_offset * dc
                        # Build placements skipping occupied squares
                        placements = []
                        r, c = start_r, start_c
                        valid = True
                        letter_idx = 0
                        for _ in range(length + 14):  # safety limit
                            if letter_idx >= length:
                                break
                            if not (0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE):
                                valid = False
                                break
                            if board.get(r, c) is not None:
                                # Square occupied, skip to next
                                r += dr
                                c += dc
                                continue
                            placements.append({
                                "r": r, "c": c,
                                "letter": letters[letter_idx]
                            })
                            letter_idx += 1
                            r += dr
                            c += dc

                        if not valid or len(placements) != length:
                            continue

                        key = tuple(sorted((p["r"], p["c"], p["letter"]) for p in placements))
                        if key in seen:
                            continue
                        seen.add(key)

                        try:
                            sc, words = score_move(board, placements, dictionary)
                            candidates.append((sc, placements, words))
                        except ValueError:
                            pass

    return candidates


def ai_move(game_state):
    """
    Compute and apply the best AI move.
    Returns dict describing the move made.
    """
    board = game_state.board
    rack = game_state.ai_rack
    dictionary = game_state.dictionary

    candidates = _candidate_placements(board, rack, dictionary)

    if not candidates:
        # No valid move: pass
        game_state.consecutive_passes += 1
        game_state.last_move = {"type": "pass", "by": "ai"}
        game_state.turn = "player"
        if game_state.consecutive_passes >= 6:
            game_state._end_game()
        return {"type": "pass"}

    # Pick the highest-scoring move
    best_score, best_placements, best_words = max(candidates, key=lambda x: x[0])

    # Apply the move
    for p in best_placements:
        game_state.board.place(p["r"], p["c"], p["letter"])
        game_state.ai_rack.remove(p["letter"].upper())

    game_state.ai_score += best_score
    game_state._refill_rack(game_state.ai_rack)
    game_state.consecutive_passes = 0
    game_state.last_move = {
        "type": "play",
        "words": best_words,
        "score": best_score,
        "by": "ai",
    }
    game_state._check_game_over()
    if not game_state.game_over:
        game_state.turn = "player"

    return {
        "type": "play",
        "placements": best_placements,
        "words": best_words,
        "score": best_score,
    }
