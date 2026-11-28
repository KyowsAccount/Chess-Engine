import json
import unittest
from unittest.mock import patch

from importer import fetch_pgn


class ImporterTests(unittest.TestCase):
    def test_lichess(self):
        with patch("importer._get", return_value="[Event \"Test\"]\n\n1. e4 *") as get:
            self.assertIn("1. e4", fetch_pgn("https://lichess.org/abcdefgh/black#4"))
            get.assert_called_once_with("https://lichess.org/game/export/abcdefgh", "application/x-chess-pgn")

    def test_chess_direct_pgn(self):
        with patch("importer._get", return_value=json.dumps({"game": {"pgn": "1. e4 *"}})):
            self.assertEqual(fetch_pgn("https://www.chess.com/game/live/123"), "1. e4 *")

    def test_chess_archive(self):
        metadata = {"game": {"players": [{"username": "player-one"}], "endTime": 1704067200}}
        archive = {"games": [{"url": "https://www.chess.com/game/live/123", "pgn": "1. d4 *"}]}
        with patch("importer._get", side_effect=[json.dumps(metadata), json.dumps(archive)]) as get:
            self.assertEqual(fetch_pgn("https://www.chess.com/game/live/123"), "1. d4 *")
            self.assertIn("/player/player-one/games/2024/01", get.call_args.args[0])

    def test_shared_links_and_query_archive_when_callback_blocked(self):
        archive = {"games": [{"url": "https://www.chess.com/game/live/123", "pgn": "1. d4 *"}]}
        with patch("importer._get", side_effect=[ValueError("blocked"), json.dumps(archive)]) as get:
            self.assertEqual(fetch_pgn("https://www.chess.com/analysis/game/live/123?username=player&date=2024-01-03"), "1. d4 *")
            self.assertIn("/player/player/games/2024/01", get.call_args.args[0])
        with patch("importer._get", return_value="1. e4 *") as get:
            self.assertEqual(fetch_pgn("https://lichess.org/abcdefghABCD/black#5"), "1. e4 *")
            self.assertIn("/export/abcdefgh", get.call_args.args[0])

    def test_username_only_scans_public_archives(self):
        listing = {"archives": ["https://api.chess.com/pub/player/player/games/2024/01"]}
        archive = {"games": [{"url": "https://www.chess.com/game/live/123", "pgn": "1. d4 *"}]}
        with patch("importer._get", side_effect=[ValueError("blocked"), json.dumps(listing), json.dumps(archive)]):
            self.assertEqual(fetch_pgn("https://chess.com/game/live/123?user=player"), "1. d4 *")

    def test_reject_untrusted_urls(self):
        for url in ("http://lichess.org/abcdefgh", "https://lichess.org.evil.test/abcdefgh", "https://evil.test@lichess.org:444/abcdefgh", "https://chess.com/game/live/not-a-number", "https://lichess.org/game/export/abcdefgh"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                fetch_pgn(url)

    def test_empty_game(self):
        with patch("importer._get", return_value=""), self.assertRaises(ValueError):
            fetch_pgn("https://lichess.org/abcdefgh")


if __name__ == "__main__":
    unittest.main()
