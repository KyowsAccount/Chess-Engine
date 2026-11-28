import io
import unittest

import cairosvg
import chess
import chess.svg
from PIL import Image

from app import load_game, photo_move
from engine import components, review
from vision import read_diagram


class AnalysisTests(unittest.TestCase):
    def test_pgn_and_forced_mate(self):
        game = load_game({"pgn": "1. f3 e5 2. g4 Qh4# 0-1"})
        self.assertEqual(len(game["turns"]), 4)
        before, last = game["turns"][-2:]
        for turn, score, label in [(before, "Sofre mate em 1", "Capivarada"), (last, "Mate em 1", "Melhor")]:
            result = review(chess.Board(turn["fen"]), chess.Move.from_uci(turn["uci"]))
            self.assertEqual((result["score"], result["label"]), (score, label))

    def test_signed_components(self):
        self.assertEqual(components(chess.Board()), (0, 0, 0, 0))
        board = chess.Board("4k3/8/8/3P4/8/8/8/4K3 w - - 0 1")
        self.assertEqual(components(board)[0], 100)
        self.assertEqual(components(board), tuple(-v for v in components(board.mirror())))

    def test_occupied_square_contested_by_enemy(self):
        # The king defends a2 in both positions. The pawn attacks a2 only on b3.
        attacked = chess.Board("7k/8/8/8/8/1p6/R7/K7 w - - 0 1")
        clear = chess.Board("7k/8/8/8/1p6/8/R7/K7 w - - 0 1")
        self.assertEqual(components(clear)[1] - components(attacked)[1], 7)

    def test_legal_trap_accepting_the_queen_allows_mate(self):
        board = chess.Board("rn1qkbnr/ppp2p1p/3p2p1/4p3/2B1P1b1/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 0 5")
        self.assertEqual(review(board, board.parse_san("Nxe5"))["best"], "Nxe5")
        board.push_san("Nxe5")
        response = review(board, board.parse_san("Bxd1"))
        self.assertEqual(response["score"], "Sofre mate em 2")
        self.assertNotEqual(response["best"], "Bxd1")

    def test_special_review_labels(self):
        cases = [
            (chess.STARTING_FEN, "e4", "Livro"),
            ("1q3r1k/6pp/7N/8/2Q5/8/8/K7 w - - 0 1", "Qg8+", "Brilhante"),
            ("3q2k1/8/8/8/8/8/8/3Q2K1 w - - 0 1", "Qxd8+", "Ótimo"),
            ("8/8/8/8/8/8/2k5/K6r w - - 0 1", "Ka2", "Forçado"),
        ]
        for fen, san, label in cases:
            with self.subTest(san=san):
                board = chess.Board(fen)
                self.assertEqual(review(board, board.parse_san(san))["label"], label)

    def test_stalemate_and_underpromotion(self):
        for fen, san in [("7k/5K2/8/6Q1/8/8/8/8 w - - 0 1", "Qg6"),
                         ("7k/P7/1K6/8/8/8/8/8 w - - 0 1", "a8=N")]:
            board = chess.Board(fen)
            self.assertEqual(review(board, board.parse_san(san))["score"], 0)
            self.assertEqual(board.fen(), fen)

    def test_diagrams_both_orientations(self):
        board = chess.Board()
        for san in ("d4", "Nf6", "Bg5"):
            board.push_san(san)
        for orientation in chess.COLORS:
            raw = chess.svg.board(board, orientation=orientation, coordinates=False, size=481)
            image = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=raw.encode())))
            self.assertEqual(read_diagram(image, not orientation), board.board_fen())

    def test_special_photo_moves(self):
        for fen, move in [("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "O-O"),
                          ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "exd6")]:
            board = chess.Board(fen)
            board.push_san(move)
            self.assertEqual(photo_move({"fen": fen, "after": board.board_fen()})["played"], move)

    def test_no_legal_transition(self):
        with self.assertRaises(ValueError):
            photo_move({"fen": chess.STARTING_FEN, "after": chess.Board().board_fen()})
