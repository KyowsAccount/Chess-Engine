"""Stockfish UCI analysis and move annotations for standard chess."""
import json
import shutil
from pathlib import Path

import chess
import chess.engine

BOOK = json.loads(Path(__file__).with_name("openings.json").read_text())

VALUE = (0, 100, 320, 330, 500, 900, 20000)
MATE = 100000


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


def classify(best, played, *, forced=False, book=False, unique=False, sacrifice=False):
    if forced:
        return "Forçado"
    if book:
        return "Livro"
    if best == played and sacrifice and played >= -30:
        return "Brilhante"
    if best == played and unique and abs(played) < MATE-1000:
        return "Ótimo"
    if best > MATE-1000 and abs(played) < MATE-1000 and played >= -100:
        return "Falta"
    if 180 <= best < MATE-1000 and -80 <= played <= 50:
        return "Falta"
    if best == played:
        return "Melhor"
    if best < -MATE+1000:
        return "Bom"
    if played < -MATE+1000:
        return "Capivarada"
    if best > MATE-1000:
        if played > MATE-1000:
            return "Excelente"
        return "Erro" if played >= 200 else "Capivarada"
    for limit, label in ((25, "Excelente"), (60, "Bom"), (120, "Imprecisão"), (250, "Erro")):
        if best-played <= limit:
            return label
    return "Capivarada"


def review(board, move):
    if not board.is_valid() or not board.is_legal(move) or board.is_game_over():
        raise ValueError("A posição precisa admitir o lance indicado.")
    node = shutil.which("node")
    if not node:
        raise ValueError("Instale o Node.js para usar o Stockfish no servidor ou abra a versão web.")
    script = Path(__file__).parent / "vendor/stockfish/stockfish-19-lite-single.js"
    limit = chess.engine.Limit(depth=12)
    with chess.engine.SimpleEngine.popen_uci([node, str(script)]) as engine:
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

    def numeric(line):
        return line["score"].pov(board.turn).score(mate_score=MATE)

    def line_vector(line):
        position = board.copy(stack=False)
        for step in line["pv"][:2]:
            position.push(step)
        return sum(components(position)) * (1 if board.turn else -1)

    best = lines[0]
    best_move = best["pv"][0]
    top = numeric(best)
    value = min(top, numeric(played))
    # Compare the four factors after each line's strongest reply. Keep this
    # correction small and preserve Stockfish's best move and all mate scores.
    if value < top and max(abs(value), abs(top)) < MATE-1000:
        correction = max(-12, min(12, round((line_vector(played)-line_vector(best))/8)))
        value = min(top-1, value+correction)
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
    label = classify(top, value, forced=board.legal_moves.count()==1,
                     book=move.uci() in BOOK.get(" ".join(board.fen().split()[:3]), []),
                     unique=move==best_move and len(lines)>1 and top-numeric(lines[1])>=150,
                     sacrifice=offered)
    return {"vector": vector, "label": label, "played": board.san(move), "playedUci": move.uci(),
            "best": board.san(best_move), "bestUci": best_move.uci(), "score": display,
            "reply": position.san(played["pv"][1]) if len(played["pv"])>1 else None}
