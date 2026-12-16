"""Check 3: replay every 'legal: proof:' line of a texelutil -f output file in python-chess.

Usage: python -I replay_proofs.py <texel_output_file> [<texel_output_file> ...]

For each legal line: start from chess.Board() (standard start), resolve each SAN token to a move
that is in board.legal_moves (strictly legal), push it, and at the end compare the first 4 FEN
fields of board.fen(en_passant='legal') with the first 4 fields of the target FEN on that line.
Texel writes promotions without '=' (e.g. 'f1B'); python-chess's SAN parser accepts that form.
We do NOT reuse the experiment-002 parser.  As an extra (informational) check we compare each
token with python-chess's own SAN for the resolved move, after stripping '=' and check markers."""
import re
import sys

import chess

TOKEN_RE = re.compile(r"^(O-O-O|O-O|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](=?[QRBN])?)[+#]?$")


def strip(s: str) -> str:
    return s.replace("=", "").rstrip("+#")


def replay(fen: str, moves):
    board = chess.Board()
    san_mismatch = 0
    auto_draw_ply = None
    for ply, tok in enumerate(moves):
        if not TOKEN_RE.match(tok):
            return False, f"ply {ply}: unrecognised token {tok!r}", san_mismatch, auto_draw_ply
        try:
            mv = board.parse_san(tok)
        except ValueError as e:
            return False, f"ply {ply}: cannot parse {tok!r}: {e}", san_mismatch, auto_draw_ply
        if mv not in board.legal_moves:  # redundant with parse_san, kept explicit
            return False, f"ply {ply}: {tok!r} not legal", san_mismatch, auto_draw_ply
        if strip(board.san(mv)) != strip(tok):
            san_mismatch += 1
        board.push(mv)
        if auto_draw_ply is None and (board.is_fivefold_repetition() or board.is_seventyfive_moves()):
            auto_draw_ply = ply + 1
    got = board.fen(en_passant="legal").split()[:4]
    want = fen.split()[:4]
    if got != want:
        return False, f"final FEN mismatch: got {' '.join(got)} want {' '.join(want)}", san_mismatch, auto_draw_ply
    return True, f"OK {len(moves)} plies", san_mismatch, auto_draw_ply


def main():
    for path in sys.argv[1:]:
        n_legal = n_ok = 0
        print(f"=== {path}")
        with open(path, encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                parts = line.split()
                if len(parts) < 7:
                    continue
                fen = " ".join(parts[:6])
                if parts[6] != "legal:":
                    continue
                n_legal += 1
                if len(parts) < 8 or parts[7] != "proof:":
                    print(f"line {lineno}: legal without proof: {line.strip()[:200]}")
                    continue
                ok, msg, mism, ad = replay(fen, parts[8:])
                n_ok += ok
                print(f"line {lineno}\t{'PASS' if ok else 'FAIL'}\t{msg}\tsan_token_diffs={mism}"
                      f"\tauto_draw_at_ply={ad}\t{' '.join(parts[:4])}")
        print(f"SUMMARY {path}: legal lines={n_legal} replay PASS={n_ok} FAIL={n_legal - n_ok}")


if __name__ == "__main__":
    main()
