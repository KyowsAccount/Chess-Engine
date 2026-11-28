"""Small deterministic three-ply chess engine. All internal scores favor the mover."""
import json
from pathlib import Path

import chess

BOOK = json.loads(Path(__file__).with_name("openings.json").read_text())

VALUE = (0, 100, 320, 330, 500, 900, 20000)
MATE = 100000
INFINITY = MATE + 1


def square_bonuses(square):
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    inner = min(file, 7-file)
    center = inner + min(rank, 7-rank)
    return (0, 7*max(rank-1, 0) + 4*inner + 10*(rank in (3, 4) and file in (3, 4)),
            12*center-45, 5*center+5*(rank > 0)-20, 2*inner+12*(rank == 6),
            2*center-4*max(rank-1, 0), 14*(rank == 0 and file in (1, 2, 6))-7*rank-12*(file in (3, 4)),
            10*center-25)


WHITE = tuple(map(square_bonuses, chess.SQUARES))
BONUSES = (tuple(WHITE[chess.square_mirror(s)] for s in chess.SQUARES), WHITE)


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
            center += sign * 9 * (targets & CENTER).bit_count()
            attack += sign * 4 * (targets & ring).bit_count()
            if piece != chess.KING:
                material += sign * VALUE[piece]
                center += sign * BONUSES[color][sq][piece]
            else:
                middle, end = BONUSES[color][sq][chess.KING:]
                defense += sign * ((middle*phase + end*(24-phase))//24)
            for target in chess.scan_forward(targets & enemies & ~board.kings):
                margin = VALUE[board.piece_type_at(target)] - VALUE[piece]
                attack += sign * (5 + min(28, max(0, margin)//16))
        # Defenders that can recapture reduce the pressure on attacked pieces.
        for sq in chess.scan_forward(covered & allies & ~board.kings):
            if board.is_attacked_by(not color, sq):
                defense += sign * min(32, VALUE[board.piece_type_at(sq)]//12)
        center += sign * 14 * (allies & CENTER).bit_count()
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


def evaluate(board):
    score = sum(components(board))
    return score if board.turn else -score


def ordered(board, moves):
    bonuses = BONUSES[board.turn]

    def priority(move):
        piece = board.piece_type_at(move.from_square)
        victim = board.piece_type_at(move.to_square) or (chess.PAWN if board.is_en_passant(move) else 0)
        if victim or move.promotion:
            return 30000 + 10*(VALUE[victim]+VALUE[move.promotion or 0])-VALUE[piece]
        return bonuses[move.to_square][piece] - bonuses[move.from_square][piece]

    return sorted(moves, key=priority, reverse=True)


def search(board, depth, ply, alpha, beta):
    checked = board.is_check()
    moves = board.generate_legal_moves()
    first = next(moves, None)
    if first is None:
        return -MATE+ply if checked else 0
    if board.is_insufficient_material() or board.halfmove_clock >= 150 or (
        board.halfmove_clock >= 16 and board.is_fivefold_repetition()
    ):
        return 0
    best = -INFINITY
    if depth <= 0 and (not checked or depth <= -4):
        best = evaluate(board)
        if depth <= -4 or best >= beta:
            return best
        alpha = max(alpha, best)
        moves = list(board.generate_legal_captures())
        if depth == 0:
            moves.extend(m for m in board.generate_legal_moves()
                         if not board.is_capture(m) and not m.promotion and board.gives_check(m))
        promotion_rank = chess.BB_RANK_7 if board.turn else chess.BB_RANK_2
        for move in board.generate_legal_moves(from_mask=board.pawns & promotion_rank):
            if move.promotion and not board.is_capture(move):
                moves.append(move)
    else:
        moves = [first, *moves]
    for candidate in ordered(board, moves):
        board.push(candidate)
        score = -search(board, depth-1, ply+1, -beta, -alpha)
        board.pop()
        best = max(best, score)
        alpha = max(alpha, best)
        if alpha >= beta:
            break
    return best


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


def review(board, move, *, depth=3):
    if not board.is_valid() or not board.is_legal(move) or board.is_game_over():
        raise ValueError("A posição precisa admitir o lance indicado.")
    pos = board.copy()
    candidates = ordered(pos, pos.legal_moves)
    candidates.remove(move)
    best_move, best = move, -INFINITY
    alternative = -INFINITY
    offered = False
    for candidate in [move, *candidates]:
        victim = pos.piece_type_at(candidate.to_square) or (chess.PAWN if pos.is_en_passant(candidate) else 0)
        piece = pos.piece_type_at(candidate.from_square)
        pos.push(candidate)
        if candidate == move and piece in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
            offered = any(reply.to_square == candidate.to_square and
                          VALUE[piece] - VALUE[victim] - VALUE[pos.piece_type_at(reply.from_square)] >= 150
                          for reply in pos.generate_legal_captures())
        score = -search(pos, depth-1, 1, -INFINITY, min(INFINITY, -best + 150))
        pos.pop()
        if candidate == move:
            played = score
        if candidate != move:
            alternative = max(alternative, score)
        if score > best:
            best_move, best = candidate, score
    display = played / 100
    if abs(played) > MATE-1000:
        distance = (MATE-abs(played)+1)//2
        display = f"Mate em {distance}" if played > 0 else f"Sofre mate em {distance}"
    label = classify(best, played, forced=not candidates,
                     book=move.uci() in BOOK.get(" ".join(board.fen().split()[:3]), []),
                     unique=played-alternative >= 150, sacrifice=offered)
    if label == "Capivarada" and depth == 3 and played != -MATE+2:
        return review(board, move, depth=4)
    pos.push(move)
    perspective = 1 if board.turn else -1
    vector = [perspective * v / 100 for v in components(pos)]
    return {"vector": vector, "label": label, "played": board.san(move), "best": board.san(best_move), "score": display}
