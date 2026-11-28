import argparse
import base64
import binascii
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import chess
import chess.pgn
from PIL import Image, UnidentifiedImageError

from engine import BOOK, opening_key, review
from importer import fetch_pgn
from vision import read_diagram


def load_game(data):
    pgn = fetch_pgn(data["url"]) if data.get("url") else data["pgn"]
    game = chess.pgn.read_game(io.StringIO(pgn))
    if not game or game.errors or not game.mainline_moves():
        raise ValueError("Forneça um PGN válido com pelo menos um lance.")
    board = game.board()
    if type(board) is not chess.Board or board.chess960 or not board.is_valid():
        raise ValueError("A análise aceita partidas de xadrez clássico.")
    turns = []
    opening = BOOK.get(opening_key(board))
    for move in game.mainline_moves():
        turns.append({"fen": board.fen(), "uci": move.uci(), "san": board.san(move)})
        board.push(move)
        opening = BOOK.get(opening_key(board)) or opening
        turns[-1]["opening"] = opening
    return {"white": game.headers.get("White","?"), "black": game.headers.get("Black","?"), "turns": turns, "start": game.board().fen(), "end": board.fen(),
            "players": " × ".join(game.headers.get(key, "?") for key in ("White", "Black"))}


def diagrams(data):
    raw = base64.b64decode(data["image"], validate=True)
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height > 4_000_000:
            raise ValueError("Reduza a imagem antes de enviar.")
        return {"placement": read_diagram(im, data.get("flipped", False))}


def photo_move(data):
    board = chess.Board(data["fen"])
    if not board.is_valid():
        raise ValueError("Confira as peças, o lado a jogar, o roque e o en passant na posição inicial.")
    after = chess.Board.empty()
    after.set_board_fen(data["after"])
    for move in list(board.legal_moves):
        board.push(move)
        matches = board.board_fen() == after.board_fen()
        board.pop()
        if matches:
            return review(board, move)
    raise ValueError("As posições precisam diferir por um lance legal. Confira as duas leituras e os direitos especiais.")


def analyze(data):
    board = chess.Board(data["fen"])
    for previous in data.get("history", []):
        board.push_uci(previous)
    if not board.is_valid():
        raise ValueError("Posição inválida.")
    return review(board, board.parse_uci(data["uci"]))


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, content, mime):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/":
            self.reply(200, Path(__file__).with_name("index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/web/pieces.svg":
            self.reply(200, Path(__file__).with_name("web").joinpath("pieces.svg").read_bytes(), "image/svg+xml")
        else:
            self.send_error(404)

    def do_POST(self):
        routes = {"/game": load_game, "/diagram": diagrams, "/photo-move": photo_move, "/review": analyze}
        if self.path not in routes:
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4_000_000:
                raise ValueError("Entrada muito grande ou vazia.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Dados inválidos.")
            result = routes[self.path](data)
            status = 200
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, binascii.Error,
                UnidentifiedImageError, Image.DecompressionBombError) as exc:
            result, status = {"error": str(exc)}, 400
        self.reply(status, json.dumps(result).encode(), "application/json; charset=utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
