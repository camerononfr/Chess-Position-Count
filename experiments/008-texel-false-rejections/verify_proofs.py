"""Replay texelutil 'legal: proof: <SAN...>' lines in python-chess from the start position.
A line passes iff every move parses as a legal SAN move and the final 4-field FEN
(en_passant='legal') equals the first 4 fields of the line's FEN (after python-chess
normalises the EP field of the target the same way).
Usage: python -I verify_proofs.py <texel_output_file>  -> prints PASS/FAIL per line + totals.
"""
import sys, chess
def norm4(fen6):
    b = chess.Board(fen6)
    return " ".join(b.fen(en_passant="legal").split()[:4])
n = ok = 0
for line in open(sys.argv[1]):
    t = line.split()
    if len(t) < 8 or t[6] != "legal:" or t[7] != "proof:":
        continue
    n += 1
    target = norm4(" ".join(t[:6]))
    b = chess.Board()
    err = None
    try:
        for san in t[8:]:
            b.push(b.parse_san(san))
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
    final = " ".join(b.fen(en_passant="legal").split()[:4])
    good = err is None and final == target
    ok += good
    print(("PASS" if good else "FAIL"), len(t) - 8, "plies |", target, "|", final if good else (err or final))
print(f"TOTAL {ok}/{n} proof games verified")
