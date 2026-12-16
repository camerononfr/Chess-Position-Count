"""Milestone 1 Deliverable B (empirical verification):
Controlled invariance and positive-control perturbation battery against Texel Stage 1
(D:\\tools\\builds\\texel-patched\\texelutil.exe -j 1 proofgame -f)
proving empirically every exact FEN input dependency of:
  (1) bare ProofKernel (res == FAIL vs != FAIL),
  (2) Stage-1 "No proof kernel forced: ..." (initSearch1 deadBishops + computeLastMoves rewinding),
  (3) ExtProofKernel (exact goal pawn ranks + bishop-capture parity, zero non-pawn square reads),
  (4) Upstream ProofGame::computeLastMoves (forced & NFI rewinding) & distLowerBound ("Other").

Deterministic seed=20261208. Strictly read-only on pilot1e7; zero contact with big9e8.
Child texelutil.exe processes are spawned with BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW
and inherit CPU affinity mask 2 from run_capped.ps1.
"""
import collections
import os
import random
import subprocess
import sys
import time
import chess

TEXEL_EXE = r"D:\tools\builds\texel-patched\texelutil.exe"
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"
PILOT_S1_DIR = r"D:\tools\runs\pilot1e7\s1"
SCRATCH_DIR = r"D:\tools\tmp\044\m1"

BELOW_NORMAL_NO_WINDOW = 0x00004000 | 0x08000000


def is_light(sq):
    f = chess.square_file(sq)
    r = chess.square_rank(sq)  # 0..7
    return ((f + r + 1) & 1) == 0


def sealed_back_rank_squares(board):
    """Return set of rank-1 and rank-8 squares sealed by unmoved own pawns on rank 2/7."""
    sealed = set()
    for f in range(8):
        # Rank 1 (y=0) sealed by White pawns on rank 2 (y=1)
        left_ok = (f == 0) or (board.piece_at(chess.square(f - 1, 1)) == chess.Piece(chess.PAWN, chess.WHITE))
        right_ok = (f == 7) or (board.piece_at(chess.square(f + 1, 1)) == chess.Piece(chess.PAWN, chess.WHITE))
        if left_ok and right_ok:
            sealed.add(chess.square(f, 0))
        # Rank 8 (y=7) sealed by Black pawns on rank 7 (y=6)
        left_ok = (f == 0) or (board.piece_at(chess.square(f - 1, 6)) == chess.Piece(chess.PAWN, chess.BLACK))
        right_ok = (f == 7) or (board.piece_at(chess.square(f + 1, 6)) == chess.Piece(chess.PAWN, chess.BLACK))
        if left_ok and right_ok:
            sealed.add(chess.square(f, 7))
    return sealed


def count_quiet_rev_moves(board):
    """Quick lower bound on quiet non-pawn reverse moves of the side that just moved
    (prev = not board.turn) that leave neither king in check, ensuring computeLastMoves
    terminates immediately without rewinding goalPos."""
    if board.is_check():
        return 0
    prev_color = not board.turn
    # Check non-pawn pieces of prev_color that can un-move quietly to an adjacent empty square
    # without putting either king in check (and prev_color king not in check after unmove -> in pos before unmove)
    cnt = 0
    occ = board.occupied
    for sq in chess.SQUARES:
        pc = board.piece_at(sq)
        if pc is None or pc.color != prev_color or pc.piece_type == chess.PAWN:
            continue
        # Candidate empty source squares from which `pc` attacks `sq`
        if pc.piece_type == chess.KNIGHT:
            srcs = chess.BB_KNIGHT_ATTACKS[sq] & ~occ
        elif pc.piece_type == chess.KING:
            srcs = chess.BB_KING_ATTACKS[sq] & ~occ
        elif pc.piece_type == chess.BISHOP:
            srcs = board.attacks_mask(sq) & ~occ
        elif pc.piece_type == chess.ROOK:
            srcs = board.attacks_mask(sq) & ~occ
        elif pc.piece_type == chess.QUEEN:
            srcs = board.attacks_mask(sq) & ~occ
        else:
            continue
        for src in chess.SquareSet(srcs):
            # Build predecessor board: move pc from sq -> src, turn = prev_color, no ep
            pred = board.copy(stack=False)
            pred.remove_piece_at(sq)
            pred.set_piece_at(src, pc)
            pred.turn = prev_color
            pred.ep_square = None
            # In pred (prev_color to move), board.turn's king must NOT be in check!
            # And to avoid quietsInCheck in texel, prefer pred where prev_color is ALSO not in check!
            if not pred.is_valid():
                continue
            if pred.is_check():
                continue
            cnt += 1
            if cnt >= 3:
                return cnt
    return cnt


def run_texel_batch(fens, ep_patch=True, nfi_patch=True, capture_stderr=False, timeout=None):
    """Run texelutil.exe -j 1 proofgame -f on a list of FENs."""
    env = os.environ.copy()
    env["PATH"] = MINGW_BIN + os.pathsep + env.get("PATH", "")
    env.pop("TEXEL_PATCH_EP", None)
    env.pop("TEXEL_PATCH_NFI", None)
    env.pop("TEXEL_PATCH_PROM", None)
    env.pop("TEXEL_PATCH_PROM_GOAL", None)
    env.pop("TEXEL_PATCH_PROM_EXACT", None)
    env.pop("TEXEL_PATCH_PROM_GEN", None)
    if ep_patch:
        env["TEXEL_PATCH_EP"] = "1"
    if nfi_patch:
        env["TEXEL_PATCH_NFI"] = "1"
    inp = "\n".join(fens) + "\n"
    res = subprocess.run(
        [TEXEL_EXE, "-j", "1", "proofgame", "-f"],
        input=inp,
        text=True,
        capture_output=True,
        env=env,
        creationflags=BELOW_NORMAL_NO_WINDOW,
        timeout=timeout,
        check=True,
    )
    out_lines = [l.strip() for l in res.stdout.splitlines() if l.strip()]
    assert len(out_lines) == len(fens), f"Expected {len(fens)} lines, got {len(out_lines)}"
    if capture_stderr:
        return out_lines, res.stderr
    return out_lines


def short_verdict(out_line):
    parts = out_line.split()
    v = parts[6]
    if v == "unknown:":
        if "fail:" in parts[7:]:
            return "unknown:fail"
        return "unknown:"
    if v == "legal:":
        return "legal:"
    if v == "illegal:":
        return "illegal: " + " ".join(parts[7:])
    return v


def collect_base_positions(target_per_cat=10):
    """Collect clean no-castling, no-EP, 28..31-man (caps<=4) base positions from pilot1e7 chunks
    for all 4 Stage-1 verdict categories, requiring >=2 quiet non-check reverse moves
    so computeLastMoves does not rewind goalPos. Zero subprocess calls during collection."""
    buckets = {
        "pk_bare": [],
        "pk_forced": [],
        "ext_pk": [],
        "unknown": [],
    }
    for ch in range(40):
        if all(len(v) >= target_per_cat for v in buckets.values()):
            break
        p = os.path.join(PILOT_S1_DIR, f"c{ch:06d}.s1.txt")
        if not os.path.exists(p):
            break
        with open(p, encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) < 7:
                    continue
                if parts[2] != "-" or parts[3] != "-":
                    continue
                verdict = parts[6]
                rest = " ".join(parts[7:])
                cat = None
                if verdict == "illegal:":
                    if rest == "No proof kernel":
                        cat = "pk_bare"
                    elif rest.startswith("No proof kernel forced:"):
                        cat = "pk_forced"
                    elif rest.startswith("No extended proof kernel"):
                        cat = "ext_pk"
                elif verdict == "unknown:" and "fail:" not in parts[7:]:
                    cat = "unknown"
                if cat is None or len(buckets[cat]) >= target_per_cat:
                    continue
                fen4 = " ".join(parts[:4])
                board = chess.Board(fen4 + " 0 1")
                n_men = len(board.piece_map())
                if n_men >= 32 or n_men < 28:
                    continue
                if board.is_check():
                    continue
                if count_quiet_rev_moves(board) < 2:
                    continue
                buckets[cat].append((fen4, short_verdict(line.strip())))
    return buckets


def random_nonpawn_shuffle(fen4, rng, flip_stm=False, max_tries=400):
    """Randomly permute ALL non-pawn pieces not on sealed back-rank squares onto arbitrary
    empty non-sealed squares, preserving bishop square colours, pawn bitboards, castling,
    and ensuring neither king is in check + >= 2 quiet reverse moves."""
    base = chess.Board(fen4 + " 0 1")
    sealed = sealed_back_rank_squares(base)

    fixed_pieces = {}   # sq -> Piece (pawns + anything on sealed back-rank squares)
    moving_pieces = []  # list of (Piece, required_light_or_None)
    for sq, pc in base.piece_map().items():
        if pc.piece_type == chess.PAWN or sq in sealed:
            fixed_pieces[sq] = pc
        else:
            req_lt = is_light(sq) if pc.piece_type == chess.BISHOP else None
            moving_pieces.append((pc, req_lt))

    free_light = [sq for sq in chess.SQUARES if sq not in fixed_pieces and sq not in sealed and is_light(sq)]
    free_dark = [sq for sq in chess.SQUARES if sq not in fixed_pieces and sq not in sealed and not is_light(sq)]

    # Split moving_pieces into light bishops, dark bishops, and other pieces
    lb_pcs = [pc for pc, r in moving_pieces if r is True]
    db_pcs = [pc for pc, r in moving_pieces if r is False]
    ot_pcs = [pc for pc, r in moving_pieces if r is None]

    for _ in range(max_tries):
        if len(lb_pcs) > len(free_light) or len(db_pcs) > len(free_dark):
            return None
        chosen_lb = rng.sample(free_light, len(lb_pcs))
        chosen_db = rng.sample(free_dark, len(db_pcs))
        used = set(chosen_lb) | set(chosen_db)
        rem = [sq for sq in free_light + free_dark if sq not in used]
        if len(ot_pcs) > len(rem):
            return None
        chosen_ot = rng.sample(rem, len(ot_pcs))

        b = chess.Board(None)
        b.clear_board()
        for sq, pc in fixed_pieces.items():
            b.set_piece_at(sq, pc)
        for sq, pc in zip(chosen_lb, lb_pcs):
            b.set_piece_at(sq, pc)
        for sq, pc in zip(chosen_db, db_pcs):
            b.set_piece_at(sq, pc)
        for sq, pc in zip(chosen_ot, ot_pcs):
            b.set_piece_at(sq, pc)
        b.turn = (not base.turn) if flip_stm else base.turn
        b.castling_rights = base.castling_rights
        b.ep_square = None

        if not b.is_valid():
            continue
        if b.is_check():
            continue
        # Ensure we actually moved pieces!
        new_fen4 = " ".join(b.fen().split()[:4])
        if new_fen4 == fen4:
            continue
        if count_quiet_rev_moves(b) < 2:
            continue
        return new_fen4
    return None


def main():
    t0 = time.time()
    rng = random.Random(20261208)
    os.makedirs(SCRATCH_DIR, exist_ok=True)

    print("=== MILESTONE 1 DELIVERABLE B: TEXEL PROOFKERNEL / EXTPROOFKERNEL INPUT AUDIT ===")
    print(f"Binary: {TEXEL_EXE}")
    print(f"Seed: 20261208, PID: {os.getpid()}")

    # -------------------------------------------------------------------------
    # SUITE 1: NON-PAWN PIECE-SQUARE & STM INVARIANCE (200 SHUFFLES + 40 STM FLIPS)
    # -------------------------------------------------------------------------
    buckets = collect_base_positions(target_per_cat=10)
    print("\n--- SUITE 1: Non-Pawn Piece-Square & Side-to-Move Invariance (pilot1e7 real positions) ---")
    for cat, items in buckets.items():
        print(f"  Collected {len(items)} base positions for category '{cat}'")

    batch_fens = []
    batch_meta = []  # (cat, base_idx, test_type, expected_verdict, base_fen)

    for cat in ("pk_bare", "pk_forced", "ext_pk", "unknown"):
        for bi, (base_fen, exp_v) in enumerate(buckets[cat]):
            # First re-verify base FEN itself
            batch_fens.append(base_fen + " 0 1")
            batch_meta.append((cat, bi, "base", exp_v, base_fen))
            # 5 random non-pawn piece shuffles (same STM)
            for k in range(5):
                pf = random_nonpawn_shuffle(base_fen, rng, flip_stm=False)
                if pf is not None:
                    batch_fens.append(pf + " 0 1")
                    batch_meta.append((cat, bi, f"shuffle_{k}", exp_v, base_fen))
            # 1 STM-flipped random non-pawn piece shuffle
            pf_stm = random_nonpawn_shuffle(base_fen, rng, flip_stm=True)
            if pf_stm is not None:
                batch_fens.append(pf_stm + " 0 1")
                batch_meta.append((cat, bi, "shuffle_stm_flip", exp_v, base_fen))

    t1 = time.time()
    outs = []
    # Run in 4 category-sized chunks (each <= 70 FENs, timeout=20s)
    idx_pos = 0
    while idx_pos < len(batch_fens):
        chunk_fens = batch_fens[idx_pos:idx_pos + 70]
        outs.extend(run_texel_batch(chunk_fens, ep_patch=True, nfi_patch=True, timeout=25))
        idx_pos += 70
    print(f"  Ran {len(batch_fens)} Suite-1 FENs through texelutil (EP=1, NFI=1) in {time.time() - t1:.2f}s")

    stats = collections.defaultdict(lambda: [0, 0])  # (cat, test_group) -> [match, total]
    mismatches = []
    for fen, meta, out in zip(batch_fens, batch_meta, outs):
        cat, bi, ttype, exp_v, base_fen = meta
        got_v = short_verdict(out)
        grp = "base" if ttype == "base" else ("stm_flip" if ttype == "shuffle_stm_flip" else "shuffle")
        stats[(cat, grp)][1] += 1
        if got_v == exp_v:
            stats[(cat, grp)][0] += 1
        else:
            mismatches.append((cat, bi, ttype, exp_v, got_v, base_fen, fen))

    print(f"\n  {'Category':12s} | {'Base Match':>12s} | {'Piece Shuffle Match':>20s} | {'Shuffle+STM Flip':>18s}")
    print("  " + "-" * 72)
    for cat in ("pk_bare", "pk_forced", "ext_pk", "unknown"):
        b_m, b_t = stats[(cat, "base")]
        s_m, s_t = stats[(cat, "shuffle")]
        f_m, f_t = stats[(cat, "stm_flip")]
        print(f"  {cat:12s} | {b_m:5d}/{b_t:<6d} | {s_m:9d}/{s_t:<10d} | {f_m:8d}/{f_t:<9d}")
    if mismatches:
        print(f"\n  NOTE: {len(mismatches)} non-matching perturbations (inspecting causes):")
        for m in mismatches[:15]:
            print(f"    cat={m[0]} idx={m[1]} type={m[2]} exp='{m[3]}' got='{m[4]}' fen='{m[6]}'")
    else:
        print("\n  RESULT: 100% INVARIANT (0 mismatches across ALL shuffles and STM flips!)")

    # -------------------------------------------------------------------------
    # SUITE 2: TARGETED POSITIVE CONTROLS FOR EVERY EXACT INPUT DEPENDENCY
    # -------------------------------------------------------------------------
    print("\n--- SUITE 2: Targeted Positive Controls (Minimal 1-Edit Flips) ---")
    controls = []

    # P1: Bishop square colour swap isolating ProofKernel (not distLowerBound):
    # Find a real Suite-1 'unknown' or 'pk_bare' position where flipping 1 bishop's square colour
    # (1-square shift light<->dark) flips directly between 'unknown:' and 'illegal: No proof kernel'!
    p1_pair = None
    for base_fen, exp_v in buckets["unknown"] + buckets["pk_bare"]:
        b0 = chess.Board(base_fen + " 0 1")
        sealed = sealed_back_rank_squares(b0)
        cand_fens, cand_desc = [], []
        for sq, pc in b0.piece_map().items():
            if pc.piece_type != chess.BISHOP or sq in sealed:
                continue
            orig_lt = is_light(sq)
            for nsq in chess.SQUARES:
                if nsq in sealed or b0.piece_at(nsq) is not None or is_light(nsq) == orig_lt:
                    continue
                b1 = b0.copy(stack=False)
                b1.remove_piece_at(sq)
                b1.set_piece_at(nsq, pc)
                if not b1.is_valid() or b1.is_check() or count_quiet_rev_moves(b1) < 2:
                    continue
                cand_fens.append(" ".join(b1.fen().split()[:4]) + " 0 1")
                cand_desc.append(f"{pc.symbol()}@{chess.square_name(sq)}->{chess.square_name(nsq)}")
                break  # 1 opposite-colour square per bishop suffices
        if cand_fens:
            outs1 = run_texel_batch(cand_fens, ep_patch=True, nfi_patch=True, timeout=20)
            target_v = "illegal: No proof kernel" if exp_v == "unknown:" else "unknown:"
            for cf, cd, co in zip(cand_fens, cand_desc, outs1):
                if short_verdict(co) == target_v:
                    if exp_v == "unknown:":
                        p1_pair = (base_fen + " 0 1", cf, cd)
                    else:
                        p1_pair = (cf, base_fen + " 0 1", cd)
                    break
        if p1_pair:
            break
    if p1_pair:
        controls.append((f"P1a_bishop_colour_OK (real pilot1e7, {p1_pair[2]})", p1_pair[0], True, True, "unknown:"))
        controls.append((f"P1b_bishop_colour_FLIP (1-bishop light<->dark -> No PK)", p1_pair[1], True, True, "illegal: No proof kernel"))

    # P2: Sealed original home bishop (deadBishops -> forced: bxDB/bxLB/wxDB/wxLB) isolating ProofKernel!
    # Take a real pilot1e7 'pk_forced' position (which PASSED distLowerBound!) and move a same-colour bishop
    # from elsewhere onto the empty sealed home square (c1/f1/c8/f8) so deadBishops clears!
    p2_pair = None
    HOME_B_MAP = {
        "bxDB": (chess.C1, chess.Piece(chess.BISHOP, chess.WHITE)),
        "bxLB": (chess.F1, chess.Piece(chess.BISHOP, chess.WHITE)),
        "wxLB": (chess.C8, chess.Piece(chess.BISHOP, chess.BLACK)),
        "wxDB": (chess.F8, chess.Piece(chess.BISHOP, chess.BLACK)),
    }
    for base_fen, exp_v in buckets["pk_forced"]:
        tok = exp_v.split("forced:")[-1].strip()
        if tok not in HOME_B_MAP:
            continue
        hsq, bpc = HOME_B_MAP[tok]
        b0 = chess.Board(base_fen + " 0 1")
        if b0.piece_at(hsq) is not None:
            continue
        sealed = sealed_back_rank_squares(b0)
        h_lt = is_light(hsq)
        for sq, pc in b0.piece_map().items():
            if pc == bpc and is_light(sq) == h_lt and sq not in sealed:
                b1 = b0.copy(stack=False)
                b1.remove_piece_at(sq)
                b1.set_piece_at(hsq, pc)
                if not b1.is_valid() or b1.is_check() or count_quiet_rev_moves(b1) < 2:
                    continue
                cf = " ".join(b1.fen().split()[:4]) + " 0 1"
                co = run_texel_batch([cf], ep_patch=True, nfi_patch=True, timeout=15)[0]
                if short_verdict(co) == "unknown:":
                    p2_pair = (cf, base_fen + " 0 1", f"{pc.symbol()}@{chess.square_name(hsq)}->{chess.square_name(sq)}", exp_v)
                    break
        if p2_pair:
            break
    if p2_pair:
        controls.append((f"P2a_sealed_home_INTACT ({p2_pair[2]} intact on home sq)", p2_pair[0], True, True, "unknown:"))
        controls.append((f"P2b_sealed_home_MOVED (move same-col B off home sq -> {p2_pair[3].split('forced:')[1].strip()})", p2_pair[1], True, True, p2_pair[3]))

    # P3: Sealed promotion-rank enemy bishop (calcBishopPromotions: bishopPromRequired, 30 men, caps=2)
    # h8 (light) sealed behind g7=p, h7=p; a7 open AND b7 moved to b6 so a8 is NOT sealed (a2->a8=wLB->e4 is legal!).
    # P3a has 2 wLB (f1, e4), h8 empty -> unknown:. P3b moves ONLY wLB e4 (light) -> h8 (light) -> No PK!
    controls.append((
        "P3a_sealed_prom_h8_FREE (30m: 2 wLB @ f1,e4; g7,h7=p; a8 unsealed)",
        "1nbqkbn1/2pppppp/1p5r/1r6/4B3/1P6/2PPPPPP/RN1QKB1R w - - 0 1",
        True, True, "unknown:"
    ))
    controls.append((
        "P3b_sealed_prom_h8_REQ (30m: move wLB e4->h8 [light!], caught by Step-1 distLowerBound)",
        "1nbqkbnB/2pppppp/1p5r/1r6/8/1P6/2PPPPPP/RN1QKB1R w - - 0 1",
        True, True, "illegal: Other"
    ))

    # P4: Castling right bit (blockedByKing disabling d/f promotions, proofkernel.cpp:50-55, 83-87; 30 men, caps=2)
    # Only d-pawn can move (a2..c2,e2..h2 unmoved) and only d7 is open (a7..c7,e7..h7 unmoved); White has 2Q.
    # P4a cstl='-' -> unknown:; P4b cstl='k' blocks e8 -> kingDiagBlock disables d-file promotions -> No PK!
    controls.append((
        "P4a_castling_kingDiagBlock_OFF (30m: cstl='-', d-pawn promotes d8)",
        "rnb1kbnr/ppp1pppp/q7/Q7/8/8/PPP1PPPP/RNBQKB1R w - - 0 1",
        True, True, "unknown:"
    ))
    controls.append((
        "P4b_castling_kingDiagBlock_ON (30m: cstl='k', e8 blocks d-file prom!)",
        "rnb1kbnr/ppp1pppp/q7/Q7/8/8/PPP1PPPP/RNBQKB1R w k - 0 1",
        True, True, "illegal: No proof kernel"
    ))

    # P5: Subtle C++ catch — canRQProm on file e (proofkernel.cpp:87-96; 30 men, caps=2)!
    # Only e-pawn can move/promote; e8 blocked by bK (cstl='k'); White needs 1 Q prom via e7xd8=Q.
    # P5a puts Q on d8 -> rqPromote=true -> unknown:; P5b moves Q d8->a5 -> rqPromote=false -> No PK!
    # P5c has 3N (N on a5) -> knight capture-prom allowed even with rqPromote=false -> unknown:!
    controls.append((
        "P5a_canRQProm_Q_on_d8 (30m: cstl='k', e-pawn, 2Q with Q@d8 -> rqProm=T)",
        "rnbQkbnr/pppp1ppp/8/8/8/8/PPPP1PPP/RNBQKBNR b k - 0 1",
        True, True, "unknown:"
    ))
    controls.append((
        "P5b_canRQProm_Q_off_d8f8 (30m: cstl='k', e-pawn, 2Q @ d1,a5 -> rqProm=F)",
        "rnb1kbnr/pppp1ppp/8/Q7/8/8/PPPP1PPP/RNBQKBNR b k - 0 1",
        True, True, "illegal: No proof kernel"
    ))
    controls.append((
        "P5c_canRQProm_N_control (30m: cstl='k', e-pawn, 3N @ b1,g1,a5 -> N ok)",
        "rnb1kbnr/pppp1ppp/8/N7/8/8/PPPP1PPP/RNBQKBNR b k - 0 1",
        True, True, "unknown:"
    ))

    # P6: ExtProofKernel pawn-rank sensitivity (same goalColumns string, shift 1 pawn's rank!)
    # Take the first real ext_pk base position from Suite 1 and try shifting a single pawn's rank on its file
    # (preserving exact vertical W/B order on that file and preserving rank-2/7 unmoved status!).
    p6_pair = None
    for base_fen, exp_v in buckets["ext_pk"]:
        b0 = chess.Board(base_fen + " 0 1")
        # Try shifting any non-home pawn (ranks 3..6) up or down by 1..3 ranks without crossing another pawn on same file
        cand_fens = []
        cand_desc = []
        for f in range(8):
            file_pawns = []
            for r in range(1, 7):
                pc = b0.piece_at(chess.square(f, r))
                if pc and pc.piece_type == chess.PAWN:
                    file_pawns.append((r, pc))
            for idx_p, (r, pc) in enumerate(file_pawns):
                # Do NOT touch home-rank pawns (r=1 for W, r=6 for B) so blocked bits stay identical!
                if (pc.color == chess.WHITE and r == 1) or (pc.color == chess.BLACK and r == 6):
                    continue
                lo = (file_pawns[idx_p - 1][0] + 1) if idx_p > 0 else 2  # keep off rank 2 for W
                hi = (file_pawns[idx_p + 1][0] - 1) if idx_p + 1 < len(file_pawns) else 5  # keep off rank 7 for B
                for nr in range(lo, hi + 1):
                    if nr == r:
                        continue
                    nsq = chess.square(f, nr)
                    if b0.piece_at(nsq) is not None:
                        continue
                    b1 = b0.copy(stack=False)
                    b1.remove_piece_at(chess.square(f, r))
                    b1.set_piece_at(nsq, pc)
                    if not b1.is_valid() or b1.is_check():
                        continue
                    if count_quiet_rev_moves(b1) < 2:
                        continue
                    cand_fens.append(" ".join(b1.fen().split()[:4]) + " 0 1")
                    cand_desc.append(f"{chess.square_name(chess.square(f,r))}->{chess.square_name(nsq)}")
        if cand_fens:
            try:
                c_outs = run_texel_batch(cand_fens[:25], ep_patch=True, nfi_patch=True, timeout=20)
            except subprocess.TimeoutExpired:
                c_outs = []
            for cf, cd, co in zip(cand_fens[:25], cand_desc[:25], c_outs):
                if short_verdict(co) == "unknown:":
                    p6_pair = (base_fen + " 0 1", cf, cd)
                    break
        if p6_pair:
            break
    if p6_pair:
        controls.append(("P6a_extPK_base (real No extended proof kernel)", p6_pair[0], True, True, "illegal: No extended proof kernel"))
        controls.append((f"P6b_extPK_rank_shift ({p6_pair[2]}, SAME goalColumns & home pawns!)", p6_pair[1], True, True, "unknown:"))

    # P7: Stage-1 computeLastMoves + TEXEL_PATCH_NFI sensitivity (C10 witness!)
    c10_fen = "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq - 0 1"
    controls.append(("P7a_C10_witness_default_NFI_ON (useNonForcedIrreversible=true)", c10_fen, True, False, "illegal: No proof kernel forced: wxLB"))
    controls.append(("P7b_C10_witness_patched_NFI_OFF (TEXEL_PATCH_NFI=1)", c10_fen, True, True, "unknown:"))

    # P7c/d: Piece-square move putting STM king in check with impossible last move
    # Base: unknown legal position; move Black rook to give impossible simultaneous check / blocked check
    controls.append(("P7c_check_retro_OK (30m: free quiet moves)", "rnbqkbnr/ppppppp1/8/8/8/8/PPPPPP1P/RNBQKBNR w - - 0 1", True, True, "unknown:"))
    controls.append(("P7d_check_retro_FAIL (30m: orth+orth double check Ra5+Rh5 on wK@e5)", "1nbqkbn1/ppppppp1/8/r3K2r/8/8/PPPPPP1P/RNBQ1BNR w - - 0 1", True, True, "illegal: No possible last move"))

    # P8: 32-man computeDeadlockedPieces sensitivity (proofgame.cpp:1511-1572)
    controls.append(("P8a_32man_deadlock_OK (knights swapped b1<->g1, all pawns home)", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", True, True, "legal:"))
    controls.append(("P8b_32man_deadlock_MOVED (swap Ra1<->Qd1 behind 8 home pawns -> deadlocked!)", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/QNBKRBNR w kq - 0 1", True, True, "illegal: Other"))
    # Also 32-man legal knight move (Nf3) vs 32-man deadlocked Ra1<->Bc1 swap:
    controls.append(("P8c_32man_legal_Nf3", "rnbqkbnr/pppppppp/8/8/8/5N2/PPPPPPPP/RNBQKB1R b KQkq - 0 1", True, True, "legal:"))

    # Execute Suite 2 in 2 batched calls (NFI=True batch and NFI=False C10 call with stderr)
    print(f"\n  {'Control':72s} | {'Expected':36s} | {'Actual':36s} | {'OK'}")
    print("  " + "-" * 155)
    p2_pass = 0
    c10_stderr = ""
    nfi_true_idx = [i for i, c in enumerate(controls) if c[3]]
    nfi_false_idx = [i for i, c in enumerate(controls) if not c[3]]
    verdict_by_i = {}
    if nfi_true_idx:
        outs_t = run_texel_batch([controls[i][1] for i in nfi_true_idx], ep_patch=True, nfi_patch=True, timeout=20)
        for i, o in zip(nfi_true_idx, outs_t):
            verdict_by_i[i] = short_verdict(o)
    for i in nfi_false_idx:
        outs_f, err_f = run_texel_batch([controls[i][1]], ep_patch=controls[i][2], nfi_patch=controls[i][3], capture_stderr=True, timeout=20)
        verdict_by_i[i] = short_verdict(outs_f[0])
        if controls[i][0].startswith("P7a_"):
            c10_stderr = err_f
    for i, (label, fen, ep_p, nfi_p, exp_v) in enumerate(controls):
        got_v = verdict_by_i[i]
        ok = (got_v == exp_v)
        if ok:
            p2_pass += 1
        print(f"  {label:72s} | {exp_v:36s} | {got_v:36s} | {'PASS' if ok else 'DIFF'}")

    print(f"\n  Suite 2 summary: {p2_pass}/{len(controls)} controls matched exact predicted Stage-1 verdicts.")
    print("\n--- Suite 2 Exact Control FENs (for independent reproduction) ---")
    for label, fen, ep_p, nfi_p, exp_v in controls:
        print(f"  {label}: {fen}  [EP={int(ep_p)}, NFI={int(nfi_p)}]")

    # Print key diagnostic excerpt of C10 stderr showing WHY wxLB appeared!
    print("\n--- C10 Witness stderr excerpt (showing computeLastMoves NFI rewind -> wxLB) ---")
    for line in c10_stderr.splitlines():
        if any(k in line for k in ("Only irreversible", "Forced last", "New goalPos", "Checking move", "found:")):
            print("  " + line)

    # Also write a small batch file for direct run_capped.ps1 execution of texelutil.exe
    # so cpu_cap_confirm.txt explicitly confirms texelutil.exe PID PriorityClass=BelowNormal Affinity=2!
    sample_batch_path = os.path.join(SCRATCH_DIR, "texel_cap_check_in.fen")
    with open(sample_batch_path, "w", encoding="utf-8") as fb:
        for fen in batch_fens[:60]:
            fb.write(fen + "\n")
    print(f"\nWrote 60-FEN batch to {sample_batch_path} for direct texelutil Get-Process cap check.")
    print(f"TOTAL_ELAPSED_SEC {time.time() - t0:.2f}")


if __name__ == "__main__":
    main()
