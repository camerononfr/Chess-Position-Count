"""Session 5, experiment 022: Diagnose the 24 unresolved pilot positions from experiments/017."""
import os
import subprocess
import chess

TEXEL = r"D:\tools\builds\texel-patched\texelutil.exe"
UNKNOWN_FILE = "experiments/017-pilot-1e7/results/unknown24.txt"

env = os.environ.copy()
env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
env["TEXEL_PATCH_EP"] = "1"
env["TEXEL_PATCH_NFI"] = "1"


def light_sq(sq):
    return (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1


def piece_summary(b: chess.Board):
    out = []
    for col, tag in ((chess.WHITE, "W"), (chess.BLACK, "B")):
        q = len(b.pieces(chess.QUEEN, col))
        r = len(b.pieces(chess.ROOK, col))
        bs = b.pieces(chess.BISHOP, col)
        lb = sum(1 for s in bs if light_sq(s))
        db = len(bs) - lb
        n = len(b.pieces(chess.KNIGHT, col))
        p = len(b.pieces(chess.PAWN, col))
        prom = max(q-1,0) + max(r-2,0) + max(lb-1,0) + max(db-1,0) + max(n-2,0)
        tot = 1 + q + r + lb + db + n + p
        out.append(f"{tag}:tot={tot}(Q{q}R{r}B{lb}/{db}N{n}P{p},prom>={prom},p+pr={p+prom})")
    return " ".join(out)


with open(UNKNOWN_FILE) as f:
    lines = [ln.strip() for ln in f if ln.strip()]

print(f"Loaded {len(lines)} unresolved pilot positions.")
for i, ln in enumerate(lines, 1):
    toks = ln.split()
    fen = " ".join(toks[:6])
    b = chess.Board(fen)
    men = len(b.piece_map())
    caps = 32 - men
    in_chk = b.is_check()
    checkers = [chess.square_name(s) for s in b.checkers()]
    # Extract info
    info_idx = ln.find("info:")
    info_str = ln[info_idx:] if info_idx >= 0 else ""
    # Extract path
    path_idx = ln.find("path:")
    fail_idx = ln.find("fail:")
    path_str = ln[path_idx + 5:fail_idx].strip() if path_idx >= 0 and fail_idx >= 0 else ""
    path_moves = path_str.split() if path_str else []
    # Replay path to see position after path
    pb = chess.Board()
    path_caps = 0
    for san in path_moves:
        m = pb.parse_san(san)
        if pb.is_capture(m):
            path_caps += 1
        pb.push(m)
    rem_caps = caps - path_caps

    # Run texelutil revmoves on goal FEN
    p = subprocess.run([TEXEL, "revmoves", fen], capture_output=True, text=True, env=env)
    revmoves = [x.strip() for x in p.stdout.splitlines() if x.strip()]
    print(f"\n[{i:2d}] {fen}")
    print(f"     men={men} caps={caps} path_len={len(path_moves)} path_caps={path_caps} rem_caps={rem_caps} "
          f"in_chk={in_chk} checkers={checkers} revmoves={len(revmoves)}")
    print(f"     {piece_summary(b)}")
    print(f"     {info_str}")
    if len(revmoves) <= 15:
        print(f"     revmoves_list: {revmoves}")
    else:
        print(f"     revmoves_sample (first 10): {revmoves[:10]}")
