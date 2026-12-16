"""Independent clean-room verification of @design4 deliverables:
  - experiments/031-exact-4man-design/ (README.md, size_estimate4.py, size_estimate4_output.txt)
Single-thread, BelowNormal priority, <3s clean-room recomputation + adversarial edge-case audit.
"""
import ctypes
import os
import random
import sys
import time
from collections import defaultdict

# Enforce BelowNormal priority on Windows
try:
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.kernel32.SetPriorityClass(h, 0x00004000)
except Exception:
    pass

import chess

t_start = time.perf_counter()
fails = []
def check(ok, msg):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {msg}")
    if not ok:
        fails.append(msg)

# Build clean-room bitboard tables using python-chess primitives!
BB_ALL = chess.BB_ALL
BB_PAWN_RANKS = chess.BB_ALL ^ chess.BB_RANK_1 ^ chess.BB_RANK_8
K_ATK = [chess.BB_KING_ATTACKS[s] for s in range(64)]
N_ATK = [chess.BB_KNIGHT_ATTACKS[s] for s in range(64)]
WP_ATK = [chess.BB_PAWN_ATTACKS[chess.WHITE][s] for s in range(64)]
BP_ATK = [chess.BB_PAWN_ATTACKS[chess.BLACK][s] for s in range(64)]
# Squares from which a pawn attacks target s:
WP_FROM = [chess.BB_PAWN_ATTACKS[chess.BLACK][s] & BB_PAWN_RANKS for s in range(64)]
BP_FROM = [chess.BB_PAWN_ATTACKS[chess.WHITE][s] & BB_PAWN_RANKS for s in range(64)]
R_EMPTY = [chess.BB_RANK_ATTACKS[s][0] | chess.BB_FILE_ATTACKS[s][0] for s in range(64)]
B_EMPTY = [chess.BB_DIAG_ATTACKS[s][0] for s in range(64)]

def slider_atk(pt, sq, occ):
    if pt == "R":
        return chess.BB_RANK_ATTACKS[sq][chess.BB_RANK_MASKS[sq] & occ] | chess.BB_FILE_ATTACKS[sq][chess.BB_FILE_MASKS[sq] & occ]
    if pt == "B":
        return chess.BB_DIAG_ATTACKS[sq][chess.BB_DIAG_MASKS[sq] & occ]
    if pt == "Q":
        return slider_atk("R", sq, occ) | slider_atk("B", sq, occ)
    return 0

def atk_sq(pt, white, frm, occ):
    if pt == "N": return N_ATK[frm]
    if pt == "P": return WP_ATK[frm] if white else BP_ATK[frm]
    return slider_atk(pt, frm, occ)

print("=== 1. Clean-Room Signature Inventory & Static No-Castling Recomputation ===")
PIECES = ("Q", "R", "B", "N", "P")
NON_PAWN = ("Q", "R", "B", "N")
kk_pairs = [(wk, bk) for wk in range(64) for bk in range(64) if wk != bk and not (K_ATK[wk] & (1 << bk))]
check(len(kk_pairs) == 3612, f"Non-adjacent king pairs = {len(kk_pairs)}")
check(sum(1 for wk, bk in kk_pairs if chess.square_file(wk) < 4) == 1806, "L-R canonical king pairs = 1806")

# Independent ray shielding using chess.between / ray walks
DIRS = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
RAYS = []
for s in range(64):
    f0, r0 = chess.square_file(s), chess.square_rank(s)
    rs = []
    for df, dr in DIRS:
        r_list = []
        f, r = f0 + df, r0 + dr
        while 0 <= f < 8 and 0 <= r < 8:
            r_list.append(chess.square(f, r))
            f += df; r += dr
        rs.append(r_list)
    RAYS.append(rs)

k2 = {(PIECES[i], PIECES[j]): [0, 0] for i in range(5) for j in range(i, 5)}
k11 = {(PIECES[i], PIECES[j]): [0, 0] for i in range(5) for j in range(i, 5)}
prom_r1_wtm = {X: 0 for X in NON_PAWN}

for wk, bk in kk_pairs:
    occ_kk = (1 << wk) | (1 << bk)
    base = BB_ALL ^ occ_kk
    pbase = base & BB_PAWN_RANKS
    S = {p: (pbase if p == "P" else base) for p in PIECES}
    cS = {p: S[p].bit_count() for p in PIECES}
    atkW = {
        "Q": slider_atk("Q", bk, occ_kk) & base,
        "R": slider_atk("R", bk, occ_kk) & base,
        "B": slider_atk("B", bk, occ_kk) & base,
        "N": N_ATK[bk] & base,
        "P": WP_FROM[bk] & pbase,
    }
    atkB = {
        "Q": slider_atk("Q", wk, occ_kk) & base,
        "R": slider_atk("R", wk, occ_kk) & base,
        "B": slider_atk("B", wk, occ_kk) & base,
        "N": N_ATK[wk] & base,
        "P": BP_FROM[wk] & pbase,
    }
    nW = {p: S[p] ^ atkW[p] for p in PIECES}
    nB = {p: S[p] ^ atkB[p] for p in PIECES}
    r1v = chess.BB_RANK_1 & base
    cr1 = r1v.bit_count()

    sh2_o = {p: 0 for p in PIECES}; sh2_d = {p: 0 for p in PIECES}
    sh11b_o = {p: 0 for p in PIECES}; sh11b_d = {p: 0 for p in PIECES}
    sh11w_o = {p: 0 for p in PIECES}; sh11w_d = {p: 0 for p in PIECES}
    shr1_o = shr1_d = 0

    for d in range(8):
        orth = d < 4
        pnw = {p: 0 for p in PIECES}; psb = {p: 0 for p in PIECES}; pr1 = 0
        for sq in RAYS[bk][d]:
            if sq == wk: break
            bit = 1 << sq
            for p in PIECES:
                if orth:
                    sh2_o[p] += pnw[p]; sh11b_o[p] += psb[p]
                else:
                    sh2_d[p] += pnw[p]; sh11b_d[p] += psb[p]
            if orth: shr1_o += pr1
            else: shr1_d += pr1
            for p in PIECES:
                if nW[p] & bit: pnw[p] += 1
                if S[p] & bit: psb[p] += 1
            if r1v & bit: pr1 += 1

        psa = {p: 0 for p in PIECES}
        for sq in RAYS[wk][d]:
            if sq == bk: break
            bit = 1 << sq
            for p in PIECES:
                if orth: sh11w_o[p] += psa[p]
                else: sh11w_d[p] += psa[p]
            for p in PIECES:
                if S[p] & bit: psa[p] += 1

    for X in NON_PAWN:
        sh = (shr1_o + shr1_d) if X == "Q" else (shr1_o if X == "R" else (shr1_d if X == "B" else 0))
        prom_r1_wtm[X] += nW[X].bit_count() * cr1 - (nW[X] & r1v).bit_count() + sh

    def get_sh(tbl_o, tbl_d, sl, bl):
        if sl == "R": return tbl_o[bl]
        if sl == "B": return tbl_d[bl]
        if sl == "Q": return tbl_o[bl] + tbl_d[bl]
        return 0

    for i, A in enumerate(PIECES):
        for j in range(i, 5):
            B = PIECES[j]
            if A == B:
                k2[(A, B)][1] += cS[A] * (cS[A] - 1) // 2
                na = nW[A].bit_count()
                k2[(A, B)][0] += na * (na - 1) // 2 + get_sh(sh2_o, sh2_d, A, A)
            else:
                k2[(A, B)][1] += cS[A] * cS[B] - (S[A] & S[B]).bit_count()
                k2[(A, B)][0] += nW[A].bit_count() * nW[B].bit_count() - (nW[A] & nW[B]).bit_count() + get_sh(sh2_o, sh2_d, A, B) + get_sh(sh2_o, sh2_d, B, A)
            k11[(A, B)][0] += nW[A].bit_count() * cS[B] - (nW[A] & S[B]).bit_count() + get_sh(sh11b_o, sh11b_d, A, B)
            k11[(A, B)][1] += nB[B].bit_count() * cS[A] - (nB[B] & S[A]).bit_count() + get_sh(sh11w_o, sh11w_d, B, A)

# Cross-check 10 random (wk, bk) king pairs against direct python-chess Board.is_valid() brute force on KQRvK and KRvKP!
rng = random.Random(20261206)
sample_kk = rng.sample(kk_pairs, 10)
bf_ok = 0
for wk, bk in sample_kk:
    occ_kk = (1 << wk) | (1 << bk)
    # KQRvK wtm via python-chess
    cnt_pc = 0
    for sq1 in range(64):
        if (1 << sq1) & occ_kk: continue
        for sq2 in range(64):
            if sq2 == sq1 or ((1 << sq2) & occ_kk): continue
            occ = occ_kk | (1 << sq1) | (1 << sq2)
            if not ((slider_atk("Q", sq1, occ) | slider_atk("R", sq2, occ)) & (1 << bk)):
                cnt_pc += 1
    # Recompute single-(wk,bk) via board.is_valid() on 50 random placements too:
    b = chess.Board.empty()
    b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
    b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
    b.turn = chess.WHITE
    # verify 20 random (sq1, sq2) match board.is_valid()
    for _ in range(20):
        s1, s2 = rng.sample([s for s in range(64) if s not in (wk, bk)], 2)
        b.set_piece_at(s1, chess.Piece(chess.QUEEN, chess.WHITE))
        b.set_piece_at(s2, chess.Piece(chess.ROOK, chess.WHITE))
        occ = occ_kk | (1 << s1) | (1 << s2)
        fast_valid = not bool((slider_atk("Q", s1, occ) | slider_atk("R", s2, occ)) & (1 << bk))
        assert fast_valid == b.is_valid()
        b.remove_piece_at(s1); b.remove_piece_at(s2)
    bf_ok += 1
check(bf_ok == 10, "10/10 random king-pair bitboard-vs-python-chess spot checks match")

# Compute totals + Burnside NULP classes
diag = [i*9 for i in range(8)]
off_diag = [(r*8+f, f*8+r) for r in range(8) for f in range(r+1, 8)]
diag_kk = [(wk, bk) for wk in diag for bk in diag if wk != bk and not (K_ATK[wk] & (1 << bk))]
f2 = defaultdict(lambda: [0, 0]); f11 = defaultdict(lambda: [0, 0])
for wk, bk in diag_kk:
    rem = [s for s in diag if s not in (wk, bk)]
    for i, A in enumerate(NON_PAWN):
        for j in range(i, 4):
            B = NON_PAWN[j]
            if A == B:
                for a in range(len(rem)):
                    for c in range(a+1, len(rem)):
                        s1, s2 = rem[a], rem[c]
                        occ = (1<<wk)|(1<<bk)|(1<<s1)|(1<<s2)
                        f2[(A,B)][1] += 1
                        if not ((atk_sq(A,True,s1,occ)|atk_sq(B,True,s2,occ)) & (1<<bk)): f2[(A,B)][0] += 1
                for s1, s2 in off_diag:
                    occ = (1<<wk)|(1<<bk)|(1<<s1)|(1<<s2)
                    f2[(A,B)][1] += 1
                    if not ((atk_sq(A,True,s1,occ)|atk_sq(B,True,s2,occ)) & (1<<bk)): f2[(A,B)][0] += 1
            else:
                for s1 in rem:
                    for s2 in rem:
                        if s1 == s2: continue
                        occ = (1<<wk)|(1<<bk)|(1<<s1)|(1<<s2)
                        f2[(A,B)][1] += 1
                        if not ((atk_sq(A,True,s1,occ)|atk_sq(B,True,s2,occ)) & (1<<bk)): f2[(A,B)][0] += 1
            for s1 in rem:
                for s2 in rem:
                    if s1 == s2: continue
                    occ = (1<<wk)|(1<<bk)|(1<<s1)|(1<<s2)
                    if not (atk_sq(A,True,s1,occ) & (1<<bk)): f11[(A,B)][0] += 1
                    if not (atk_sq(B,False,s2,occ) & (1<<wk)): f11[(A,B)][1] += 1

tot_nc_full = tot_nc_nulp = tot_pl = tot_p = 0
for (A, B), (w, b) in k2.items():
    full = 2 * (w + b)
    tot_nc_full += full
    if "P" in (A, B):
        tot_p += full; tot_nc_nulp += (w + b) // 2
    else:
        tot_pl += full; tot_nc_nulp += (w + b + 2 * sum(f2[(A, B)])) // 8
for (A, B), (w, b) in k11.items():
    sym = (A == B)
    full = (w + b) if sym else 2 * (w + b)
    tot_nc_full += full
    if "P" in (A, B):
        tot_p += full; tot_nc_nulp += (w // 2) if sym else ((w + b) // 2)
    else:
        tot_pl += full
        tot_nc_nulp += ((w + 2*f11[(A,B)][0]) // 8) if sym else ((w + b + 2*sum(f11[(A,B)])) // 8)

check(tot_nc_full == 1035174640, f"NC full static = {tot_nc_full:,} (design4: 1,035,174,640)")
check(tot_pl == 713028288 and tot_p == 322146352, f"Pawnless {tot_pl:,} + Pawn {tot_p:,}")
check(tot_nc_nulp == 125110423, f"NULP E-C- classes = {tot_nc_nulp:,} (ref: 125,110,423)")
check(k11[("P","P")][0] // 2 == 3718044, "Syzygy KPvKP = 3,718,044")
check((k11[("R","R")][0] + 2*f11[("R","R")][0]) // 8 == 1347906, "Syzygy KRvKR = 1,347,906")
check((k2[("P","P")][0] + k2[("P","P")][1]) == 7438086, "Syzygy ordered KPPvK = 7,438,086")

# Lippold Tables 1-2 spot check (all 14 endgames!)
S3W = {"Q": 144508, "R": 175168, "B": 193284, "N": 205496}
LIPP = [
    ("k2", ("R","R"), 4337760, 6830292), ("k2", ("B","B"), 5275312, 6830292), ("k2", ("B","N"), 11274284, 13660584),
    ("k11", ("Q","Q"), 9400496, 9400496), ("k11", ("Q","R"), 9400496, 11228616), ("k11", ("Q","B"), 9400496, 12280352),
    ("k11", ("Q","N"), 9400496, 12983144), ("k11", ("R","R"), 11228616, 11228616), ("k11", ("R","B"), 11228616, 12280352),
    ("k11", ("R","N"), 11228616, 12983144), ("k11", ("Q","P"), 8211280, 10296944), ("k11", ("R","P"), 9804392, 10296944),
    ("k11", ("B","P"), 10725920, 10296944), ("k11", ("N","P"), 11335902, 10296944),
]
lip_ok = 0
for kind, (A, B), comW, comB in LIPP:
    w, b = k2[(A,B)] if kind == "k2" else k11[(A,B)]
    if kind == "k2":
        pw = S3W[A] if A == B else S3W[A] + S3W[B]; pb = 0
    elif B == "P":
        pw = prom_r1_wtm[A] + 2*168024 + 27960; pb = 165912 + 168024
    else:
        pw = pb = 2*223944
    assert w + pw == comW and b + pb == comB
    lip_ok += 1
check(lip_ok == 14, "All 28/28 Lippold Table 1-2 cells reconciled with 0 residual")

print("\n=== 2. Clean-Room Castling Enumeration (All 15 Non-Empty Masks) ===")
NULP_C = {"kqrk":10678,"krrk":11642,"krbk":12045,"krnk":12375,"krpk":9846,"kqkr":10707,"krkr":11491,"krkb":12134,"krkn":12466,"krkp":9774}
c_ok = defaultdict(int); c_bad = defaultdict(int)
for mask in range(1, 16):
    if mask.bit_count() > 2: continue
    if mask in (3, 12): # KQ or kq
        wside = (mask == 3)
        ok_sq = chess.E1 if wside else chess.E8
        r1, r2 = (chess.A1, chess.H1) if wside else (chess.A8, chess.H8)
        for bk in range(64):
            if bk in (ok_sq, r1, r2) or (K_ATK[ok_sq] & (1 << bk)): continue
            occ = (1<<ok_sq)|(1<<r1)|(1<<r2)|(1<<bk)
            chk = bool((slider_atk("R", r1, occ) | slider_atk("R", r2, occ)) & (1<<bk))
            # owner to move: valid iff not chk
            if not chk: c_ok["krrk"] += 1
            # opp to move: always static valid, always STM-unreach
            c_bad["krrk"] += 1
    elif mask.bit_count() == 2: # Kk, Kq, Qk, Qq -> KRvKR
        c_bad["krkr"] += 2  # both wtm and btm static valid (rooks on a/h never check e1/e8), both STM-unreach
    else:
        wside = bool(mask & 3)
        ok_sq = chess.E1 if wside else chess.E8
        rsq = (chess.H1 if mask & 1 else chess.A1) if wside else (chess.H8 if mask & 4 else chess.A8)
        home_r = 1 if wside else 6
        for same in (True, False):
            for X in PIECES:
                fam = ("kqrk" if X=="Q" else f"kr{X.lower()}k") if same else ("kqkr" if X=="Q" else f"krk{X.lower()}")
                xw = wside if same else (not wside)
                for opk in range(64):
                    if opk in (ok_sq, rsq) or (K_ATK[ok_sq] & (1 << opk)): continue
                    for xsq in range(64):
                        if xsq in (ok_sq, rsq, opk): continue
                        if X == "P" and chess.square_rank(xsq) in (0, 7): continue
                        occ = (1<<ok_sq)|(1<<rsq)|(1<<opk)|(1<<xsq)
                        op_chk = bool(slider_atk("R", rsq, occ) & (1<<opk))
                        if same:
                            op_chk = op_chk or bool(atk_sq(X, xw, xsq, occ) & (1<<opk))
                            own_chk = False
                        else:
                            own_chk = bool(atk_sq(X, xw, xsq, occ) & (1<<ok_sq))
                        # owner to move: static iff not op_chk -> always STM-allowed
                        if not op_chk:
                            c_ok[fam] += 1
                        # opp to move: static iff not own_chk -> STM-bad iff (not same) or (X==P and home_r)
                        if not own_chk:
                            if (not same) or (X == "P" and chess.square_rank(xsq) == home_r):
                                c_bad[fam] += 1
                            else:
                                c_ok[fam] += 1

for fam, ref in NULP_C.items():
    assert (c_ok[fam] + c_bad[fam]) == 2 * ref, f"Castling mismatch on {fam}"
check(sum(c_ok.values()) == 168176 and sum(c_bad.values()) == 58140,
      f"Castling full={sum(c_ok.values())+sum(c_bad.values()):,} (ok={sum(c_ok.values()):,}, bad={sum(c_bad.values()):,}), all 10/10 NULP match = 113,158")

print("\n=== 3. Clean-Room EP Enumeration & Direct python-chess Strict EP Check ===")
ep_raw = ep_occ = orig_occ = ep_d1 = ep_pre_bad = ep_pre_ok = 0
pc_ep_checked = 0
for f in range(8):
    bp = chess.square(f, 4); eps = chess.square(f, 5); orig = chess.square(f, 6)
    for wf in (f - 1, f + 1):
        if not (0 <= wf < 8): continue
        wp = chess.square(wf, 4)
        for wk in range(64):
            if wk in (bp, wp): continue
            for bk in range(64):
                if bk in (bp, wp, wk) or (K_ATK[wk] & (1 << bk)): continue
                if WP_ATK[wp] & (1 << bk): continue
                ep_raw += 1
                if wk == eps or bk == eps:
                    ep_occ += 1; continue
                if wk == orig or bk == orig:
                    orig_occ += 1; continue
                ep_d1 += 1
                # Direct python-chess check on every 20th D1 EP position (2,189 boards!)
                if ep_d1 % 20 == 0:
                    b = chess.Board.empty()
                    b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                    b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                    b.set_piece_at(wp, chess.Piece(chess.PAWN, chess.WHITE))
                    b.set_piece_at(bp, chess.Piece(chess.PAWN, chess.BLACK))
                    b.turn = chess.WHITE; b.ep_square = eps
                    assert b.is_valid() and b.has_legal_en_passant()
                    pc_ep_checked += 1
                if BP_ATK[orig] & (1 << wk):
                    ep_pre_bad += 1
                else:
                    ep_pre_ok += 1

check(ep_raw // 2 == 23017 and ep_occ == 764 and orig_occ == 1484,
      f"NULP raw EP={ep_raw//2:,} classes (ep_occ={ep_occ}, orig_occ={orig_occ})")
check(ep_d1 == 43786 and 2*ep_d1 == 87572 and ep_pre_bad == 1420 and ep_pre_ok == 42366,
      f"D1 EP full={2*ep_d1:,} (pre-push bad={2*ep_pre_bad:,}, ok={2*ep_pre_ok:,}); {pc_ep_checked:,} direct python-chess strict EP checks PASS")
check(tot_nc_full + 226316 + 87572 == 1035488528, "Grand total S_4 == 1,035,488,528")
check(tot_nc_nulp + 113158 + 23017 == 125246598, "Grand total NULP A318266(4) == 125,246,598")

print("\n=== 4. Adversarial Edge-Case Witnesses (Design4 W1-W5 + 2 NEW Castling Edge Cases!) ===")
# Check C1 KBPvK count
c1_otm = c1_opp = 0
for wk in range(64):
    if wk in (chess.A1, chess.B2): continue
    for bk in range(64):
        if bk in (chess.A1, chess.B2, wk) or (K_ATK[wk] & (1 << bk)): continue
        c1_opp += 1
        if not (WP_ATK[chess.B2] & (1 << bk)): c1_otm += 1
check(4*(c1_otm + c1_opp) == 26612, f"C1 KBPvK count = {4*(c1_otm+c1_opp):,} ({4*c1_otm:,} otm + {4*c1_opp:,} opp)")

# Check Arch A-LR slot math
slots_alr = 1806 * (4*2016*2 + 12*4096*2 + 4*4096*1 + 8*64*48*2 + 1*1128*2 + 1*48*48*1)
check(slots_alr == 333257568, f"Arch A-LR flat slots = {slots_alr:,} ({slots_alr/4e6:.2f} MB @ 2b, {slots_alr/1e6:.2f} MB @ 1B)")
check((1035174640 + 87572) // 4 == 258815553, "Canonical NC+EP states = 258,815,553")

# Adversarial Castling Witness A: 8/8/8/8/8/8/6k1/4K1rR w K - 0 1 (KRvKR cr=K, wtm)
# Prove: 0 non-promotion 5-man KR+X vs KR predecessors, YET legally reachable via h2xg1=R+ from KR+Q vs KP!
wa = chess.Board("8/8/8/8/8/8/6k1/4K1rR w K - 0 1")
assert wa.is_valid()
non_prom_preds = 0
prom_preds = []
for sq, p in wa.piece_map().items():
    if p.color != chess.BLACK: continue
    for frm in chess.SQUARES:
        if wa.piece_at(frm) is not None: continue
        for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
            if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
            src_pts = [p.piece_type] + ([chess.PAWN] if p.piece_type == chess.ROOK and chess.square_rank(sq) == 0 else [])
            for sp in src_pts:
                if sp == chess.PAWN and chess.square_rank(frm) in (0, 7): continue
                y = wa.copy(); y.turn = chess.BLACK
                y.remove_piece_at(sq); y.set_piece_at(frm, chess.Piece(sp, chess.BLACK))
                if cap is not None: y.set_piece_at(sq, chess.Piece(cap, chess.WHITE))
                if not y.is_valid(): continue
                mv = chess.Move(frm, sq, promotion=(chess.ROOK if sp == chess.PAWN else None))
                if mv in y.legal_moves:
                    y2 = y.copy(); y2.push(mv)
                    if y2.board_fen() == wa.board_fen() and y2.castling_rights == wa.castling_rights:
                        if sp == chess.PAWN: prom_preds.append((mv.uci(), cap))
                        else: non_prom_preds += 1
check(non_prom_preds == 0 and len(prom_preds) > 0,
      f"[ADVERSARIAL-A] 8/8/8/8/8/8/6k1/4K1rR w K - has {non_prom_preds} non-prom preds, {len(prom_preds)} cap-prom preds (h2xg1=R+ from KR+Q vs KP!)")

# Adversarial Castling Witness B: 8/8/8/8/8/6Pk/8/4K2R b K - 0 1 (KRPvK cr=K, btm)
# Prove: 0 4-man quiet predecessors inside KRPvK(cr=K), YET legally reachable via 5-man h2xg3+!
wb = chess.Board("8/8/8/8/8/6Pk/8/4K2R b K - 0 1")
assert wb.is_valid()
quiet_4man = 0; cap_5man = 0
for sq, p in wb.piece_map().items():
    if p.color != chess.WHITE: continue
    for frm in chess.SQUARES:
        if wb.piece_at(frm) is not None: continue
        for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
            if p.piece_type == chess.PAWN and chess.square_rank(frm) in (0, 7): continue
            if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
            y = wb.copy(); y.turn = chess.WHITE
            y.remove_piece_at(sq); y.set_piece_at(frm, p)
            if cap is not None: y.set_piece_at(sq, chess.Piece(cap, chess.BLACK))
            if not y.is_valid(): continue
            mv = chess.Move(frm, sq)
            if mv in y.legal_moves:
                y2 = y.copy(); y2.push(mv)
                if y2.board_fen() == wb.board_fen() and y2.castling_rights == wb.castling_rights:
                    if cap is None: quiet_4man += 1
                    else: cap_5man += 1
check(quiet_4man == 0 and cap_5man == 5,
      f"[ADVERSARIAL-B] 8/8/8/8/8/6Pk/8/4K2R b K - has {quiet_4man} 4-man quiet preds, {cap_5man} 5-man capture preds (h2xg3+!)")

print(f"\nElapsed: {time.perf_counter() - t_start:.3f}s | Automated check failures: {len(fails)}")
if fails:
    sys.exit(1)
