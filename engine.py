"""Stockfish UCI analysis and move annotations for standard chess."""
import json
import shutil
from pathlib import Path

import chess
import chess.engine

BOOK = json.loads(Path(__file__).with_name("openings.json").read_text())

VALUE = (0, 100, 320, 330, 500, 900, 20000)
SEARCH_DEPTH = 24


def king_safety(square, color, phase):
    rank = chess.square_rank(square)
    if not color:
        rank = 7-rank
    file = chess.square_file(square)
    middle = 14*(rank == 0 and file in (1, 2, 6)) - 7*rank - 12*(file in (3, 4))
    end = 10*(min(file, 7-file) + min(rank, 7-rank)) - 25
    return (middle*phase + end*(24-phase))//24


CENTER = chess.BB_D4 | chess.BB_E4 | chess.BB_D5 | chess.BB_E5


def components(board):
    """Signed white-minus-black contributions, calibrated in centipawns."""
    material = center = attack = defense = 0
    phase = min(24, (board.knights | board.bishops).bit_count() + 2*board.rooks.bit_count() + 4*board.queens.bit_count())
    for color in chess.COLORS:
        sign = 1 if color else -1
        allies = board.occupied_co[color]
        enemies = board.occupied_co[not color]
        king = board.king(not color)
        ring = chess.BB_KING_ATTACKS[king]
        covered = 0
        for sq in chess.scan_forward(allies):
            piece = board.piece_type_at(sq)
            targets = board.attacks_mask(sq)
            covered |= targets
            # Count every occupied square once unless the opponent attacks it.
            if not board.is_attacked_by(not color, sq):
                center += sign * (14 if chess.BB_SQUARES[sq] & CENTER else 7)
            attack += sign * 4 * (targets & ring).bit_count()
            if piece != chess.KING:
                material += sign * VALUE[piece]
            else:
                defense += sign * king_safety(sq, color, phase)
            for target in chess.scan_forward(targets & enemies & ~board.kings):
                margin = VALUE[board.piece_type_at(target)] - VALUE[piece]
                attack += sign * (5 + min(28, max(0, margin)//16))
        # Defenders that can recapture reduce the pressure on attacked pieces.
        for sq in chess.scan_forward(covered & allies & ~board.kings):
            if board.is_attacked_by(not color, sq):
                defense += sign * min(32, VALUE[board.piece_type_at(sq)]//12)
        if (board.bishops & allies).bit_count() >= 2:
            attack += sign * 30
        pawns = board.pawns & allies
        files = [(pawns & mask).bit_count() for mask in chess.BB_FILES]
        for file, count in enumerate(files):
            if count:
                defense -= sign * 14 * (count - 1)
                if not any(files[max(0, file-1):file] + files[file+1:file+2]):
                    defense -= sign * 10 * count
    return material, center, attack, defense


def classify(loss, best_move, best_expectation, runner_up, *, sacrifice=False, forced=False, mate=None):
    """Loss is in expected game points, all values from the mover's perspective."""
    if best_move:
        if sacrifice and not forced and best_expectation >= 0.48 and runner_up < 0.90:
            return "Brilhante"
        if not forced and mate is None and best_expectation - runner_up >= 0.18 and (
            runner_up <= 0.25 < best_expectation or runner_up <= 0.55 and best_expectation >= 0.80
        ):
            return "Ótimo"
        return "Melhor"
    for limit, label in ((0.02, "Excelente"), (0.05, "Bom"), (0.10, "Imprecisão"), (0.20, "Erro")):
        if loss <= limit + 1e-9:
            return label
    return "Capivarada"


def opening_key(board):
    return " ".join(board.fen().split()[:4])


def review(board, move):
    if not board.is_valid() or not board.is_legal(move) or board.is_game_over():
        raise ValueError("A posição precisa admitir o lance indicado.")
    node = shutil.which("node")
    if not node:
        raise ValueError("Instale o Node.js para usar o Stockfish no servidor ou abra a versão web.")
    script = Path(__file__).parent / "vendor/stockfish/stockfish-19-lite-single.js"
    limit = chess.engine.Limit(depth=SEARCH_DEPTH)
    with chess.engine.SimpleEngine.popen_uci([node, str(script)]) as engine:
        engine.configure({"UCI_ShowWDL": True})
        lines = engine.analyse(board, limit, multipv=2)
        played = next((line for line in lines if line["pv"][0] == move), None)
        if played is None:
            played = engine.analyse(board, limit, root_moves=[move])

    # UCI engines can report a small contempt/draw score even for a position
    # where the rules have already ended the game.
    for line in [*lines, played]:
        child = board.copy(stack=True)
        child.push(line["pv"][0])
        outcome = child.outcome()
        if outcome and outcome.winner is None:
            line["score"] = chess.engine.PovScore(chess.engine.Cp(0), board.turn)
            line["wdl"] = chess.engine.PovWdl(chess.engine.Wdl(0, 1000, 0), board.turn)

    def expectation(line):
        return line["wdl"].pov(board.turn).expectation()

    best_move = lines[0]["pv"][0]
    before, after = expectation(lines[0]), expectation(played)
    loss = max(0, before-after)
    position = board.copy(stack=False)
    victim = position.piece_type_at(move.to_square) or (chess.PAWN if board.is_en_passant(move) else 0)
    piece = position.piece_type_at(move.from_square)
    position.push(move)
    offered = piece in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) and any(
        reply.to_square == move.to_square and VALUE[piece]-VALUE[victim]-VALUE[position.piece_type_at(reply.from_square)] >= 150
        for reply in position.generate_legal_captures())
    perspective = 1 if board.turn else -1
    vector = [perspective*v/100 for v in components(position)]
    score = played["score"].pov(board.turn)
    display = score.score()/100 if not score.is_mate() else (
        f"Mate em {score.mate()}" if score.mate() > 0 else f"Sofre mate em {abs(score.mate())}")
    forced = board.legal_moves.count() == 1
    runner_up = expectation(lines[1]) if len(lines)>1 else before
    label = classify(loss, move==best_move, before, runner_up,
                     forced=forced, sacrifice=offered, mate=score.mate())
    key = opening_key(position)
    return {"loss": loss, "book": key in BOOK, "opening": BOOK.get(key), "forced": forced,
            "priorWhiteExpectation": before if board.turn else 1-before,
            "whiteExpectation": after if board.turn else 1-after,
            "checkmate": position.is_checkmate(),
            "whiteMate": perspective * (max(1, score.mate()-1) if score.mate()>0 else score.mate()) if score.is_mate() else None,
            "vector": vector, "label": label, "played": board.san(move), "playedUci": move.uci(),
            "best": board.san(best_move), "bestUci": best_move.uci(), "score": display,
            "reply": position.san(played["pv"][1]) if len(played["pv"])>1 else None}
