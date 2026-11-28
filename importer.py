"""Download PGN for a public Lichess or Chess.com game URL."""

import datetime
import json
import re
import urllib.error
import urllib.parse
import urllib.request

_MAX_RESPONSE = 5 * 1024 * 1024
_TIMEOUT = 15


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _get(url, accept):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Chess-Engine-PGN-importer/1.0",
        "Accept": accept,
    })
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=_TIMEOUT) as response:
            data = response.read(_MAX_RESPONSE + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ValueError("Não foi possível obter a partida; verifique se ela é pública e tente novamente.") from exc
    if len(data) > _MAX_RESPONSE:
        raise ValueError("A resposta do servidor excede o limite permitido.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("O servidor retornou texto inválido.") from exc


def _json(url):
    try:
        return json.loads(_get(url, "application/json"))
    except (ValueError, TypeError) as exc:
        raise ValueError("Não foi possível obter dados válidos da partida.") from exc


def _find_metadata(value):
    """Collect bounded player names and dates from Chess.com's game metadata."""
    names, months = [], []
    pending = [(value, 0)]
    count = 0
    while pending and count < 10000:
        obj, depth = pending.pop()
        count += 1
        if depth > 20:
            continue
        if isinstance(obj, dict):
            for key, item in obj.items():
                lower = str(key).lower()
                if lower in ("username", "user_name", "white", "black") and isinstance(item, str):
                    if re.fullmatch(r"[A-Za-z0-9_-]{1,25}", item) and item not in names:
                        names.append(item)
                if any(part in lower for part in ("time", "date")):
                    try:
                        if isinstance(item, (int, float)) and not isinstance(item, bool):
                            seconds = item / 1000 if item > 100000000000 else item
                            dt = datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc)
                        elif isinstance(item, str):
                            dt = datetime.datetime.fromisoformat(item.replace("Z", "+00:00").replace(".", "-", 2) if re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", item) else item.replace("Z", "+00:00"))
                        else:
                            dt = None
                        if dt and 2005 <= dt.year <= datetime.datetime.now(datetime.timezone.utc).year + 1:
                            month = (dt.year, dt.month)
                            if month not in months:
                                months.append(month)
                    except (ValueError, OverflowError, OSError):
                        pass
                if isinstance(item, (dict, list)):
                    pending.append((item, depth + 1))
        elif isinstance(obj, list):
            pending.extend((item, depth + 1) for item in obj[:1000])
    return names[:2], months[:3]


def fetch_pgn(url):
    """Return the PGN of a supported public game, or raise ValueError.

    Supports lichess.org/<game-id> and chess.com/game/{live,daily}/<id>.
    Games requiring authentication and private games are not supported.
    """
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("URL inválida.")
    try:
        parsed = urllib.parse.urlsplit(url.strip())
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL inválida.") from exc
    if parsed.scheme.lower() != "https" or parsed.username or parsed.password or port not in (None, 443):
        raise ValueError("Use uma URL HTTPS pública do Lichess ou Chess.com.")
    path = parsed.path.rstrip("/")
    if host in ("lichess.org", "www.lichess.org"):
        match = re.fullmatch(r"/([A-Za-z0-9]{8})(?:/(?:white|black))?", path)
        if not match:
            raise ValueError("URL de partida do Lichess inválida.")
        pgn = _get("https://lichess.org/game/export/" + match.group(1), "application/x-chess-pgn")
    elif host in ("chess.com", "www.chess.com"):
        match = re.fullmatch(r"/(?:game/(live|daily)|(live|daily)/game)/(\d{1,20})", path)
        if not match:
            raise ValueError("URL de partida do Chess.com inválida.")
        kind, game_id = match.group(1) or match.group(2), match.group(3)
        game = _json("https://www.chess.com/callback/" + kind + "/game/" + game_id)
        if not isinstance(game, dict):
            raise ValueError("Dados da partida inválidos.")
        nested = game.get("game")
        pgn = game.get("pgn") or (nested.get("pgn") if isinstance(nested, dict) else None)
        if not isinstance(pgn, str) or not pgn.strip():
            names, months = _find_metadata(game)
            pgn = None
            for name in names:
                for year, month in months:
                    try:
                        archive = _json(f"https://api.chess.com/pub/player/{name}/games/{year:04d}/{month:02d}")
                    except ValueError:
                        continue
                    if isinstance(archive, dict) and isinstance(archive.get("games"), list):
                        for entry in archive["games"]:
                            if isinstance(entry, dict):
                                game_url = entry.get("url", "")
                                if isinstance(game_url, str) and re.fullmatch(r"https://(?:www\.)?chess\.com/(?:game/)?" + kind + r"/(?:game/)?" + game_id + r"/?", game_url, re.IGNORECASE):
                                    pgn = entry.get("pgn")
                                    break
                    if pgn:
                        break
                if pgn:
                    break
    else:
        raise ValueError("Use uma URL do Lichess ou Chess.com.")
    if not isinstance(pgn, str) or not pgn.strip():
        raise ValueError("O PGN não está disponível para esta partida pública.")
    return pgn
