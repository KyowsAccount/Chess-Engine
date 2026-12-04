import io
import unittest
from unittest.mock import MagicMock, patch

import cairosvg
import chess
import chess.engine
import chess.svg
from PIL import Image

from app import load_game, photo_move
from endgame_review import apply_tablebase
from tablebase import probe_tablebase
from engine import BOOK, SEARCH_DEPTH, classify, components, expectation, opening_key, review
from vision import read_diagram


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        # Keep tactical fixtures quick. Production depth is checked separately.
        override = patch("engine.SEARCH_DEPTH", 12)
        override.start()
        self.addCleanup(override.stop)
        offline = patch("tablebase._fetch", return_value=None)
        offline.start()
        self.addCleanup(offline.stop)

    def test_tablebase_corrects_recommendation_and_mate_perspective(self):
        board = chess.Board("8/8/8/8/8/5kq1/8/7K b - - 0 41")
        played = board.parse_san("Qg2#")
        best = {"uci": played.uci(), "san": "Qg2#", "expectation": 1}
        proof = {"expectation": 1, "best": best, "played": best, "moves": [best]}
        review_data = {"bestUci": "g3f2", "label": "Erro", "priorWhiteMate": 3,
                       "whiteMate": -1, "mateEvent": "allowed"}
        with patch("endgame_review.probe_tablebase", return_value=proof):
            result = apply_tablebase(review_data, board, played)
        self.assertEqual((result["best"], result["label"], result["whiteExpectation"]), ("Qg2#", "Melhor", 0))
        self.assertIsNone(result["priorWhiteMate"])
        self.assertIsNone(result["mateEvent"])
        self.assertEqual(result["whiteMate"], -1)

    def test_tablebase_interprets_child_from_opponents_perspective(self):
        board = chess.Board("8/8/8/8/8/5kq1/8/7K b - - 0 41")
        played = board.parse_san("Qg2#")
        moves = [{"uci": m.uci(), "category": "loss" if m == played else "draw"}
                 for m in board.legal_moves]
        with patch("tablebase._fetch", return_value={"category": "win", "moves": moves}):
            result = probe_tablebase(board, played)
        self.assertEqual((result["expectation"], result["played"]["wdl"]), (1, 2))
        self.assertEqual(result["best"]["uci"], played.uci())
        with patch("tablebase._fetch", return_value={"category": "win", "moves": []}):
            self.assertIsNone(probe_tablebase(board, played))

    def test_production_depth_and_annotation_thresholds(self):
        self.assertGreaterEqual(SEARCH_DEPTH, 24)
        for loss, label in ((.02,"Excelente"),(.05,"Bom"),(.10,"Imprecisão"),
                            (.15,"Erro"),(.151,"Capivarada")):
            self.assertEqual(classify(loss, False, .80, .50), label)
        self.assertEqual(classify(0,True,.98,.97), "Melhor")
        self.assertEqual(classify(0,True,.86,.50), "Ótimo")

    def test_expected_points_calibration(self):
        self.assertAlmostEqual(expectation(chess.engine.Cp(100)), .5910259)
        self.assertEqual(expectation(chess.engine.Cp(0)), .5)
        self.assertAlmostEqual(expectation(chess.engine.Cp(-100)), 1-expectation(chess.engine.Cp(100)))
        self.assertEqual(expectation(chess.engine.Mate(2)), 1)
        self.assertEqual(expectation(chess.engine.Mate(-2)), 0)

    @staticmethod
    def variations(board, depth, *moves):
        return [{"depth": depth, "multipv": index, "pv": [chess.Move.from_uci(uci)],
                 "score": chess.engine.PovScore(score, board.turn)} for index, (uci, score) in enumerate(moves, 1)]

    @staticmethod
    def stream(*rounds):
        stream = MagicMock()
        stream.__enter__.return_value = stream
        stream.__iter__.return_value = iter(info for batch in rounds for info in batch)
        stream.wait.return_value.move = rounds[-1][0]["pv"][0]
        return stream

    def test_stable_close_search_stops_at_twenty(self):
        board = chess.Board()
        board.push_san("e4")
        stages = [self.variations(board, depth, ("e7e5", chess.engine.Cp(cp)), ("d7d5", chess.engine.Cp(cp-2)))
                  for depth, cp in ((16, 20), (20, 25))]
        stream = self.stream(*stages)
        with patch("engine.SEARCH_DEPTH", 24), patch("chess.engine.SimpleEngine.popen_uci") as start:
            analyse = start.return_value.__enter__.return_value.analysis
            analyse.return_value = stream
            result = review(board, chess.Move.from_uci("d7d5"))
        self.assertEqual([call.args[1].depth for call in analyse.call_args_list], [24])
        stream.stop.assert_called_once()
        self.assertEqual((result["depth"], result["bestUci"], result["label"]), (20, "e7e5", "Excelente"))
        self.assertEqual((result["priorWhiteCp"], result["whiteCp"]), (-25, -23))
        self.assertAlmostEqual(result["whiteExpectation"], expectation(chess.engine.Cp(-23)))
        self.assertAlmostEqual(result["priorWhiteExpectation"], expectation(chess.engine.Cp(-25)))

    def test_unstable_search_uses_same_restricted_run_for_both_scores(self):
        board = chess.Board()
        stages = [self.variations(board, depth, ("e2e4", chess.engine.Cp(40)), ("d2d4", chess.engine.Cp(29)))
                  for depth in (16, 24)]
        stages.append(self.variations(board, 24, ("g2g3", chess.engine.Cp(35)), ("e2e4", chess.engine.Cp(33))))
        original, restricted = self.stream(*stages[:2]), self.stream(stages[2])
        with patch("engine.SEARCH_DEPTH", 24), patch("chess.engine.SimpleEngine.popen_uci") as start:
            analyse = start.return_value.__enter__.return_value.analysis
            analyse.side_effect = [original, restricted]
            result = review(board, chess.Move.from_uci("g2g3"))
        self.assertEqual([call.args[1].depth for call in analyse.call_args_list], [24, 24])
        original.stop.assert_not_called()
        self.assertEqual(analyse.call_args.kwargs, {
            "multipv": 2, "root_moves": [chess.Move.from_uci("e2e4"), chess.Move.from_uci("g2g3")],
        })
        self.assertEqual((result["depth"], result["bestUci"], result["label"]), (24, "g2g3", "Melhor"))
        self.assertEqual(result["loss"], 0)
        self.assertEqual(result["priorWhiteExpectation"], result["whiteExpectation"])

    def test_mate_events_preserve_expected_points(self):
        board = chess.Board()
        for score, event, label, white_mate in [
            (chess.engine.Mate(4), "delayed", "Bom", 3),
            (chess.engine.Cp(1200), "lost", "Excelente", None),
            (chess.engine.Mate(-2), "allowed", "Capivarada", -2),
        ]:
            with self.subTest(event=event), patch("chess.engine.SimpleEngine.popen_uci") as start:
                analyse = start.return_value.__enter__.return_value.analysis
                analyse.return_value = self.stream(self.variations(
                    board, 12, ("e2e4", chess.engine.Mate(2)), ("d2d4", score)
                ))
                result = review(board, chess.Move.from_uci("d2d4"))
                self.assertEqual((result["mateEvent"], result["label"]), (event, label))
                self.assertEqual((result["priorWhiteMate"], result["whiteMate"]), (2, white_mate))
                self.assertEqual((result["priorWhiteCp"], result["whiteCp"]),
                                 (None, score.score()))

    def test_opening_transposition(self):
        for line in ("d4 d5 c4 e6 Nc3 Nf6", "c4 e6 Nc3 d5 d4 Nf6"):
            position = chess.Board()
            for san in line.split():
                position.push_san(san)
            self.assertIn("Queen's Gambit", BOOK[opening_key(position)])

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
            ("1q3r1k/6pp/7N/8/2Q5/8/8/K7 w - - 0 1", "Qg8+", "Brilhante"),
            ("8/8/8/8/8/8/2k5/K6r w - - 0 1", "Ka2", "Melhor"),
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
