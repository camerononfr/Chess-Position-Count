"""V-S (verifier-cert): Verify near-miss legal perturbations of external/texel/doc/17_illegal.txt (Suite C).

For 12 of Osterlund's 17 manual illegal positions, relaxes the single key geometric obstruction
(moving one blocked piece to a nearby legal square of the same color, or stepping a checked king
aside) and runs texelutil (Stage 2 bare FEN, TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI unset, -j 1,
BelowNormal priority 0x00004000, 15s cap per position). Every returned proof game is
independently replayed from S_0 in python-chess 1.11.2 (explicitly rejecting null moves).

Only positions with a 100%-replayed FIDE-legal proof game are emitted into `nearmiss_17_legals.fen`!
"""
import json
import os
import subprocess
import time
from pathlib import Path
import chess

OUT_DIR = Path(__file__).resolve().parent
TEXEL = Path(r"D:\tools\builds\texel-patched\texelutil.exe")
SCRATCH = Path(r"D:\tools\tmp\vs_cert\nearmiss17")
BELOW_NORMAL = 0x00004000

# 12 near-miss perturbations of 17_illegal.txt (1-based indices)
CANDIDATES = [
    ("NM01_move_bBa2_to_d1",
     "2N3B1/1n3P1r/4rn1R/2pqp1k1/BQ1b4/KP1N1nn1/1PP1nQ2/3bQrR1 w - -"),
    ("NM04_move_re7_to_c7",
     "2NRB3/1brp1p1q/1p2p1Qb/1r2P1N1/2b1N1PK/1k4nb/1Q1R2rN/B4B2 b - -"),
    ("NM05_move_Ra2_to_c2",
     "B6n/BNr3QQ/p4p2/1RRN2rq/1KQ3b1/PnB4r/1PR5/bN1kb1r1 b - -"),
    ("NM06_move_na8_to_c8",
     "2n2R2/2p1b2b/1pBq1R2/2Pq2b1/b1Nk3r/1n2R1P1/n1Qr4/QNqBbK2 b - -"),
    ("NM10_move_bb8_to_d8",
     "q1Bb1n2/qbp1r1q1/Rp4kb/2Q3N1/5R2/pP3r1r/1R1R1p2/2NRBK1Q b - -"),
    ("NM11_move_Rh7_to_f7",
     "Q1KBkq1B/1N1nrRp1/1r4Np/4b3/BQQRP2n/r3b3/qR5P/1q1N4 b - -"),
    ("NM12_move_ba7_to_d8",
     "3bbB1b/2pq3r/1pR2B2/1bN1bpqr/Rq3k2/1Q2RPRn/1P1Q3K/1N6 w - -"),
    ("NM13_move_Bh7_to_e7",
     "1qk1B3/b1p1Bpp1/1b2bBpR/1p4qN/1R1P2n1/1BK2r1N/N6r/2NQn3 w - -"),
    ("NM14_move_Bb1_to_f1",
     "4R3/2b1P1p1/nNq1nrq1/3R4/2p1KQ2/RP1Pn1R1/nqP5/2kB1BBn w - -"),
    ("NM15_move_ba6_to_e6",
     "q2b1n1q/1pN2b2/2nrbq2/1P1qqRB1/kpQ1N3/rnR1RB2/4K1P1/N7 w - -"),
    ("NM16_move_Bh3_to_e6",
     "qQ1b1b1n/2rpr3/4B1Q1/3Q1np1/qr1P2P1/NR2r1b1/Nb1R2P1/1K4Nk b - -"),
    ("NM17_move_Kc1_to_b1",
     "bn1Rb1k1/r1n3pq/BB1pRqPb/2P2B2/QQ1P2pN/3Q2b1/6Q1/1K5N w - -"),
]


def replay_san_proof(tokens: list[str], expected_fen4: str) -> list[str]:
    b = chess.Board()
    ucis = []
    for tok in tokens:
        assert tok not in ("--", "Z0", "0000", "@@@@"), f"null move token {tok}"
        m = b.parse_san(tok)
        assert m and bool(m) and m in b.legal_moves, f"illegal move {tok}"
        b.push(m)
        ucis.append(m.uci())
    got4 = " ".join(b.fen(en_passant="legal").split()[:4])
    assert got4 == expected_fen4, f"FEN mismatch: got {got4!r}, expected {expected_fen4!r}"
    return ucis


def main():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
    env["TEXEL_PATCH_EP"] = "1"
    env.pop("TEXEL_PATCH_NFI", None)

    verified = []
    results = []
    t_all = time.time()

    for tag, fen4 in CANDIDATES:
        # Sanity check with python-chess first
        b_chk = chess.Board(fen4 + " 0 1")
        if not b_chk.is_valid():
            results.append({"tag": tag, "fen4": fen4, "status": "INVALID_BOARD"})
            print(f"  {tag:24s} INVALID_BOARD")
            continue

        work = SCRATCH / tag
        work.mkdir(parents=True, exist_ok=True)
        for old in work.glob("out*"):
            old.unlink()
        in_file = work / "in.txt"
        in_file.write_text(fen4 + " 0 1\n", encoding="utf-8")

        t0 = time.time()
        cmd = [str(TEXEL), "-j", "1", "proofgame", "-f", "-o", "out"]
        try:
            proc = subprocess.run(
                cmd,
                stdin=in_file.open("rb"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(work),
                env=env,
                timeout=15,
                creationflags=BELOW_NORMAL,
            )
            rc = proc.returncode
            timed_out = False
        except subprocess.TimeoutExpired:
            rc = -1
            timed_out = True
        dt = round(time.time() - t0, 2)

        proof_ucis = None
        status = "TIMEOUT" if timed_out else "UNKNOWN"
        for of in sorted(work.glob("out*")):
            for line in of.read_text(encoding="utf-8", errors="replace").splitlines():
                if " legal: " in line:
                    rest = line.split(" legal: ", 1)[1]
                    if "proof:" in rest:
                        rest = rest.split("proof:", 1)[1]
                    toks = rest.strip().split()
                    proof_ucis = replay_san_proof(toks, fen4)
                    status = f"LEGAL_REPLAYED({len(proof_ucis)}p)"
                    break
            if proof_ucis is not None:
                break

        rec = {"tag": tag, "fen4": fen4, "status": status, "sec": dt, "rc": rc}
        results.append(rec)
        if proof_ucis is not None:
            verified.append({"tag": tag, "fen4": fen4, "plies": len(proof_ucis), "uci": proof_ucis})
        print(f"  {tag:24s} {status:22s} ({dt:5.2f}s)")

    fen_out = OUT_DIR / "nearmiss_17_legals.fen"
    json_out = OUT_DIR / "nearmiss_17_legals_manifest.json"
    with fen_out.open("w", encoding="utf-8", newline="\n") as f:
        for v in verified:
            f.write(v["fen4"] + "\n")
    with json_out.open("w", encoding="utf-8", newline="\n") as f:
        json.dump({"elapsed_sec": round(time.time() - t_all, 2), "results": results, "verified_legals": verified}, f, indent=2)
    print(f"\nVerified legal near-misses of 17_illegal.txt: {len(verified)}/{len(CANDIDATES)} (total {time.time()-t_all:.1f}s)")


if __name__ == "__main__":
    main()
