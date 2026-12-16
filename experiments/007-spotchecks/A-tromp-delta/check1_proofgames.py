"""Item 1: independently replay every texelutil 'legal: proof:' game in python-chess.

Usage: python -I check1_proofgames.py <texel_out.txt> <out.json>

For each line '<6-field FEN> legal: proof: <SAN moves...>':
  * start from chess.Board() (standard start),
  * each token must parse (python-chess parse_san; texel writes promotions as 'b1N',
    we also accept 'b1=N') to a move that is in board.legal_moves,
  * we also record whether board.san(move) equals the token modulo '=' and '+#',
  * final 4-field FEN with en_passant='legal' must equal input's first 4 fields,
  * the final position must have a strictly legal en-passant capture
    (has_legal_en_passant() and at least one legal move with is_en_passant()).
"""
import json
import sys

import chess


def norm(tok):
    return tok.replace("=", "").rstrip("+#")


def main():
    src, outp = sys.argv[1], sys.argv[2]
    results = []
    n_legal_lines = 0
    n_pass = 0
    for lineno, line in enumerate(open(src, encoding="utf-8"), 1):
        parts = line.split()
        if len(parts) < 7 or parts[6] != "legal:":
            continue
        n_legal_lines += 1
        fen4 = " ".join(parts[:4])
        assert parts[7] == "proof:", line
        moves = parts[8:]
        board = chess.Board()
        ok = True
        err = None
        san_mismatch = 0
        for i, tok in enumerate(moves):
            try:
                mv = board.parse_san(tok)
            except ValueError:
                try:
                    t2 = tok.rstrip("+#")
                    if t2[-1] in "QRBN" and t2[-2] in "18":
                        mv = board.parse_san(t2[:-1] + "=" + t2[-1])
                    else:
                        raise
                except ValueError as e:
                    ok, err = False, f"ply {i+1} '{tok}': {e}"
                    break
            if mv not in board.legal_moves:
                ok, err = False, f"ply {i+1} '{tok}' not legal"
                break
            if norm(board.san(mv)) != norm(tok):
                san_mismatch += 1
            board.push(mv)
        final4 = " ".join(board.fen(en_passant="legal").split()[:4]) if ok else None
        ep_moves = [board.san(m) for m in board.legal_moves if board.is_en_passant(m)] if ok else []
        fen_match = ok and final4 == fen4
        ep_ok = ok and board.has_legal_en_passant() and len(ep_moves) > 0
        passed = ok and fen_match and ep_ok
        n_pass += passed
        results.append({
            "line": lineno, "fen4": fen4, "plies": len(moves), "replay_ok": ok, "error": err,
            "final_fen4": final4, "fen_match": fen_match, "legal_ep_moves": ep_moves,
            "ep_ok": ep_ok, "san_token_mismatches": san_mismatch, "pass": passed,
        })
    summary = {"legal_lines": n_legal_lines, "pass": n_pass,
               "fail": n_legal_lines - n_pass,
               "total_san_token_mismatches": sum(r["san_token_mismatches"] for r in results),
               "python_chess_version": chess.__version__}
    json.dump({"summary": summary, "results": results}, open(outp, "w"), indent=1)
    print(json.dumps(summary))
    for r in results:
        if not r["pass"]:
            print("FAIL", r)


if __name__ == "__main__":
    main()
