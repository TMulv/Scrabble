"""
Core Scrabble game engine: board, tile bag, scoring, move validation.
"""

import random
from copy import deepcopy

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BOARD_SIZE = 15

# Premium square layout (0-indexed row, col) -> type
# Types: TW=triple word, DW=double word, TL=triple letter, DL=double letter, ST=start
_PREMIUM = {}

def _build_premium():
    tw = [
        (0,0),(0,7),(0,14),
        (7,0),(7,14),
        (14,0),(14,7),(14,14),
    ]
    dw = [
        (1,1),(2,2),(3,3),(4,4),
        (1,13),(2,12),(3,11),(4,10),
        (10,4),(11,3),(12,2),(13,1),
        (10,10),(11,11),(12,12),(13,13),
    ]
    tl = [
        (1,5),(1,9),
        (5,1),(5,5),(5,9),(5,13),
        (9,1),(9,5),(9,9),(9,13),
        (13,5),(13,9),
    ]
    dl = [
        (0,3),(0,11),
        (2,6),(2,8),
        (3,0),(3,7),(3,14),
        (6,2),(6,6),(6,8),(6,12),
        (7,3),(7,11),
        (8,2),(8,6),(8,8),(8,12),
        (11,0),(11,7),(11,14),
        (12,6),(12,8),
        (14,3),(14,11),
    ]
    for r, c in tw:
        _PREMIUM[(r, c)] = "TW"
    for r, c in dw:
        _PREMIUM[(r, c)] = "DW"
    for r, c in tl:
        _PREMIUM[(r, c)] = "TL"
    for r, c in dl:
        _PREMIUM[(r, c)] = "DL"
    _PREMIUM[(7, 7)] = "ST"

_build_premium()

# Tile scores
TILE_SCORES = {
    'A': 1, 'B': 3, 'C': 3, 'D': 2, 'E': 1, 'F': 4, 'G': 2,
    'H': 4, 'I': 1, 'J': 8, 'K': 5, 'L': 1, 'M': 3, 'N': 1,
    'O': 1, 'P': 3, 'Q': 10, 'R': 1, 'S': 1, 'T': 1, 'U': 1,
    'V': 4, 'W': 4, 'X': 8, 'Y': 4, 'Z': 10, ' ': 0,  # blank
}

# Tile distribution (letter -> count)
TILE_DISTRIBUTION = {
    'A': 9, 'B': 2, 'C': 2, 'D': 4, 'E': 12, 'F': 2, 'G': 3,
    'H': 2, 'I': 9, 'J': 1, 'K': 1, 'L': 4, 'M': 2, 'N': 6,
    'O': 8, 'P': 2, 'Q': 1, 'R': 6, 'S': 4, 'T': 6, 'U': 4,
    'V': 2, 'W': 2, 'X': 1, 'Y': 2, 'Z': 1, ' ': 2,
}

RACK_SIZE = 7


# ---------------------------------------------------------------------------
# Tile Bag
# ---------------------------------------------------------------------------

class TileBag:
    def __init__(self):
        self.tiles = []
        for letter, count in TILE_DISTRIBUTION.items():
            self.tiles.extend([letter] * count)
        random.shuffle(self.tiles)

    def draw(self, n=1):
        drawn = []
        for _ in range(min(n, len(self.tiles))):
            drawn.append(self.tiles.pop())
        return drawn

    def remaining(self):
        return len(self.tiles)

    def is_empty(self):
        return len(self.tiles) == 0

    def exchange(self, letters):
        """Return new tiles in exchange for given letters (put them back)."""
        if len(letters) > len(self.tiles):
            return None  # Not enough tiles to exchange
        new_tiles = self.draw(len(letters))
        self.tiles.extend(letters)
        random.shuffle(self.tiles)
        return new_tiles


# ---------------------------------------------------------------------------
# Board
# ---------------------------------------------------------------------------

class Board:
    def __init__(self):
        # None = empty, string letter = placed tile
        self.grid = [[None] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        # Track which squares have been used (premium no longer applies after first use)
        self.used = [[False] * BOARD_SIZE for _ in range(BOARD_SIZE)]

    def get(self, r, c):
        return self.grid[r][c]

    def place(self, r, c, letter):
        self.grid[r][c] = letter.upper()
        self.used[r][c] = True

    def is_empty(self):
        return all(self.grid[r][c] is None for r in range(BOARD_SIZE) for c in range(BOARD_SIZE))

    def premium(self, r, c):
        if self.used[r][c]:
            return None
        return _PREMIUM.get((r, c))

    def to_dict(self):
        return {
            "grid": self.grid,
            "premium": {f"{r},{c}": v for (r, c), v in _PREMIUM.items()},
        }

    def copy(self):
        b = Board()
        b.grid = [row[:] for row in self.grid]
        b.used = [row[:] for row in self.used]
        return b


# ---------------------------------------------------------------------------
# Word extraction helpers
# ---------------------------------------------------------------------------

def _get_word_at(grid, r, c, horizontal):
    """Return (word_string, [(r,c,letter), ...]) starting from the first cell."""
    dr, dc = (0, 1) if horizontal else (1, 0)
    # Walk backwards to find start
    sr, sc = r, c
    while 0 <= sr - dr < BOARD_SIZE and 0 <= sc - dc < BOARD_SIZE and grid[sr - dr][sc - dc] is not None:
        sr -= dr
        sc -= dc
    word = []
    cells = []
    nr, nc = sr, sc
    while 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE and grid[nr][nc] is not None:
        word.append(grid[nr][nc])
        cells.append((nr, nc, grid[nr][nc]))
        nr += dr
        nc += dc
    return "".join(word), cells


def _score_word(cells, board, new_positions):
    """
    Score a word given its cells.
    cells: list of (r, c, letter)
    new_positions: set of (r,c) that are newly placed this turn
    """
    word_mult = 1
    word_score = 0
    for r, c, letter in cells:
        tile_score = TILE_SCORES.get(letter, 0)
        if (r, c) in new_positions:
            prem = board.premium(r, c)
            if prem == "TL":
                tile_score *= 3
            elif prem == "DL":
                tile_score *= 2
            elif prem == "TW":
                word_mult *= 3
            elif prem == "DW" or prem == "ST":
                word_mult *= 2
        word_score += tile_score
    return word_score * word_mult


# ---------------------------------------------------------------------------
# Move validation & scoring
# ---------------------------------------------------------------------------

def score_move(board, placements, dictionary):
    """
    placements: list of {"r": int, "c": int, "letter": str}
    Returns (score, [words_formed]) or raises ValueError on invalid move.
    """
    if not placements:
        raise ValueError("No tiles placed.")

    rows = [p["r"] for p in placements]
    cols = [p["c"] for p in placements]

    # All tiles must be in one row or one column
    if len(set(rows)) > 1 and len(set(cols)) > 1:
        raise ValueError("Tiles must be placed in a single row or column.")

    horizontal = len(set(rows)) == 1

    # Check for conflicts
    for p in placements:
        if board.get(p["r"], p["c"]) is not None:
            raise ValueError(f"Square ({p['r']},{p['c']}) is already occupied.")

    # Build a temporary grid
    temp_grid = [row[:] for row in board.grid]
    new_positions = set()
    for p in placements:
        temp_grid[p["r"]][p["c"]] = p["letter"].upper()
        new_positions.add((p["r"], p["c"]))

    # Must connect to existing tiles (or be first move covering center)
    if board.is_empty():
        if (7, 7) not in new_positions:
            raise ValueError("First move must cover the center square (7,7).")
    else:
        connected = False
        for r, c in new_positions:
            for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
                nr, nc = r+dr, c+dc
                if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE:
                    if board.get(nr, nc) is not None and (nr, nc) not in new_positions:
                        connected = True
                        break
            if connected:
                break
        if not connected:
            raise ValueError("Tiles must connect to existing tiles on the board.")

    # Ensure no gaps in the placed line
    if horizontal:
        r = rows[0]
        min_c, max_c = min(cols), max(cols)
        for c in range(min_c, max_c + 1):
            if temp_grid[r][c] is None:
                raise ValueError("Tiles in a row must not have gaps (unless filled by existing tiles).")
    else:
        c = cols[0]
        min_r, max_r = min(rows), max(rows)
        for r in range(min_r, max_r + 1):
            if temp_grid[r][c] is None:
                raise ValueError("Tiles in a column must not have gaps (unless filled by existing tiles).")

    # Collect all words formed
    words_formed = []
    scored_words = []

    # Primary word
    anchor = placements[0]
    primary_word, primary_cells = _get_word_at(temp_grid, anchor["r"], anchor["c"], horizontal)
    if len(primary_word) < 2:
        raise ValueError("Words must be at least 2 letters long.")
    words_formed.append(primary_word)
    scored_words.append((primary_word, primary_cells))

    # Cross words
    for p in placements:
        cross_word, cross_cells = _get_word_at(temp_grid, p["r"], p["c"], not horizontal)
        if len(cross_word) >= 2:
            if cross_word not in words_formed:
                words_formed.append(cross_word)
                scored_words.append((cross_word, cross_cells))

    # Validate all words
    for word in words_formed:
        # Blank tiles (represented as lowercase in some implementations, but we uppercase everything)
        if word not in dictionary:
            raise ValueError(f"'{word}' is not a valid word.")

    # Calculate score
    total_score = 0
    temp_board = board.copy()
    for p in placements:
        temp_board.place(p["r"], p["c"], p["letter"])

    for word, cells in scored_words:
        total_score += _score_word(cells, board, new_positions)

    # Bingo bonus: 50 points for using all 7 tiles
    if len(placements) == RACK_SIZE:
        total_score += 50

    return total_score, words_formed


# ---------------------------------------------------------------------------
# Game State
# ---------------------------------------------------------------------------

class GameState:
    def __init__(self, dictionary):
        self.board = Board()
        self.bag = TileBag()
        self.dictionary = dictionary
        self.player_rack = self.bag.draw(RACK_SIZE)
        self.ai_rack = self.bag.draw(RACK_SIZE)
        self.player_score = 0
        self.ai_score = 0
        self.turn = "player"  # "player" or "ai"
        self.consecutive_passes = 0
        self.game_over = False
        self.winner = None
        self.last_move = None

    def _refill_rack(self, rack):
        needed = RACK_SIZE - len(rack)
        if needed > 0:
            rack.extend(self.bag.draw(needed))

    def apply_move(self, placements):
        """Apply a player move. Returns (score, words_formed)."""
        score, words = score_move(self.board, placements, self.dictionary)
        for p in placements:
            self.board.place(p["r"], p["c"], p["letter"])
            self.player_rack.remove(p["letter"].upper())
        self.player_score += score
        self._refill_rack(self.player_rack)
        self.consecutive_passes = 0
        self.last_move = {"type": "play", "words": words, "score": score, "by": "player"}
        self._check_game_over()
        if not self.game_over:
            self.turn = "ai"
        return score, words

    def pass_turn(self):
        self.consecutive_passes += 1
        self.last_move = {"type": "pass", "by": self.turn}
        if self.consecutive_passes >= 6:
            self._end_game()
        else:
            self.turn = "ai" if self.turn == "player" else "player"

    def exchange_tiles(self, letters):
        """Exchange player tiles."""
        new_tiles = self.bag.exchange(letters)
        if new_tiles is None:
            raise ValueError("Not enough tiles in bag to exchange.")
        for letter in letters:
            self.player_rack.remove(letter.upper())
        self.player_rack.extend(new_tiles)
        self.consecutive_passes += 1
        self.last_move = {"type": "exchange", "by": "player"}
        self.turn = "ai"

    def _check_game_over(self):
        # Game ends when a player empties their rack and bag is empty
        if self.bag.is_empty():
            if not self.player_rack:
                self._end_game(emptied_by="player")
            elif not self.ai_rack:
                self._end_game(emptied_by="ai")

    def _end_game(self, emptied_by=None):
        self.game_over = True
        # Subtract remaining tile values from each player
        player_remaining = sum(TILE_SCORES.get(t, 0) for t in self.player_rack)
        ai_remaining = sum(TILE_SCORES.get(t, 0) for t in self.ai_rack)

        if emptied_by == "player":
            self.player_score += ai_remaining
            self.ai_score = max(0, self.ai_score - ai_remaining)
        elif emptied_by == "ai":
            self.ai_score += player_remaining
            self.player_score = max(0, self.player_score - player_remaining)
        else:
            self.player_score -= player_remaining
            self.ai_score -= ai_remaining

        if self.player_score > self.ai_score:
            self.winner = "player"
        elif self.ai_score > self.player_score:
            self.winner = "ai"
        else:
            self.winner = "tie"

    def to_dict(self, reveal_ai=False):
        return {
            "board": self.board.to_dict(),
            "player_rack": self.player_rack,
            "ai_rack": self.ai_rack if reveal_ai else ["?" for _ in self.ai_rack],
            "player_score": self.player_score,
            "ai_score": self.ai_score,
            "turn": self.turn,
            "tiles_remaining": self.bag.remaining(),
            "game_over": self.game_over,
            "winner": self.winner,
            "last_move": self.last_move,
            "consecutive_passes": self.consecutive_passes,
        }
