"""Optional Lichess Syzygy queries for standard chess positions."""

import json
from collections import OrderedDict
from http.client import HTTPException
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import chess


_ENDPOINT = "https://tablebase.lichess.ovh/standard"
_CATEGORIES = ("loss", "blessed-loss", "draw", "cursed-win", "win")
_CACHE_LIMIT = 256
_RETRY_DELAY = 10
_cache = OrderedDict()
_cache_lock = Lock()
_retry_after = 0.0


def _has_repetition_history(board):
    """Skip positions with a repeated state since the last zeroing move."""
    steps = min(board.halfmove_clock, len(board.move_stack))
    if not steps:
        return False
    position = board.copy(stack=steps)
    seen = set()
    for _ in range(steps + 1):
        key = position.fen().rsplit(" ", 2)[0]
        if key in seen:
            return True
        seen.add(key)
        if position.move_stack:
            position.pop()
    return False


def _fetch(fen, timeout):
    global _retry_after

    with _cache_lock:
        if fen in _cache:
            _cache.move_to_end(fen)
            return _cache[fen]
        if monotonic() < _retry_after:
            return None

    request = Request(
        _ENDPOINT + "?" + urlencode({"fen": fen}),
        headers={"Accept": "application/json", "User-Agent": "Chess-Engine tablebase"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read(128 * 1024 + 1)
        return json.loads(data) if len(data) <= 128 * 1024 else None
    except HTTPError as error:
        status = error.code
        error.close()
        if status not in (403, 429) and status < 500:
            return None
    except (HTTPException, OSError, ValueError):
        pass

    with _cache_lock:
        _retry_after = monotonic() + _RETRY_DELAY
    return None


def _result(raw, perspective):
    if not isinstance(raw, dict) or raw.get("category") not in _CATEGORIES:
        return None
    wdl = perspective * (_CATEGORIES.index(raw["category"]) - 2)

    def metric(name):
        value = raw.get(name)
        return perspective * value if type(value) is int else None

    return {
        "category": _CATEGORIES[wdl + 2],
        "wdl": wdl,
        "expectation": {-2: 0, 2: 1}.get(wdl, 0.5),
        "dtz": metric("dtz"),
        "preciseDtz": metric("precise_dtz"),
        "dtm": metric("dtm"),
    }


def _normalize(raw, legal, played_uci):
    result = _result(raw, 1)
    if result is None or not isinstance(raw.get("moves"), list):
        return None
    moves = {}
    for entry in raw["moves"]:
        # The server reports each child from the opponent's perspective.
        child = _result(entry, -1)
        if child is None:
            return None
        uci = entry.get("uci")
        if not isinstance(uci, str) or uci not in legal or uci in moves:
            return None
        san = legal[uci]
        moves[uci] = {
            **child,
            "uci": uci,
            "san": san,
            "checkmate": san.endswith("#"),
            "zeroing": entry.get("zeroing") is True,
        }
    if len(moves) != len(legal):
        return None
    ordered = sorted(moves.values(), key=lambda move: move["wdl"], reverse=True)
    best = ordered[0]
    if best["wdl"] != result["wdl"]:
        return None
    return {
        **result,
        "source": "syzygy",
        "moves": ordered,
        "best": best,
        "bestMoves": [move for move in ordered if move["wdl"] == best["wdl"]],
        "played": moves[played_uci],
    }


def probe_tablebase(board, move, *, enabled=True, timeout=0.8):
    """Return exact WDL information, or None to continue with local analysis."""
    if (not enabled or type(board) is not chess.Board or board.chess960
            or board.occupied.bit_count() > 7 or board.castling_rights
            or board.halfmove_clock >= 99 or not board.is_valid()
            or not board.is_legal(move) or _has_repetition_history(board)):
        return None

    # Fullmove number has no effect on the tablebase. Retain the halfmove clock.
    fen = board.fen().rsplit(" ", 1)[0] + " 1"
    legal = {candidate.uci(): board.san(candidate) for candidate in board.legal_moves}
    raw = _fetch(fen, timeout)
    result = _normalize(raw, legal, move.uci())
    if result is not None:
        with _cache_lock:
            _cache[fen] = raw
            _cache.move_to_end(fen)
            if len(_cache) > _CACHE_LIMIT:
                _cache.popitem(last=False)
    return result
