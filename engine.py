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


def evaluate(board):
    phase = min(24, (board.knights | board.bishops).bit_count() + 2*board.rooks.bit_count() + 4*board.queens.bit_count())
    totals = [0, 0]
    for color in chess.COLORS:
        bonuses = BONUSES[color]
        for piece in range(chess.PAWN, chess.KING):
            squares = board.pieces_mask(piece, color)
            totals[color] += VALUE[piece]*squares.bit_count() + sum(bonuses[s][piece] for s in chess.scan_forward(squares))
        if board.pieces_mask(chess.BISHOP, color).bit_count() >= 2:
            totals[color] += 30
        pawns = board.pieces_mask(chess.PAWN, color)
        files = [(pawns & mask).bit_count() for mask in chess.BB_FILES]
        for file, count in enumerate(files):
            if count:
                totals[color] -= 14 * (count - 1)
                if not any(files[max(0, file-1):file] + files[file+1:file+2]):
                    totals[color] -= 10 * count
        middle, end = bonuses[board.king(color)][chess.KING:]
        totals[color] += (middle*phase + end*(24-phase))//24
    return totals[board.turn] - totals[not board.turn]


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
    if depth <= 0 and (not checked or depth <= -2):
        best = evaluate(board)
        if depth <= -2 or best >= beta:
            return best
        alpha = max(alpha, best)
        moves = list(board.generate_legal_captures())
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


def review(board, move):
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
        score = -search(pos, 2, 1, -INFINITY, min(INFINITY, -best + 150))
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
    return {"label": classify(best, played, forced=not candidates,
                              book=move.uci() in BOOK.get(" ".join(board.fen().split()[:3]), []),
                              unique=played-alternative >= 150, sacrifice=offered), "played": pos.san(move), "best": pos.san(best_move), "score": display}
