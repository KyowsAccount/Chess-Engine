"""Read a cropped, top-down 2D chess diagram using python-chess piece artwork."""
import io
from functools import lru_cache

import cairosvg
import chess
import chess.svg
import numpy as np
from PIL import Image


def descriptor(tile):
    pixels = np.asarray(tile.convert("RGB"), dtype=float)
    corners = [pixels[y:y+4, x:x+4] for y in (2, 42) for x in (2, 42)]
    background = np.median(np.concatenate([c.reshape(-1, 3) for c in corners]), axis=0)
    mask = np.max(abs(pixels - background), axis=2) > 37
    # Edge coordinates, frames and JPEG artifacts often appear in the corners.
    mask[:3] = mask[-3:] = False
    mask[:, :3] = mask[:, -3:] = False
    for y in (slice(0, 9), slice(-9, None)):
        for x in (slice(0, 8), slice(-8, None)):
            mask[y, x] = False
    if mask.sum() < 45:
        return None
    yy, xx = np.where(mask)
    box = (xx.min(), yy.min(), xx.max()+1, yy.max()+1)
    silhouette = Image.fromarray(np.uint8(mask)*255)
    tone = Image.fromarray(np.uint8(np.where(mask, pixels.mean(axis=2), 128)))
    return np.stack([np.asarray(im.crop(box).resize((24, 28)), dtype=float)/255
                     for im in (silhouette, tone)])


@lru_cache(maxsize=1)
def templates():
    examples = {}
    for symbol in "KQRBNPkqrbnp":
        svg = chess.svg.piece(chess.Piece.from_symbol(symbol))
        data = cairosvg.svg2png(bytestring=svg.encode(), output_width=48, output_height=48)
        piece = Image.open(io.BytesIO(data)).convert("RGBA")
        bg = Image.new("RGBA", piece.size, "#a1b79b")
        bg.alpha_composite(piece)
        examples[symbol] = descriptor(bg)
    return examples


def read_diagram(image, flipped=False):
    if min(image.size) < 96 or abs(image.width/image.height-1) > 0.06:
        raise ValueError("Recorte apenas o quadrado do tabuleiro, visto de cima.")
    picture = image.convert("RGB").resize((384, 384), Image.Resampling.LANCZOS)
    board = chess.Board.empty()
    for row in range(8):
        for col in range(8):
            x, y = 48*col, 48*row
            desc = descriptor(picture.crop((x, y, x+48, y+48)))
            if desc is None:
                continue
            symbol = min(templates(), key=lambda s: np.mean(abs(templates()[s]-desc)))
            square = chess.square(7-col if flipped else col, row if flipped else 7-row)
            board.set_piece_at(square, chess.Piece.from_symbol(symbol))
    return board.board_fen()
