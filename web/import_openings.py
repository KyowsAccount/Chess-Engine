"""Build the transposition index from the five CC0 lichess-org/chess-openings TSVs."""
import csv
import json
from pathlib import Path
import sys

import chess

positions = {}
named_depth = {}
for group in "abcde":
    with (Path(sys.argv[1]) / f"{group}.tsv").open(encoding="utf-8") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            board = chess.Board()
            for token in row["pgn"].split():
                if token.endswith("."):
                    continue
                board.push_san(token)
                key = " ".join(board.fen().split()[:4])
                positions.setdefault(key, None)
            if board.ply() > named_depth.get(key, -1):
                positions[key] = f'{row["eco"]} · {row["name"]}'
                named_depth[key] = board.ply()
destination = Path(__file__).resolve().parents[1] / "openings.json"
destination.write_text(json.dumps(positions, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
