"""Stockfish UCI analysis and move annotations for standard chess."""
import json
import math
import shutil
from pathlib import Path

import chess
import chess.engine

from endgame_review import apply_tablebase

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
    for limit, label in ((0.02, "Excelente"), (0.05, "Bom"), (0.10, "Imprecisão"), (0.15, "Erro")):
        if loss <= limit + 1e-9:
            return label
    return "Capivarada"


def opening_key(board):
    return " ".join(board.fen().split()[:4])


def expectation(score):
    """Calibrate centipawns to expected game points from the mover's perspective."""
    if score.is_mate():
        return float(score > chess.engine.Cp(0))
    scaled = 0.00368208 * score.score()
    odds = math.exp(-abs(scaled))
    return 1/(1+odds) if scaled >= 0 else odds/(1+odds)


def _analyse(engine, board, depth, *, root_moves=None, stop_if_stable=None):
    """Keep comparable answers from complete, exact MultiPV iterations."""
    count = min(2, len(root_moves) if root_moves else board.legal_moves.count())
    rounds = {}
    terminal_draws = {}
    with engine.analysis(board, chess.engine.Limit(depth=depth), multipv=2, root_moves=root_moves) as analysis:
        for info in analysis:
            if ("depth" not in info or not info.get("pv") or "score" not in info
                    or info.get("lowerbound") or info.get("upperbound")):
                continue
            reached = info["depth"]
            round_lines = rounds.setdefault(reached, {})
            root = info["pv"][0]
            if root not in terminal_draws:
                child = board.copy(stack=True)
                child.push(root)
                outcome = child.outcome()
                terminal_draws[root] = outcome is not None and outcome.winner is None
            if terminal_draws[root]:
                info = {**info, "score": chess.engine.PovScore(chess.engine.Cp(0), board.turn)}
            round_lines[info.get("multipv", 1)] = info
            if stop_if_stable and len(round_lines) == count:
                if stop_if_stable(reached, [round_lines[i] for i in range(1, count + 1)]):
                    analysis.stop()
                    stop_if_stable = None
        finished_move = analysis.wait().move
    for reached in sorted(rounds, reverse=True):
        round_lines = rounds[reached]
        if len(round_lines) == count and round_lines[1]["pv"][0] == finished_move:
            return [round_lines[i] for i in range(1, count + 1)]
    raise ValueError("A busca terminou sem variantes comparáveis. Tente analisar novamente.")


def _quiet_best(lines, played, color, depth):
    if (played is None or len(lines) != 2
            or any(line["depth"] < depth or line["score"].pov(color).is_mate() for line in lines)):
        return None
    best, second = (expectation(line["score"].pov(color)) for line in lines)
    actual = expectation(played["score"].pov(color))
    return lines[0]["pv"][0] if 0.35 <= best <= 0.65 and best-actual <= 0.012 and abs(best-second) < 0.10 else None


def _search(engine, board, move, offered):
    previous_best = None

    def stop_if_stable(depth, lines):
        nonlocal previous_best
        if depth not in (16, 20):
            return False
        played = next((line for line in lines if line["pv"][0] == move), None)
        stable_best = _quiet_best(lines, played, board.turn, depth)
        if depth == 16:
            previous_best = stable_best
            return False
        return stable_best is not None and stable_best == previous_best

    deepest = min(SEARCH_DEPTH, 24)
    allow_early_stop = deepest > 20 and not offered
    lines = _analyse(engine, board, deepest, stop_if_stable=stop_if_stable if allow_early_stop else None)
    played = next((line for line in lines if line["pv"][0] == move), None)
    runner_up = expectation(lines[1]["score"].pov(board.turn)) if len(lines) > 1 else None
    if played is None:
        lines = _analyse(engine, board, deepest, root_moves=[lines[0]["pv"][0], move])
        played = next((line for line in lines if line["pv"][0] == move), None)
        if played is None or len(lines) != 2:
            raise ValueError("O motor não confirmou as duas alternativas.")
        runner_up = max(runner_up or 0, expectation(lines[1]["score"].pov(board.turn)))
    return lines[0], played, runner_up


def _mate_event(best_mate, played_mate):
    if best_mate is not None and 0 < best_mate < (played_mate or 0):
        return "delayed"
    if (played_mate or 0) < 0 <= (best_mate or 0):
        return "allowed"
    if (best_mate or 0) > 0 >= (played_mate or 0):
        return "lost"
    return None


def review(board, move):
    if not board.is_valid() or not board.is_legal(move) or board.is_game_over():
        raise ValueError("A posição precisa admitir o lance indicado.")
    node = shutil.which("node")
    if not node:
        raise ValueError("Instale o Node.js para usar o Stockfish no servidor ou abra a versão web.")
    position = board.copy(stack=False)
    victim = position.piece_type_at(move.to_square) or (chess.PAWN if board.is_en_passant(move) else 0)
    piece = position.piece_type_at(move.from_square)
    position.push(move)
    offered = piece in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) and any(
        reply.to_square == move.to_square and VALUE[piece]-VALUE[victim]-VALUE[position.piece_type_at(reply.from_square)] >= 150
        for reply in position.generate_legal_captures())
    script = Path(__file__).parent / "vendor/stockfish/stockfish-19-lite-single.js"
    with chess.engine.SimpleEngine.popen_uci([node, str(script)]) as engine:
        best, played, runner_up = _search(engine, board, move, offered)

    best_move = best["pv"][0]
    best_score, score = (line["score"].pov(board.turn) for line in (best, played))
    before, after = expectation(best_score), expectation(score)
    loss = max(0, before-after)
    mate_event = _mate_event(best_score.mate(), score.mate())
    perspective = 1 if board.turn else -1
    vector = [perspective*v/100 for v in components(position)]
    display = score.score()/100 if not score.is_mate() else (
        f"Mate em {score.mate()}" if score.mate() > 0 else f"Sofre mate em {abs(score.mate())}")
    forced = board.legal_moves.count() == 1
    label = classify(loss, move == best_move, before, runner_up if runner_up is not None else before,
                     forced=forced, sacrifice=offered, mate=score.mate())
    if mate_event == "delayed" and label == "Excelente":
        label = "Bom"
    key = opening_key(position)
    result = {"loss": loss, "book": key in BOOK, "opening": BOOK.get(key), "forced": forced,
            "depth": min(best["depth"], played["depth"]), "mateEvent": mate_event,
            "priorWhiteCp": best["score"].white().score(), "whiteCp": played["score"].white().score(),
            "priorWhiteMate": perspective*best_score.mate() if best_score.is_mate() else None,
            "priorWhiteExpectation": before if board.turn else 1-before,
            "whiteExpectation": after if board.turn else 1-after,
            "checkmate": position.is_checkmate(),
            "whiteMate": perspective * (max(1, score.mate()-1) if score.mate()>0 else score.mate()) if score.is_mate() else None,
            "vector": vector, "label": label, "played": board.san(move), "playedUci": move.uci(),
            "best": board.san(best_move), "bestUci": best_move.uci(), "score": display,
            "reply": position.san(played["pv"][1]) if len(played["pv"])>1 else None}
    return apply_tablebase(result, board, move)
