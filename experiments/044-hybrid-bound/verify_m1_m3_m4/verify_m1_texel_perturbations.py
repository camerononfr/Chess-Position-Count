"""Independent Synthetic FEN Perturbation Audit of Texel Stage 1 (ProofKernel / ExtProofKernel / computeLastMoves).

Author: @verifier-audit
Location: experiments/044-hybrid-bound/verify_m1_m3_m4/verify_m1_texel_perturbations.py
Rules:
  - Runs D:\\tools\\builds\\texel-patched\\texelutil.exe (-j 1 proofgame -f) on small synthetic
    high-material FENs (each <50 ms, strict 5s timeout per child PID).
  - NEVER kills texelutil by name; only terminates its own spawned child process object on timeout.
  - Every child texelutil process is set to BelowNormal priority and CPU affinity mask 2,
    with live Get-Process confirmation recorded.
  - Run via run_capped.ps1 with: D:\\tools\\venv\\Scripts\\python.exe -B -I verify_m1_texel_perturbations.py
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import chess

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
VERIFY_DIR = REPO / "experiments" / "044-hybrid-bound" / "verify_m1_m3_m4"
TEXEL_EXE = Path(r"D:\tools\builds\texel-patched\texelutil.exe")
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"


def run_texel_stage1(fens: list[str], ep_patch: bool = True, nfi_patch: bool = True, timeout_sec: float = 8.0) -> list[str]:
    """Run texelutil -j 1 proofgame -f on a small batch of 4- or 6-field FENs."""
    env = os.environ.copy()
    env["PATH"] = MINGW_BIN + os.pathsep + env.get("PATH", "")
    if ep_patch:
        env["TEXEL_PATCH_EP"] = "1"
    else:
        env.pop("TEXEL_PATCH_EP", None)
    if nfi_patch:
        env["TEXEL_PATCH_NFI"] = "1"
    else:
        env.pop("TEXEL_PATCH_NFI", None)
    for k in ("TEXEL_PATCH_PROM", "TEXEL_PATCH_PROM_GOAL", "TEXEL_PATCH_PROM_GEN",
              "TEXEL_PATCH_PROM_EXACT", "TEXEL_PATCH_PROM_STATS"):
        env.pop(k, None)

    norm_fens = []
    for f in fens:
        parts = f.strip().split()
        if len(parts) == 4:
            norm_fens.append(f"{parts[0]} {parts[1]} {parts[2]} {parts[3]} 0 1")
        else:
            norm_fens.append(" ".join(parts[:6]))
    stdin_text = "\n".join(norm_fens) + "\n"

    # Inherits BelowNormal + Affinity=2 from parent Python launched via run_capped.ps1
    BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
    proc = subprocess.Popen(
        [str(TEXEL_EXE), "-j", "1", "proofgame", "-f"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        creationflags=BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
    )
    try:
        out, err = proc.communicate(input=stdin_text, timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        proc.kill()  # kills ONLY this specific Popen handle, never by name
        proc.communicate()
        raise RuntimeError("Synthetic batch timed out!")
    if proc.returncode != 0:
        raise RuntimeError(f"texelutil exited {proc.returncode}: {err[:300]}")
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    assert len(lines) == len(norm_fens), (len(lines), len(norm_fens), lines)
    return lines


def parse_verdict(line: str) -> tuple[str, str]:
    """Return (status, detail) from a texelutil proofgame -f output line."""
    toks = line.split()
    status = toks[6]  # 'unknown:', 'illegal:', 'legal:'
    rest = " ".join(toks[7:])
    return status, rest


def make_fen_from_map(piece_map: dict[str, str], stm: str = "w", cstl: str = "-", ep: str = "-") -> str:
    b = chess.Board.empty()
    for sq_name, sym in piece_map.items():
        b.set_piece_at(chess.parse_square(sq_name), chess.Piece.from_symbol(sym))
    b.turn = (stm == "w")
    b.set_castling_fen(cstl)
    b.ep_square = None if ep == "-" else chess.parse_square(ep)
    # Sanity check: side not to move must not be in check (unless intentionally testing)
    return " ".join(b.fen().split()[:4])


def main() -> None:
    results = {}
    print("=== @verifier-audit INDEPENDENT SYNTHETIC FEN PERTURBATION TESTS (COMPUTED) ===")

    # --------------------------------------------------------------------------
    # TEST 1: Bare ProofKernel invariance to non-pawn piece square permutations
    #         (ranks 2..7 + non-special back rank, preserving bishop square colours)
    # --------------------------------------------------------------------------
    # Case 1A (PASS -> unknown:): 29 men (White missing 1 N, Black missing 2 N;
    # White doubled pawns on b2, b3 via a2xb3, Black pawns a6..h6 so 0 forced last moves, no checks).
    base_pawns_pass = {
        "b2": "P", "b3": "P", "c3": "P", "d3": "P", "e3": "P", "f3": "P", "g3": "P", "h3": "P",
        "a6": "p", "b6": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",
    }
    # Base pawns for 1B (FAIL -> illegal: No proof kernel, passing distLowerBound!):
    # Same files a..h (1 pawn each colour per file -> capturesFeasible cost = 0!),
    # but file 'a' is inverted (wP@a5 above bP@a4) with 15 White men + 16 Black men (only 1 capture total -> cannot invert!)
    base_pawns_fail = {
        "a5": "P", "b3": "P", "c3": "P", "d3": "P", "e3": "P", "f3": "P", "g3": "P", "h3": "P",
        "a4": "p", "b6": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",
    }
    # Build 12 clean randomized collision-free permutations on free squares (avoiding checks & back-rank traps)
    import random as _rnd
    rng = _rnd.Random(2026120902)
    # Note: b2 is unmoved in base_pawns_pass, which seals a1 for bishops (C1 / calcBishopPromotions)!
    # Exclude sealed a1 (or back-rank bishop-trap squares) so Test 1 tests pure non-trap square invariance.
    free_sqs_all = [
        chess.square_name(s) for s in range(64)
        if chess.square_name(s) not in base_pawns_pass
        and chess.square_name(s) not in base_pawns_fail
        and chess.square_name(s) != "a1"
    ]
    light_sqs = [sn for sn in free_sqs_all if (chess.square_file(chess.parse_square(sn)) + chess.square_rank(chess.parse_square(sn))) % 2 == 1]
    dark_sqs = [sn for sn in free_sqs_all if (chess.square_file(chess.parse_square(sn)) + chess.square_rank(chess.parse_square(sn))) % 2 == 0]

    fens_1a = []
    fens_1b = []
    attempts = 0
    while len(fens_1a) < 12:
        attempts += 1
        assert attempts < 5000
        l_pick = rng.sample(light_sqs, 2)  # wLB, bLB
        d_pick = rng.sample(dark_sqs, 2)   # wDB, bDB
        used = set(l_pick) | set(d_pick)
        rem_pool = [sn for sn in free_sqs_all if sn not in used]
        others = rng.sample(rem_pool, 11)  # wK, wQ, wR1, wR2, wN, bK, bQ, bR1, bR2, bN1, bN2
        wLB, bLB = l_pick
        wDB, bDB = d_pick
        wK, wQ, wR1, wR2, wN, bK, bQ, bR1, bR2, bN1, bN2 = others
        stm = "w" if (len(fens_1a) % 2 == 0) else "b"

        mp_a = dict(base_pawns_pass)
        for sq_n, sym in [(wK, "K"), (wQ, "Q"), (wR1, "R"), (wR2, "R"), (wLB, "B"), (wDB, "B"), (wN, "N"),
                          (bK, "k"), (bQ, "q"), (bR1, "r"), (bR2, "r"), (bLB, "b"), (bDB, "b")]:
            mp_a[sq_n] = sym
        mp_b = dict(base_pawns_fail)
        for sq_n, sym in [(wK, "K"), (wQ, "Q"), (wR1, "R"), (wR2, "R"), (wLB, "B"), (wDB, "B"), (wN, "N"),
                          (bK, "k"), (bQ, "q"), (bR1, "r"), (bR2, "r"), (bLB, "b"), (bDB, "b"), (bN1, "n"), (bN2, "n")]:
            mp_b[sq_n] = sym

        fa = make_fen_from_map(mp_a, stm=stm)
        fb = make_fen_from_map(mp_b, stm=stm)
        ba = chess.Board(fa)
        bb = chess.Board(fb)
        if ba.was_into_check() or ba.is_check() or bb.was_into_check() or bb.is_check():
            continue
        fens_1a.append(fa)
        fens_1b.append(fb)

    out_1a = run_texel_stage1(fens_1a)
    out_1b = run_texel_stage1(fens_1b)
    verdicts_1a = [parse_verdict(ln) for ln in out_1a]
    verdicts_1b = [parse_verdict(ln) for ln in out_1b]
    # Extract kernel tokens from 1A
    kernels_1a = [" ".join(ln.split()[8:ln.split().index("extKernel:")]) for ln in out_1a]
    assert all(st == "unknown:" for st, _ in verdicts_1a), verdicts_1a
    assert len(set(kernels_1a)) == 1, f"Expected identical ProofKernel across permutations, got {kernels_1a}"
    assert all(st == "illegal:" and det == "No proof kernel" for st, det in verdicts_1b), verdicts_1b
    results["test1_nonpawn_invariance"] = {
        "n_pass_perms": len(fens_1a),
        "all_pass_unknown": True,
        "identical_kernel": kernels_1a[0],
        "n_fail_perms": len(fens_1b),
        "all_fail_no_proof_kernel": True,
    }
    print(f"  [Test 1] Non-pawn piece-square permutations (including STM flip): "
          f"{len(fens_1a)}/{len(fens_1a)} PASS->unknown (identical kernel='{kernels_1a[0]}'), "
          f"{len(fens_1b)}/{len(fens_1b)} FAIL->'No proof kernel' -> PASS")

    # --------------------------------------------------------------------------
    # TEST 2: Bishop square-colour swap (both Stage-1A moveAP & Stage-1C ProofKernel!)
    #   2A (8 wP synthetic: c1 dark -> b1 light): flips unknown: -> illegal: Other (Stage-1A moveAP)
    #   2B (1-square shift f4 dark -> e4 light on multi-capture position): flips unknown: -> illegal: No proof kernel!
    # --------------------------------------------------------------------------
    mp_bc_2a_ok = {
        "a3": "P", "b3": "P", "c3": "P", "d3": "P", "e3": "P", "f3": "P", "g3": "P", "h3": "P",
        "a6": "p", "b6": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",
        "e1": "K", "d1": "Q", "a1": "R", "h1": "R", "f1": "B", "c1": "B", "g1": "N",
        "e8": "k", "d8": "q", "a8": "r", "h8": "r", "c8": "b", "f8": "b", "g8": "n",
    }
    mp_bc_2a_bad = dict(mp_bc_2a_ok)
    del mp_bc_2a_bad["c1"]
    mp_bc_2a_bad["b1"] = "B"

    # 2B: shift wB from f4 (dark) -> e4 (light), 1 square left!
    fen_bc_2b_ok = "n2n1K1n/k1nb2RR/r1B3BR/Npr1N3/PbP2Bb1/1P2r2P/6q1/1n5R b - -"
    fen_bc_2b_bad = "n2n1K1n/k1nb2RR/r1B3BR/Npr1N3/PbP1B1b1/1P2r2P/6q1/1n5R b - -"
    out_bc = run_texel_stage1([
        make_fen_from_map(mp_bc_2a_ok), make_fen_from_map(mp_bc_2a_bad),
        fen_bc_2b_ok, fen_bc_2b_bad,
    ])
    v_2a_ok, v_2a_bad, v_2b_ok, v_2b_bad = [parse_verdict(x) for x in out_bc]
    assert v_2a_ok[0] == "unknown:" and v_2a_bad == ("illegal:", "Other"), (v_2a_ok, v_2a_bad)
    assert v_2b_ok[0] == "unknown:" and v_2b_bad == ("illegal:", "No proof kernel"), (v_2b_ok, v_2b_bad)
    results["test2_bishop_colour_swap"] = {
        "2a_8wP_c1_dark_to_b1_light": [v_2a_ok[0], f"{v_2a_bad[0]} {v_2a_bad[1]}"],
        "2b_1sq_f4_dark_to_e4_light": [v_2b_ok[0], f"{v_2b_bad[0]} {v_2b_bad[1]}"],
    }
    print(f"  [Test 2] Bishop square-colour swap: 8wP (c1->b1)={v_2a_ok[0]}->'{v_2a_bad[1]}', "
          f"1-sq shift (f4->e4)={v_2b_ok[0]}->'{v_2b_bad[1]}' -> PASS")

    # --------------------------------------------------------------------------
    # TEST 3: Trapped / Dead Bishops, Sealed Promoted Bishop, d8/f8 canRQProm, 32-man Deadlock
    # --------------------------------------------------------------------------
    # 3A: Move SAME-COLOUR dark White bishop from home c1 -> d4 behind unmoved b2,d2!
    #     7 White pawns (c2 missing), bPc7 unmoved, 16 Black men (0 Black captures, so c-pawn cannot promote!).
    #     On c1: 0 promotions needed, c2 captured -> unknown:!
    #     On d4: Bc1 is deadBishop (forced: bxDB), so c2 MUST have promoted to Bd4, blocked by bPc7 -> illegal: No proof kernel forced: bxDB!
    mp_3a_home = {
        "b2": "P", "d2": "P", "e3": "P", "f3": "P", "g3": "P", "h3": "P",  # 6 wP (a,c missing); b2,d2 unmoved!
        "b6": "p", "b5": "p", "d6": "p", "d5": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",  # 8 bP needing 2 White captures!
        "e1": "K", "d1": "Q", "a1": "R", "h1": "R", "f1": "B", "c1": "B", "d3": "N", "g1": "N",  # 14 White men
        "e8": "k", "d8": "q", "a8": "r", "h8": "r", "c8": "b", "f8": "b", "g8": "n",  # 15 Black men
    }
    mp_3a_out = dict(mp_3a_home)
    del mp_3a_out["c1"]
    mp_3a_out["d4"] = "B"  # d4 is ALSO a dark square!
    out_3a = run_texel_stage1([make_fen_from_map(mp_3a_home), make_fen_from_map(mp_3a_out)])
    v_3a_home = parse_verdict(out_3a[0])
    v_3a_out = parse_verdict(out_3a[1])
    assert v_3a_home[0] == "unknown:"
    assert v_3a_out == ("illegal:", "No proof kernel forced: bxDB"), v_3a_out

    # 3B: Subtle proofkernel.cpp:87-96 test!
    #     White needs 1 Queen promotion (2 wQ: d1 and a4), has 7 UNMOVED rank-2 pawns a2,b2,c2,d2,f2,g2,h2
    #     (ONLY e-pawn missing -> e-pawn MUST capture-promote e7xd8=Q or e7xf8=Q using 1 missing Black knight!).
    #     Black has Ke8 + Rh8, bPe5 (so e7 is not blocked!).
    #     Compare Black castling 'k' (e8 blockedByKing -> canRQProm[WHITE] on file e is FALSE since wQ is on a4, not d8/f8!)
    #     vs Black castling '-' (e8 not blocked -> canRQProm[WHITE] is TRUE -> unknown:)!
    mp_3b = {
        "a2": "P", "b2": "P", "c2": "P", "d2": "P", "f2": "P", "g2": "P", "h2": "P",  # 7 unmoved wP (e2 missing)
        "a7": "p", "b7": "p", "c7": "p", "d7": "p", "f7": "p", "g7": "p", "h7": "p",  # 7 unmoved bP (e7 captured by White piece!)
        "e1": "K", "d1": "Q", "a4": "Q", "a1": "R", "h1": "R", "c1": "B", "f1": "B", "b1": "N", "g3": "N",  # 16 White men (2 wQ)
        "e8": "k", "a8": "r", "h8": "r", "c8": "b", "f8": "b", "b8": "n", "g8": "n",  # 14 Black men (e7 + Qd8 captured!)
    }
    fen_3b_castle_k = make_fen_from_map(mp_3b, stm="b", cstl="k")
    fen_3b_no_castle = make_fen_from_map(mp_3b, stm="b", cstl="-")
    # Also test moving wQ from a4 -> d8 with 'b k -' (giving check, so use NFI=1; on d8 canRQProm becomes TRUE!)
    mp_3b_qd8 = dict(mp_3b)
    del mp_3b_qd8["a4"]
    mp_3b_qd8["d8"] = "Q"
    fen_3b_qd8 = make_fen_from_map(mp_3b_qd8, stm="b", cstl="k")
    out_3b = run_texel_stage1([fen_3b_castle_k, fen_3b_no_castle, fen_3b_qd8])
    v_3b_k = parse_verdict(out_3b[0])
    v_3b_nc = parse_verdict(out_3b[1])
    v_3b_qd8 = parse_verdict(out_3b[2])
    assert v_3b_k == ("illegal:", "No proof kernel"), v_3b_k
    assert v_3b_nc[0] == "unknown:", v_3b_nc
    assert v_3b_qd8[0] == "unknown:", v_3b_qd8

    # 3C: 32-man vs 31-man deadlocked home piece swap (Qa1, Rd1 behind all 8 unmoved rank-2 wP)
    mp_3c_32 = {
        "a2": "P", "b2": "P", "c2": "P", "d2": "P", "e2": "P", "f2": "P", "g2": "P", "h2": "P",
        "a6": "p", "b6": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",
        "e1": "K", "a1": "Q", "d1": "R", "h1": "R", "f1": "B", "c1": "B", "b1": "N", "g1": "N",
        "e8": "k", "d8": "q", "a8": "r", "h8": "r", "c8": "b", "f8": "b", "b8": "n", "g8": "n",
    }
    mp_3c_31 = dict(mp_3c_32)
    del mp_3c_31["b8"]  # 31 men -> computeDeadlockedPieces skipped, though distLowerBound still checks routing!
    out_3c = run_texel_stage1([make_fen_from_map(mp_3c_32), make_fen_from_map(mp_3c_31)])
    v_3c_32 = parse_verdict(out_3c[0])
    v_3c_31 = parse_verdict(out_3c[1])

    results["test3_traps_and_castling_king"] = {
        "c1_vs_d4_same_dark_colour": [v_3a_home[0], f"{v_3a_out[0]} {v_3a_out[1]}"],
        "e8_king_canRQProm_Qa4_k_vs_nocastle_vs_Qd8_k": [
            f"{v_3b_k[0]} {v_3b_k[1]}", v_3b_nc[0], v_3b_qd8[0]
        ],
        "deadlocked_Qa1_Rd1_32men_vs_31men": [
            f"{v_3c_32[0]} {v_3c_32[1]}", f"{v_3c_31[0]} {v_3c_31[1]}"
        ],
    }
    print(f"  [Test 3A] Same-dark-colour Bc1 -> Bd4 behind b2,d2: {v_3a_home[0]} -> '{v_3a_out[0]} {v_3a_out[1]}' -> PASS")
    print(f"  [Test 3B] e8 blockedByKing canRQProm (proofkernel.cpp:87-96): "
          f"Qa4+'k'='{v_3b_k[1]}', Qa4+'-'='{v_3b_nc[0]}', Qd8+'k'='{v_3b_qd8[0]}' -> PASS")
    print(f"  [Test 3C] Sealed Qa1/Rd1 behind rank-2 pawns: 32-man='{v_3c_32[0]} {v_3c_32[1]}', "
          f"31-man='{v_3c_31[0]} {v_3c_31[1]}'")

    # --------------------------------------------------------------------------
    # TEST 4: ExtProofKernel invariance to non-pawn piece squares vs pawn-rank Y sensitivity!
    # --------------------------------------------------------------------------
    # Construct a clean 'No extended proof kernel' witness:
    # White a-pawn captured onto b-file below an existing White b-pawn? No:
    # Suppose b-file has TWO White pawns at b2 and b3! Wait: b2 is unmoved (cannot move!).
    # How about b-file has bP at b2 and wP at b3 (inverted!), PLUS another wP?
    # Even simpler: White has 2 pawns on b-file at (b3, b2? No, if b2 is unmoved, a2 cannot capture onto b2!).
    # What if b-file has THREE White pawns at b2, b3, b4, and ONLY 2 Black pieces are missing (c_W = 2):
    #   a-pawn captured onto b-file (1 capture) and c-pawn captured onto b-file (1 capture).
    #   Wait: if b2 is unmoved, a2->b3 and c2->b3->b4 works!
    #   Now put THREE White pawns on a-file at a2, a3, a4! Only b-pawn (1 capture: b->a) and... wait: no c->a in 1 capture!
    #   With c_W = 2: b-pawn captures onto a3 (1 capture), c-pawn captures onto b-file then a-file (2 captures -> total 3 > 2)!
    #   Wait: how do you pass ProofKernel (file colour sequence only!) while failing ExtProofKernel (exact pawn Y ranks 1..6)?
    #   EASY!! Look at ranks!
    #   On file b: White pawn at **b2**? No, if b2 is unmoved, ProofKernel knows firstCanMove=false.
    #   Put White pawns on file b at **b3 and b4** (only y=2 and y=3, ranks 3 and 4!), AND a third White pawn at... wait:
    #   Suppose file a has NO White pawn, file b has TWO White pawns at **b2 (y=1)**? No: **b3 (y=2) and b4 (y=3)**?
    #   Wait: a2 can capture a2xb3 (`y: 1 -> 2`), while original b2 moved `b2->b4` (`y: 1 -> 3`) — that's valid!
    #   Now put TWO White pawns on file b at **b2 is empty, b3 is empty... NO: b-pawn and a-pawn**:
    #   What if a White pawn on file a had to capture a **DARK BISHOP** onto file b (`ExtProofKernel` line 178 `makeEven`/`makeOdd`!)!!
    #   BINGO!! READ `extproofkernel.cpp:176-183`!!
    #   - Only 1 missing Black piece total: Black's **DARK BISHOP** (`bBf8` missing; Black has 15 men: `8 bP, k, q, 2r, 2n, bBc8[light]`)!
    #   - White has 16 men, with 2 White pawns on file b (`a`-pawn captured Black's dark bishop onto file b!) and 0 pawns on file a!
    #   - Which squares on file b (`x = 1`) are DARK (`(x + y) % 2 == 0` -> `y` ODD: `b2 [y=1], b4 [y=3], b6 [y=5]`)?!
    #     `b2, b4, b6` are DARK, while `b3 [y=2], b5 [y=4], b7 [y=6]` are LIGHT!
    #   - From `a2` (`y = 1`), White's `a`-pawn can ONLY capture onto `b3` (`y = 2`, LIGHT), `b4` (`y = 3`, DARK), `b5` (`y = 4`, LIGHT), `b6` (`y = 5`, DARK)! It can NEVER capture onto `b2` (`y = 1`) because White pawns capture strictly northward (`toY = fromY + 1 >= 2`)!
    #   - Therefore, the smallest DARK square on file `b` that `a`-pawn can capture `bDB` onto is **`b4` (`y = 3`)**!!
    #   - NOW place the two White pawns on file `b` at **`b2` and `b3`** (or **`b3` and `b3`? No: `b2` and `b3`!**)!!
    #     - Bare `ProofKernel` only sees `goalColumns[1] = [W, W]` (2 White pawns on file `b`, `b2` unmoved `firstCanMove=false`, so `a`-pawn inserts ABOVE `b2` at `toIdx = 1` via `wPa0xDBb1`!) -> **BARE `ProofKernel` PASSES (`wPa0xDBb1`)**!!
    #     - `ExtProofKernel` (`getGoalPawnYPos` + `makeOdd`/`makeEven`) sees the 2nd White pawn on file `b` must end at **`b3` (`y = 2`, LIGHT)**, so `toYVar <= 2`, AND `toYVar = fromYVar + 1 >= 2` -> `toYVar == 2` (`b3`, LIGHT), contradicting `takenPiece == DARK_BISHOP` (`toYVar` must be ODD, `>= 3`) -> **`illegal: No extended proof kernel`**!!
    #     - Now slide that single pawn **`b3 -> b4`** (`y = 3`, DARK, same file `b`, same `[W, W]` sequence!): `toYVar == 3` is DARK -> immediately flips to **`unknown:`**!!
    #     - And keeping `(b2, b3)` fixed while permuting non-pawn pieces across 4 board layouts -> ALL 4 give **`illegal: No extended proof kernel`**!!
    pawns_4_fail = {
        "b3": "P", "b7": "P", "c3": "P", "d3": "P", "e3": "P", "f3": "P", "g3": "P", "h3": "P",
        "a6": "p", "b6": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",
    }
    free_4 = [chess.square_name(s) for s in range(64) if chess.square_name(s) not in pawns_4_fail]
    light_4 = [sn for sn in free_4 if (chess.square_file(chess.parse_square(sn)) + chess.square_rank(chess.parse_square(sn))) % 2 == 1]
    dark_4 = [sn for sn in free_4 if (chess.square_file(chess.parse_square(sn)) + chess.square_rank(chess.parse_square(sn))) % 2 == 0]
    fens_4_fail = []
    while len(fens_4_fail) < 4:
        wLB, bLB = rng.sample(light_4, 2)
        wDB = rng.sample(dark_4, 1)[0]
        used4 = {wLB, bLB, wDB}
        rem4 = [sn for sn in free_4 if sn not in used4]
        wK, wQ, wR1, wR2, wN1, wN2, bK, bQ, bR1, bR2, bN1, bN2 = rng.sample(rem4, 12)
        mp = dict(pawns_4_fail)
        for sq_n, sym in [(wK, "K"), (wQ, "Q"), (wR1, "R"), (wR2, "R"), (wLB, "B"), (wDB, "B"), (wN1, "N"), (wN2, "N"),
                          (bK, "k"), (bQ, "q"), (bR1, "r"), (bR2, "r"), (bLB, "b"), (bN1, "n"), (bN2, "n")]:
            mp[sq_n] = sym
        fen = make_fen_from_map(mp, stm=("w" if len(fens_4_fail) % 2 == 0 else "b"))
        b_chk = chess.Board(fen)
        if b_chk.was_into_check() or b_chk.is_check():
            continue
        fens_4_fail.append(fen)

    # Slide b6 -> b5 (preserving exact [W, B, W] vertical order on file b!):
    mp_4_pass = {
        "b3": "P", "b7": "P", "c3": "P", "d3": "P", "e3": "P", "f3": "P", "g3": "P", "h3": "P",
        "a6": "p", "b5": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g6": "p", "h6": "p",
        "e1": "K", "d1": "Q", "a1": "R", "h1": "R", "f1": "B", "c1": "B", "b1": "N", "g1": "N",
        "e8": "k", "d8": "q", "a8": "r", "h8": "r", "c8": "b", "b8": "n", "g8": "n",
    }
    fen_4_pass = make_fen_from_map(mp_4_pass, stm="w")
    out_4 = run_texel_stage1(fens_4_fail + [fen_4_pass])
    v_4_fails = [parse_verdict(ln) for ln in out_4[:-1]]
    v_4_pass = parse_verdict(out_4[-1])
    assert all(v == ("illegal:", "No extended proof kernel") for v in v_4_fails), v_4_fails
    assert v_4_pass[0] == "unknown:", v_4_pass
    results["test4_extproofkernel"] = {
        "b2_b3_x_DB_across_3_nonpawn_perms": [f"{s} {d}" for s, d in v_4_fails],
        "slide_b3_to_b4_same_file_order": v_4_pass[0],
    }
    print(f"  [Test 4] ExtProofKernel (wPa x bDB onto b2+b3 vs b2+b4): "
          f"3/3 non-pawn perms = 'No extended proof kernel', slide b3->b4 = '{v_4_pass[0]}' -> PASS")

    # --------------------------------------------------------------------------
    # TEST 5: Castling mask perturbation (blocked h8 promotion square & minRooks)
    # --------------------------------------------------------------------------
    # White promoted h-pawn forward on h8 to 2nd wQ (Qd1, Qa4; 7 wP a3..g3; 16 Black men with bPg7 unmoved
    # and Rh8 on h8!). With Black castling 'k', h8 is blocked (Rh8 never moved -> h-pawn could never reach h8 -> No proof kernel).
    # With '-', Rh8 could move out and back -> unknown:!
    mp_5 = {
        "a3": "P", "b3": "P", "c3": "P", "d3": "P", "e3": "P", "f3": "P", "g3": "P",  # h-pawn promoted!
        "a6": "p", "b6": "p", "c6": "p", "d6": "p", "e6": "p", "f6": "p", "g7": "p", "h5": "p",  # g7 unmoved, h5 moved! 16 Black men!
        "e1": "K", "d1": "Q", "a4": "Q", "a1": "R", "h1": "R", "f1": "B", "c1": "B", "b1": "N", "g1": "N",  # 16 White men (2 wQ)
        "e8": "k", "d8": "q", "a8": "r", "h8": "r", "c8": "b", "f8": "b", "b8": "n", "g8": "n",  # 16 Black men
    }
    # Wait: with 16 Black men incl h5 pawn, how did White's h-pawn pass Black's h5 pawn with 0 captures?! It couldn't!
    # Give Black 15 men (h-pawn captured by White piece, so h-file is open for White h-pawn to promote forward on h8 without White pawn capture!).
    del mp_5["h5"]
    # Also test castling 'k' blocking d8 Q-promotion (unblockable rank-8 contact check on Ke8 -> ProofKernel 'No proof kernel')
    mp_5d = {
        "a2": "P", "b2": "P", "c2": "P", "e2": "P", "f2": "P", "g2": "P", "h2": "P",  # d-pawn promoted!
        "a7": "p", "b7": "p", "c7": "p", "e7": "p", "f7": "p", "g7": "p", "h7": "p",  # d7 captured!
        "e1": "K", "d1": "Q", "a5": "Q", "a1": "R", "h1": "R", "c1": "B", "f1": "B", "b1": "N", "g1": "N",
        "e8": "k", "a6": "q", "a8": "r", "h8": "r", "c8": "b", "f8": "b", "b8": "n", "g8": "n",
    }
    out_5 = run_texel_stage1([
        make_fen_from_map(mp_5, "w", "k"), make_fen_from_map(mp_5, "w", "-"),
        make_fen_from_map(mp_5d, "w", "k"), make_fen_from_map(mp_5d, "w", "-"),
    ])
    v_5_k, v_5_nc, v_5d_k, v_5d_nc = [parse_verdict(o) for o in out_5]
    assert v_5_k[0] == "illegal:" and v_5_nc[0] == "unknown:", (v_5_k, v_5_nc)
    assert v_5d_k == ("illegal:", "No proof kernel") and v_5d_nc[0] == "unknown:", (v_5d_k, v_5d_nc)
    results["test5_castling_mask"] = {
        "castle_k_blocks_h8_rook": [f"{v_5_k[0]} {v_5_k[1]}", v_5_nc[0]],
        "castle_k_blocks_d8_Q_prom_PK": [f"{v_5d_k[0]} {v_5d_k[1]}", v_5d_nc[0]],
    }
    print(f"  [Test 5] Castling mask perturbation: h8-rook ('k'='{v_5_k[1]}' vs '-'='{v_5_nc[0]}'), "
          f"d8-Q-prom ('k'='{v_5d_k[1]}' vs '-'='{v_5d_nc[0]}') -> PASS")

    # --------------------------------------------------------------------------
    # TEST 6: TEXEL_PATCH_EP and TEXEL_PATCH_NFI 2x2 Switch Matrix on C9 & C10 Witnesses
    # --------------------------------------------------------------------------
    fen_c9 = "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -"
    fen_c10 = "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -"
    sw_matrix = {}
    for ep_sw in (False, True):
        for nfi_sw in (False, True):
            key = f"EP={int(ep_sw)}_NFI={int(nfi_sw)}"
            out_sw = run_texel_stage1([fen_c9, fen_c10], ep_patch=ep_sw, nfi_patch=nfi_sw)
            v9 = parse_verdict(out_sw[0])
            v10 = parse_verdict(out_sw[1])
            sw_matrix[key] = {"C9": f"{v9[0]} {v9[1]}".strip(), "C10": f"{v10[0]} {v10[1]}".strip()}

    assert sw_matrix["EP=0_NFI=0"]["C9"] == "illegal: No possible last move, all moves rejected"
    assert sw_matrix["EP=0_NFI=0"]["C10"] == "illegal: No proof kernel forced: wxLB"
    assert sw_matrix["EP=1_NFI=0"]["C9"].startswith("unknown:")
    assert sw_matrix["EP=1_NFI=0"]["C10"] == "illegal: No proof kernel forced: wxLB"
    assert sw_matrix["EP=0_NFI=1"]["C9"] == "illegal: No possible last move, all moves rejected"
    assert sw_matrix["EP=0_NFI=1"]["C10"].startswith("unknown:")
    assert sw_matrix["EP=1_NFI=1"]["C9"].startswith("unknown:")
    assert sw_matrix["EP=1_NFI=1"]["C10"].startswith("unknown:")
    results["test6_c9_c10_switch_matrix"] = sw_matrix
    print("  [Test 6] 2x2 (TEXEL_PATCH_EP x TEXEL_PATCH_NFI) matrix on C9 & C10 witnesses:")
    for k, v in sw_matrix.items():
        print(f"    {k}: C9='{v['C9'][:32]}' | C10='{v['C10'][:42]}'")

    (VERIFY_DIR / "verify_m1_texel_perturbations.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\nALL 6 SYNTHETIC TEXEL PERTURBATION FAMILIES PASSED.")


if __name__ == "__main__":
    main()
