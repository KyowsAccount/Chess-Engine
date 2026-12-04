"""Confirm the game-theoretic result of eligible endgames with Syzygy."""
from tablebase import probe_tablebase


def apply_tablebase(review, board, move):
    proof = probe_tablebase(board, move)
    if not proof:
        return review
    best = proof["best"]
    for candidate in proof["moves"]:
        if candidate["uci"] == review["bestUci"] and candidate["expectation"] == proof["expectation"]:
            best = candidate
            break
    before = proof["expectation"]
    after = proof["played"]["expectation"]
    loss = before - after
    replaced = best["uci"] != review["bestUci"]
    is_best = move.uci() == best["uci"]
    if loss > 0:
        review["label"] = "Capivarada"
    elif is_best and (replaced or review["label"] not in ("Melhor", "Brilhante", "Ótimo")):
        review["label"] = "Melhor"
    elif not is_best:
        review["label"] = "Excelente"
    elif review["label"] == "Ótimo" and sum(m["expectation"] == before for m in proof["moves"]) > 1:
        review["label"] = "Melhor"

    for field, expectation in (("priorWhiteMate", before), ("whiteMate", after)):
        mate = review[field]
        if mate and (expectation != (1 if (mate > 0) == board.turn else 0)
                     or (field == "priorWhiteMate" and replaced)):
            review[field] = None
            review["mateEvent"] = None
    if review["mateEvent"] == "delayed" and review["label"] == "Excelente":
        review["label"] = "Bom"
    before_white = before if board.turn else 1-before
    after_white = after if board.turn else 1-after
    if replaced or review.get("priorWhiteExpectation") != before_white:
        review["priorWhiteCp"] = None
    if review.get("whiteExpectation") != after_white:
        review["whiteCp"] = None
    review.update(tablebase=True, best=best["san"], bestUci=best["uci"], loss=loss,
                  priorWhiteExpectation=before_white, whiteExpectation=after_white)
    return review
