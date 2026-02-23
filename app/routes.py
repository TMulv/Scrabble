"""
Flask routes for the Scrabble web app.
Session stores the serialized game state.
"""

import json
from flask import Blueprint, render_template, session, jsonify, request

from .game import GameState
from .dictionary import load_dictionary
from .ai import ai_move

bp = Blueprint("main", __name__)

# Load dictionary once at startup
_DICTIONARY = load_dictionary()


def _get_game():
    """Deserialize game from session or return None."""
    data = session.get("game")
    if data is None:
        return None
    return _restore_game(data)


def _save_game(game: GameState):
    session["game"] = _serialize_game(game)


def _serialize_game(game: GameState) -> dict:
    return {
        "grid": game.board.grid,
        "used": game.board.used,
        "bag": game.bag.tiles,
        "player_rack": game.player_rack,
        "ai_rack": game.ai_rack,
        "player_score": game.player_score,
        "ai_score": game.ai_score,
        "turn": game.turn,
        "consecutive_passes": game.consecutive_passes,
        "game_over": game.game_over,
        "winner": game.winner,
        "last_move": game.last_move,
    }


def _restore_game(data: dict) -> GameState:
    from .game import Board, TileBag
    game = GameState.__new__(GameState)
    game.dictionary = _DICTIONARY
    game.board = Board()
    game.board.grid = data["grid"]
    game.board.used = data["used"]
    game.bag = TileBag.__new__(TileBag)
    game.bag.tiles = data["bag"]
    game.player_rack = data["player_rack"]
    game.ai_rack = data["ai_rack"]
    game.player_score = data["player_score"]
    game.ai_score = data["ai_score"]
    game.turn = data["turn"]
    game.consecutive_passes = data["consecutive_passes"]
    game.game_over = data["game_over"]
    game.winner = data["winner"]
    game.last_move = data["last_move"]
    return game


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/api/new_game", methods=["POST"])
def new_game():
    game = GameState(_DICTIONARY)
    _save_game(game)
    return jsonify(game.to_dict())


@bp.route("/api/state", methods=["GET"])
def get_state():
    game = _get_game()
    if game is None:
        return jsonify({"error": "No active game"}), 404
    return jsonify(game.to_dict())


@bp.route("/api/play", methods=["POST"])
def play():
    game = _get_game()
    if game is None:
        return jsonify({"error": "No active game"}), 404
    if game.game_over:
        return jsonify({"error": "Game is over"}), 400
    if game.turn != "player":
        return jsonify({"error": "Not your turn"}), 400

    data = request.get_json()
    placements = data.get("placements", [])

    # Validate each placement has required fields
    for p in placements:
        if not all(k in p for k in ("r", "c", "letter")):
            return jsonify({"error": "Each placement needs r, c, letter"}), 400
        try:
            p["r"] = int(p["r"])
            p["c"] = int(p["c"])
            p["letter"] = str(p["letter"]).upper()
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid placement data"}), 400

    try:
        score, words = game.apply_move(placements)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    _save_game(game)

    result = {
        "score": score,
        "words": words,
        "state": game.to_dict(),
    }

    # If it's now the AI's turn, compute AI move
    if not game.game_over and game.turn == "ai":
        ai_result = ai_move(game)
        _save_game(game)
        result["ai_move"] = ai_result
        result["state"] = game.to_dict()

    return jsonify(result)


@bp.route("/api/pass", methods=["POST"])
def pass_turn():
    game = _get_game()
    if game is None:
        return jsonify({"error": "No active game"}), 404
    if game.game_over:
        return jsonify({"error": "Game is over"}), 400
    if game.turn != "player":
        return jsonify({"error": "Not your turn"}), 400

    game.pass_turn()
    _save_game(game)

    result = {"state": game.to_dict()}

    if not game.game_over and game.turn == "ai":
        ai_result = ai_move(game)
        _save_game(game)
        result["ai_move"] = ai_result
        result["state"] = game.to_dict()

    return jsonify(result)


@bp.route("/api/exchange", methods=["POST"])
def exchange():
    game = _get_game()
    if game is None:
        return jsonify({"error": "No active game"}), 404
    if game.game_over:
        return jsonify({"error": "Game is over"}), 400
    if game.turn != "player":
        return jsonify({"error": "Not your turn"}), 400

    data = request.get_json()
    letters = [l.upper() for l in data.get("letters", [])]

    if not letters:
        return jsonify({"error": "No letters provided for exchange"}), 400

    try:
        game.exchange_tiles(letters)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    _save_game(game)

    result = {"state": game.to_dict()}

    if not game.game_over and game.turn == "ai":
        ai_result = ai_move(game)
        _save_game(game)
        result["ai_move"] = ai_result
        result["state"] = game.to_dict()

    return jsonify(result)
