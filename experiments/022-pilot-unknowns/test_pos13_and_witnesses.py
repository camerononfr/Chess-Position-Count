"""Session 5, experiment 022:
1. Try multiple texel seeds (1..12) and modes on Position #13 (without NFI) to document everything tried.
2. Test our automatic Stage-2 fallback (Stage 2 without NFI + revmoves predecessor fallback on Stage-2 illegal)
   on the C9 witness, the C10 witness, and Position #13!
"""
import concurrent.futures
import glob
import os
import subprocess
import time
import chess

TEXEL = r"D:\tools\builds\texel-patched\texelutil.exe"
OUT_DIR = "experiments/022-pilot-unknowns/pos13_and_witnesses"
os.makedirs(OUT_DIR, exist_ok=True)

POS13 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1"
C9_WITNESS = "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq - 0 1"
C10_WITNESS = "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq - 0 1"


def make_env(ep=True, nfi=False):
    env = os.environ.copy()
    env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
    env.pop("TEXEL_PATCH_EP", None)
    env.pop("TEXEL_PATCH_NFI", None)
    if ep:
        env["TEXEL_PATCH_EP"] = "1"
    if nfi:
        env["TEXEL_PATCH_NFI"] = "1"
    return env


def verify_proof(fen, moves_str):
    b = chess.Board()
    moves = moves_str.split()
    for san in moves:
        b.push_san(san)
    got = " ".join(b.fen(en_passant="legal").split()[:4])
    want = " ".join(fen.split()[:4])
    return got == want, len(moves)


def run_stage2(tag, fen, seed=None, rndkernel=False, ep=True, nfi=False, timeout=90):
    outbase = os.path.join(OUT_DIR, tag + "_iter")
    in_p = os.path.join(OUT_DIR, tag + "_in.txt")
    err_p = os.path.join(OUT_DIR, tag + "_err.txt")
    with open(in_p, "w") as f:
        f.write(fen + "\n")
    cmd = [TEXEL, "-j", "1", "proofgame", "-f", "-o", outbase]
    if seed is not None:
        cmd += ["-retry", "-rnd", str(seed)]
    if rndkernel:
        cmd += ["-rndkernel"]
    t0 = time.time()
    timed_out = False
    with open(in_p) as fin, open(err_p, "w") as ferr:
        try:
            subprocess.run(cmd, stdin=fin, stdout=subprocess.PIPE, stderr=ferr,
                           env=make_env(ep=ep, nfi=nfi), timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
    dt = time.time() - t0
    iters = sorted(glob.glob(outbase + "[0-9]*"))
    final = ""
    for p in reversed(iters):
        txt = open(p).read().strip()
        if txt:
            final = txt
            break
    status = "timeout" if timed_out else ("legal" if " legal: " in final else ("illegal" if " illegal: " in final else "unknown"))
    info = final[final.find("info:"):] if "info:" in final else (final[final.find("illegal:"):] if "illegal:" in final else "")
    replay = ""
    if status == "legal":
        ok, plies = verify_proof(fen, final[final.find("proof:") + 6:].strip())
        replay = f"REPLAY={'OK' if ok else 'BAD'} ({plies} plies)"
    return tag, status, dt, replay, info[:120]


def solve_with_revmoves_fallback(tag, fen):
    """Automatic Stage-2 solver:
    1. Try Stage 2 with TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI unset.
    2. If Stage 2 returns 'illegal:' (a C10-type arbitrary-pick failure on a Stage-1 survivor!),
       enumerate all 1-ply reverse moves via `texelutil revmoves` and try Stage 2 on each
       predecessor position y (using python-chess to construct y cleanly).
    """
    res = run_stage2(tag + "_direct", fen, ep=True, nfi=False, timeout=90)
    print(f"  [{tag}] direct (EP=1, NFI=0): status={res[1]} dt={res[2]:.2f}s {res[3]} {res[4]}")
    if res[1] == "legal":
        return True
    if res[1] == "illegal":
        print(f"  [{tag}] Stage 2 returned illegal (C10-type trap!) -> running 1-ply revmoves fallback...")
        p = subprocess.run([TEXEL, "revmoves", fen], capture_output=True, text=True, env=make_env(ep=True, nfi=False))
        revlines = [x.strip() for x in p.stdout.splitlines() if x.strip()]
        print(f"  [{tag}] revmoves count: {len(revlines)}")
        goal = chess.Board(fen)
        mover_color = not goal.turn  # side that just moved to reach goal
        capt_map = {"-": None, "Q": chess.QUEEN, "R": chess.ROOK, "B": chess.BISHOP, "N": chess.KNIGHT, "P": chess.PAWN}
        for idx, rl in enumerate(revlines):
            # Format: "e6f7 captP: N castle: kq ep: -"
            parts = rl.split()
            uci = parts[0]
            capt_sym = parts[2]
            castle_str = parts[4]
            ep_str = parts[6]
            frm = chess.parse_square(uci[:2])
            to = chess.parse_square(uci[2:4])
            prom = len(uci) == 5
            # Build predecessor board y
            y = goal.copy()
            y.turn = mover_color
            moved_piece = chess.Piece(chess.PAWN, mover_color) if prom else goal.piece_at(to)
            y.remove_piece_at(to)
            y.set_piece_at(frm, moved_piece)
            if capt_map[capt_sym] is not None:
                y.set_piece_at(to, chess.Piece(capt_map[capt_sym], goal.turn))
            y.set_castling_fen(castle_str)
            y.ep_square = None if ep_str == "-" else chess.parse_square(ep_str)
            # Quick verify that move uci on y produces goal!
            mv = chess.Move.from_uci(uci)
            if mv not in y.legal_moves:
                continue
            y2 = y.copy()
            y2.push(mv)
            if " ".join(y2.fen(en_passant="legal").split()[:4]) != " ".join(goal.fen(en_passant="legal").split()[:4]):
                continue
            yfen = " ".join(y.fen(en_passant="legal").split()[:4]) + " 0 1"
            r2 = run_stage2(f"{tag}_rev{idx:02d}", yfen, ep=True, nfi=False, timeout=60)
            print(f"    rev[{idx:02d}] {uci} capt={capt_sym}: {r2[1]} ({r2[2]:.2f}s) {r2[3]} {r2[4]}")
            if r2[1] == "legal":
                # Append final move and verify full proof game!
                iters = sorted(glob.glob(os.path.join(OUT_DIR, f"{tag}_rev{idx:02d}_iter[0-9]*")))
                final = open(iters[-1]).read().strip()
                moves = final[final.find("proof:") + 6:].strip().split()
                b = chess.Board()
                for san in moves:
                    b.push_san(san)
                last_san = b.san(mv)
                b.push(mv)
                got = " ".join(b.fen(en_passant="legal").split()[:4])
                want = " ".join(goal.fen(en_passant="legal").split()[:4])
                assert got == want
                print(f"  [{tag}] FALLBACK SOLVED! {len(moves)+1} plies (last move {last_san}), VERIFIED in python-chess!")
                return True
    return False


def main():
    print("=== 1. Position #13: Retry seeds 1..12 with -rndkernel (EP=1, NFI=0) ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(run_stage2, f"pos13_s{s:02d}", POS13, s, True, True, False, 60) for s in range(1, 13)]
        for fut in sorted([f.result() for f in futs]):
            print(f"  {fut[0]}: status={fut[1]:7s} dt={fut[2]:5.2f}s  {fut[4]}")

    print("\n=== 2. Witness tests for automatic Stage-2 method (EP=1, NFI=0 + revmoves fallback) ===")
    solve_with_revmoves_fallback("c9_witness", C9_WITNESS)
    solve_with_revmoves_fallback("c10_witness", C10_WITNESS)


if __name__ == "__main__":
    main()
