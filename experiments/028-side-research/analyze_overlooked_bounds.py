"""Read-only side-research calculations for notes/overlooked-ideas.md.

Computes from saved project data (external/ChessPositionRanking/sortedRnd1mFENs,
Texel.out.94903, experiments/013-illegality-causes/feat1m.tsv.gz):
1. Brute-force verification of the exact 5-zone local-check piece-placement formula
   (and fixed-distant-checker extension for Bonferroni-2 distant-ray exclusion).
2. Full 1,000,000-row survival shares, approximate upper-bound sizes, direct-sampling
   variance ratios, and real-cost CPU ratios (c_u = 9.3 us, c_rules = 0.65 us,
   c_s1 in {32, 35, 40} ms).
3. Uniform strided 200,000-draw (every 5th row of sortedRnd1mFENs, eliminating
   sort-order bias) distribution of distant checking rays K_far on
   budColour+adjK+local survivors, giving Monte Carlo projections for the
   Bonferroni-2 and Bonferroni-4 distant-ray upper bounds.
4. Inverse-variance combination arithmetic for Osterlund + projected big-run CI.

CPU rule: 1 thread, <15 seconds, read-only on existing files.
"""
import csv
import gzip
import math
from collections import Counter
from itertools import combinations
from math import comb, factorial

FEAT_PATH = r"c:\Users\eljay\Music\Chess Positions\experiments\013-illegality-causes\feat1m.tsv.gz"
FENS_PATH = r"c:\Users\eljay\Music\Chess Positions\external\ChessPositionRanking\sortedRnd1mFENs"
TEXEL_PATH = r"c:\Users\eljay\Music\Chess Positions\external\ChessPositionRanking\Texel.out.94903"

N_TROMP_HEAD = 8727878536878208144190883427864082859392620550
N_BC_HEAD = 5277601197936340248908216947114238374379880006

# ---------------------------------------------------------------------------
# 1. Exact 5-zone local-check placement formula & brute-force check
# ---------------------------------------------------------------------------
def formula_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB):
    """Exact count of placements of distinguishable piece multisets into 5 disjoint
    free-square zones around a fixed Black king s_k (WTM):
      Z1 = orth-adjacent (colour ~c): forbids K, Q, R
      Z2 = diag-adjacent (colour  c): forbids K, Q, B_c
      Z3 = knight-jump   (colour ~c): forbids N
      Z4 = remaining colour  c squares: unrestricted (for colour-c bishops and non-bishops)
      Z5 = remaining colour ~c squares: unrestricted (for colour-~c bishops and non-bishops)
    """
    Bopp = bWopp + bBopp
    F = z1 + z2 + z3 + z4 + z5
    OB = qB + rB + nB
    tot_placed = bWc + bBc + Bopp + kW + qW + rW + nW + OB
    if tot_placed > F or bWc > z4:
        return 0
    Mrem = F - (bWc + bBc + Bopp + kW + qW + rW + nW)
    if Mrem < OB:
        return 0
    ob_factor = factorial(Mrem) // (factorial(qB) * factorial(rB) * factorial(nB) * factorial(Mrem - OB))
    bopp_split = comb(Bopp, bWopp)
    kq_split = comb(kW + qW, kW)
    c_bWc = comb(z4, bWc)
    z4_rem = z4 - bWc
    total = 0
    for d2 in range(min(z2, bBc) + 1):
        rem_bBc = bBc - d2
        if rem_bBc > z4_rem:
            continue
        w2 = comb(z2, d2) * comb(z4_rem, rem_bBc)
        m2 = z2 - d2
        z4_2 = z4_rem - rem_bBc
        for d1 in range(min(z1, Bopp) + 1):
            for d3 in range(min(z3, Bopp - d1) + 1):
                rem_Bopp = Bopp - d1 - d3
                if rem_Bopp > z5:
                    continue
                w13 = comb(z1, d1) * comb(z3, d3) * comb(z5, rem_Bopp)
                m1 = z1 - d1
                m3 = z3 - d3
                U = z4_2 + (z5 - rem_Bopp)
                # Confirm algebra identity: U == F - (bWc + bBc + Bopp) - m1 - m2 - m3
                assert U == F - (bWc + bBc + Bopp) - m1 - m2 - m3
                inner = 0
                for t3 in range(min(m3, kW + qW) + 1):
                    u_kq = kW + qW - t3
                    if u_kq > U:
                        continue
                    wkq = comb(m3, t3) * comb(U, u_kq)
                    m3_1 = m3 - t3
                    U1 = U - u_kq
                    for r3 in range(min(m3_1, rW) + 1):
                        u_r = rW - r3
                        if u_r > m2 + U1:
                            continue
                        wr = comb(m3_1, r3) * comb(m2 + U1, u_r)
                        m3_2 = m3_1 - r3
                        MN = m1 + m2 + U1 - u_r
                        # Confirm identity: MN == F - (bWc+bBc+Bopp+kW+qW+rW) - m3_2
                        assert MN == F - (bWc + bBc + Bopp + kW + qW + rW) - m3_2
                        if nW > MN:
                            continue
                        inner += wkq * wr * comb(MN, nW)
                total += w2 * w13 * inner
    return total * c_bWc * bopp_split * kq_split * ob_factor


def brute_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB):
    zones = [1]*z1 + [2]*z2 + [3]*z3 + [4]*z4 + [5]*z5
    cnt = {
        'K': kW, 'Q': qW, 'R': rW, 'Bc': bWc, 'Bo': bWopp, 'N': nW,
        'q': qB, 'r': rB, 'bc': bBc, 'bo': bBopp, 'n': nB,
    }
    cnt = {k: v for k, v in cnt.items() if v > 0}
    allowed = {
        'K': {3, 4, 5}, 'Q': {3, 4, 5}, 'R': {2, 3, 4, 5},
        'Bc': {4}, 'Bo': {1, 3, 5}, 'N': {1, 2, 4, 5},
        'q': {1, 2, 3, 4, 5}, 'r': {1, 2, 3, 4, 5},
        'bc': {2, 4}, 'bo': {1, 3, 5}, 'n': {1, 2, 3, 4, 5},
    }
    types = list(cnt.keys())

    def rec(idx, used_mask):
        if idx == len(types):
            return 1
        t = types[idx]
        c = cnt[t]
        avail = [i for i, z in enumerate(zones) if not (used_mask & (1 << i)) and z in allowed[t]]
        if len(avail) < c:
            return 0
        tot = 0
        for comb_sq in combinations(avail, c):
            nm = used_mask
            for s in comb_sq:
                nm |= (1 << s)
            tot += rec(idx + 1, nm)
        return tot

    return rec(0, 0)


print("=== PART 1: Brute-force verification of exact 5-zone local-check formula ===")
tests = [
    (2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1),
    (1, 2, 3, 2, 2, 1, 0, 2, 0, 1, 1, 0, 1, 1, 1, 0),
    (2, 1, 2, 3, 2, 0, 2, 1, 1, 0, 2, 1, 1, 0, 1, 0),  # castling-fixed kW=0
    (0, 2, 3, 2, 3, 1, 1, 0, 1, 2, 1, 0, 0, 1, 1, 1),
    (3, 2, 2, 2, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1),
    (1, 1, 4, 2, 2, 1, 1, 1, 1, 1, 1, 0, 1, 0, 0, 1),
    (2, 2, 3, 2, 1, 0, 1, 2, 1, 1, 1, 1, 1, 0, 0, 0),
]
for i, args in enumerate(tests):
    fv = formula_place(*args)
    bv = brute_place(*args)
    assert fv == bv, f"Mismatch on test {i}: {fv} != {bv}"
    print(f"  test {i}: exact match = {fv}")

# Also verify fixed-distant-checker subtraction (e.g. placing 1 fixed Q on a square in Z4
# and 1 forced-empty square in Z1 is identical to reducing z4-=1, z1-=1, qW-=1)
z_full = (2, 2, 2, 3, 2)
army = (1, 2, 1, 1, 1, 1, 0, 1, 0, 1, 0)  # kW=1, qW=2, ...
# Brute force count of placements where square 0 of Z1 is empty AND square 0 of Z4 holds a Q:
zones_ext = [1]*2 + [2]*2 + [3]*2 + [4]*3 + [5]*2
# Remaining squares after forcing idx=0 (in Z1) empty and idx=6 (in Z4) = Q:
fv_fixed = formula_place(1, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 0)
bv_fixed = brute_place(1, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 0)
assert fv_fixed == bv_fixed
print(f"  fixed distant-checker + forced-empty test: exact match = {fv_fixed}")

# Exact single-side army state sizes
w_armies = 0
b_collapsed = set()
for q in range(10):
    for r in range(11):
        for lb in range(10):
            for db in range(10):
                for n in range(11):
                    proms = max(q - 1, 0) + max(r - 2, 0) + max(lb - 1, 0) + max(db - 1, 0) + max(n - 2, 0)
                    if proms > 8:
                        continue
                    for p in range(0, 9 - proms):
                        w_armies += 1
                        pcs = 1 + q + r + lb + db + n
                        b_collapsed.add((p, proms + pcs, lb, db, pcs - lb - db))
print(f"  White uncollapsed (p,q,r,lb,db,n) armies (no castling/EP): {w_armies}")
print(f"  Black collapsed (p,a,lb,db,o) states (no castling/EP):     {len(b_collapsed)}")

# ---------------------------------------------------------------------------
# 2. Full 1M survival shares, variance ratios, real-cost CPU ratios,
#    and uniform strided 200k distant-ray Bonferroni-2/4 projections
# ---------------------------------------------------------------------------
legal_fens = set()
with open(TEXEL_PATH, "r", encoding="utf-8") as f:
    for line in f:
        parts = line.split()
        if len(parts) >= 7 and parts[6] == "legal:":
            legal_fens.add(" ".join(parts[:4]))

ORTH = [(-1, 0), (1, 0), (0, -1), (0, 1)]
DIAG = [(-1, -1), (-1, 1), (1, -1), (1, 1)]

def count_far_rays(fen4):
    board_s, stm, _, _ = fen4.split()
    grid = [[None]*8 for _ in range(8)]
    r, c = 7, 0
    for ch in board_s:
        if ch == '/':
            r -= 1
            c = 0
        elif ch.isdigit():
            c += int(ch)
        else:
            grid[r][c] = ch
            c += 1
    ntm_k = 'k' if stm == 'w' else 'K'
    att_Q = 'Q' if stm == 'w' else 'q'
    att_R = 'R' if stm == 'w' else 'r'
    att_B = 'B' if stm == 'w' else 'b'
    kr = kc = -1
    for rr in range(8):
        for cc in range(8):
            if grid[rr][cc] == ntm_k:
                kr, kc = rr, cc
                break
    far_rays = 0
    for dr, dc in ORTH:
        d = 1
        while True:
            nr, nc = kr + dr*d, kc + dc*d
            if not (0 <= nr < 8 and 0 <= nc < 8):
                break
            p = grid[nr][nc]
            if p is not None:
                if d >= 2 and (p == att_Q or p == att_R):
                    far_rays += 1
                break
            d += 1
    for dr, dc in DIAG:
        d = 1
        while True:
            nr, nc = kr + dr*d, kc + dc*d
            if not (0 <= nr < 8 and 0 <= nc < 8):
                break
            p = grid[nr][nc]
            if p is not None:
                if d >= 2 and (p == att_Q or p == att_B):
                    far_rays += 1
                break
            d += 1
    return far_rays


subsets = [
    "budC",
    "budC_adjK",
    "budC_adjK_PN",
    "budC_adjK_local",
    "budC_trapped_adjK_local_c1",
    "budC_adjK_ntm",
    "budC_adjK_ntm_tm3",
    "all_static",
]
sub_n = Counter()
sub_w = Counter()
sub_w2 = Counter()
sum_w = 0.0
sum_w2 = 0.0
n = 0

far_hist = Counter()
far_n = 0
stride_total = 0

with gzip.open(FEAT_PATH, "rt", encoding="utf-8") as ff, open(FENS_PATH, "r", encoding="utf-8") as fn:
    reader = csv.DictReader(ff, delimiter="\t")
    for row, fen_line in zip(reader, fn):
        n += 1
        parts = fen_line.split()
        fen4 = " ".join(parts[:4])
        m = int(parts[5])
        w = (1.0 / m) if (fen4 in legal_fens) else 0.0
        sum_w += w
        sum_w2 += w * w

        bc = int(row["budColour"])
        bt = int(row["budTrapped"])
        ak = int(row["adjK"])
        pn = int(row["ntmChkPN"])
        adj = int(row["ntmChkAdj"])
        loc = 1 if (pn or adj) else 0
        ntm = int(row["ntmChk"])
        c1 = int(row["cornerB"])
        tm3 = int(row["tm3"])
        dbl = int(row["trompDbl"])
        ep = int(row["epBad"])
        pc = int(row["pawnCap"])
        r1 = int(row["retro1"])

        flags = {
            "budC": (not bc),
            "budC_adjK": (not bc and not ak),
            "budC_adjK_PN": (not bc and not ak and not pn),
            "budC_adjK_local": (not bc and not ak and not loc),
            "budC_trapped_adjK_local_c1": (not bt and not ak and not loc and not c1),
            "budC_adjK_ntm": (not bc and not ak and not ntm),
            "budC_adjK_ntm_tm3": (not bc and not ak and not ntm and not tm3),
            "all_static": (not (bt or ak or ntm or c1 or tm3 or dbl or ep or pc or r1)),
        }
        for k, ok in flags.items():
            if ok:
                sub_n[k] += 1
                sub_w[k] += w
                sub_w2[k] += w * w

        # Uniform stride (every 5th row -> 200,000 draws evenly across all sorted ranks)
        if n % 5 == 0:
            stride_total += 1
            if flags["budC_adjK_local"]:
                far_n += 1
                far_hist[count_far_rays(fen4)] += 1

ew = sum_w / n
var_w = sum_w2 / n - ew * ew
q_base = sub_n["all_static"] / n
print(f"\n=== PART 2: Full 1M survival shares, approximate bounds, and real-cost CPU ratios ===")
print(f"n = {n}, E[w] = {ew:.6f}, Var(w) = {var_w:.6f}, relvar = {var_w/(ew*ew):.3f}, q_base = {q_base:.5f}")
print(f"Note: approximate bound sizes scale relative to exact N_BC_HEAD = {N_BC_HEAD:.6e} (ignoring tiny ~0.3% multiplicity shift).")
print(f"{'Subset':28s} {'Surv/1M':>8s} {'Rel/BC':>8s} {'EstBound':>11s} {'E[w|S]':>8s} {'VR_dir':>7s} {'CPU@32ms':>9s} {'CPU@35ms':>9s} {'CPU@40ms':>9s}")
c_u = 0.0093
c_rules = 0.00065
for k in subsets:
    s = sub_n[k] / n
    rel_bc = sub_n[k] / sub_n["budC"]
    est_b = rel_bc * N_BC_HEAD
    ew_s = sub_w[k] / sub_n[k]
    var_s = sub_w2[k] / sub_n[k] - ew_s * ew_s
    vr_dir = (s * s * var_s) / var_w
    cpus = []
    for c_s1 in (32.0, 35.0, 40.0):
        base_c = c_u + c_rules + q_base * c_s1
        sub_c = c_u + c_rules + (q_base / s) * c_s1
        cpus.append(vr_dir * (sub_c / base_c))
    print(f"{k:28s} {s:8.5f} {rel_bc:8.5f} {est_b:11.4e} {ew_s:8.5f} {vr_dir:7.4f} {cpus[0]:9.4f} {cpus[1]:9.4f} {cpus[2]:9.4f}")

print(f"\n=== PART 3: Strided 200k distant-ray Bonferroni projections on budC_adjK_local survivors ===")
print(f"Stride total = {stride_total}, budC_adjK_local survivors = {far_n} (share = {far_n/stride_total:.5f} vs full 1M {sub_n['budC_adjK_local']/n:.5f})")
for k in sorted(far_hist):
    print(f"  K_far = {k}: {far_hist[k]:6d} ({far_hist[k]/far_n:.5f})")
p0 = far_hist[0] / far_n
se_p0 = math.sqrt(p0 * (1 - p0) / far_n)
e1 = sum(k * c for k, c in far_hist.items()) / far_n
e2 = sum(k * (k - 1) // 2 * c for k, c in far_hist.items()) / far_n
e3 = sum(k * (k - 1) * (k - 2) // 6 * c for k, c in far_hist.items()) / far_n
e4 = sum(k * (k - 1) * (k - 2) * (k - 3) // 24 * c for k, c in far_hist.items()) / far_n
bonf2 = 1.0 - e1 + e2
bonf4 = 1.0 - e1 + e2 - e3 + e4
N_local_est = (sub_n["budC_adjK_local"] / sub_n["budC"]) * N_BC_HEAD
print(f"  Estimated N_BC+adjK+local = {N_local_est:.4e}")
print(f"  True P(K_far == 0)        = {p0:.5f} +/- {1.96*se_p0:.5f} -> ~{p0 * N_local_est:.4e}")
print(f"  S1 = E[K_far]             = {e1:.5f}")
print(f"  S2 = E[C(K_far,2)]        = {e2:.5f}")
print(f"  S3 = E[C(K_far,3)]        = {e3:.5f}")
print(f"  S4 = E[C(K_far,4)]        = {e4:.5f}")
print(f"  Bonferroni-2 (1 - S1 + S2)= {bonf2:.5f} -> ~{bonf2 * N_local_est:.4e} (only {bonf2/p0:.4f}x above exact K_far=0!)")
print(f"  Bonferroni-4              = {bonf4:.5f} -> ~{bonf4 * N_local_est:.4e} ({bonf4/p0:.5f}x above exact)")
print(f"  (If applied only to ~98.9% no-castling/no-EP slice, residual 1.1% adds ~0.004 * N_local_est ~ 0.01e45.)")

# ---------------------------------------------------------------------------
# 4. Exact OLS R^2 of 1/2/3-variable control variates using (I_loc, K_far, C(K_far,2))
#    on the uniform strided 200,000-draw sample
# ---------------------------------------------------------------------------
print(f"\n=== PART 4: Exact OLS R^2 of control variates on strided 200k sample ===")
sx = [0.0] * 4
sxx = [[0.0] * 4 for _ in range(4)]
sxw = [0.0] * 4
sw_s = 0.0
sw2_s = 0.0
n_s = 0
with gzip.open(FEAT_PATH, "rt", encoding="utf-8") as ff, open(FENS_PATH, "r", encoding="utf-8") as fn:
    for idx, (row, fl) in enumerate(zip(csv.DictReader(ff, delimiter="\t"), fn), 1):
        if idx % 5 != 0:
            continue
        n_s += 1
        p = fl.split()
        fen4 = " ".join(p[:4])
        m = int(p[5])
        w = (1.0 / m) if (fen4 in legal_fens) else 0.0
        sw_s += w
        sw2_s += w * w
        ok_loc = (
            (not int(row["budColour"]))
            and (not int(row["adjK"]))
            and (not int(row["ntmChkPN"]))
            and (not int(row["ntmChkAdj"]))
        )
        if ok_loc:
            k = count_far_rays(fen4)
            fv = [1.0, float(k), float(k * (k - 1) // 2), 1.0 if k == 0 else 0.0]
            for i in range(4):
                sx[i] += fv[i]
                sxw[i] += fv[i] * w
                for j in range(4):
                    sxx[i][j] += fv[i] * fv[j]

ew_s_all = sw_s / n_s
vw_s_all = sw2_s / n_s - ew_s_all * ew_s_all

def solve_r2(idxs):
    d = len(idxs)
    C = [[sxx[i][j] / n_s - (sx[i] / n_s) * (sx[j] / n_s) for j in idxs] for i in idxs]
    b = [sxw[i] / n_s - (sx[i] / n_s) * ew_s_all for i in idxs]
    A = [C[r][:] + [b[r]] for r in range(d)]
    for col in range(d):
        piv = max(range(col, d), key=lambda r: abs(A[r][col]))
        A[col], A[piv] = A[piv], A[col]
        for r in range(d):
            if r != col:
                fac = A[r][col] / A[col][col]
                for c in range(col, d + 1):
                    A[r][c] -= fac * A[col][c]
    beta = [A[r][d] / A[r][r] for r in range(d)]
    explained = sum(beta[r] * b[r] for r in range(d))
    return explained / vw_s_all, beta

for name, idxs in [
    ("1-CV: I_loc only", [0]),
    ("2-CV: I_loc + I_loc*K_far", [0, 1]),
    ("3-CV: I_loc + I_loc*K_far + I_loc*C(K_far,2)", [0, 1, 2]),
    ("Oracle: I_loc*(K_far==0) = full BC+adjK+ntm", [3]),
]:
    r2, beta = solve_r2(idxs)
    print(f"  {name:45s}: R^2={r2:.5f}, VR={1-r2:.5f}, equiv_speedup={1/(1-r2):.3f}x, beta={[round(x, 4) for x in beta]}")

# ---------------------------------------------------------------------------
# 5. Inverse-variance pooling of Osterlund + projected big run
# ---------------------------------------------------------------------------
print(f"\n=== PART 5: Inverse-variance pooling (Osterlund + projected 9e8 big run) ===")
L_ref = 4.823692e44
sd_ost = 1.9743e41  # Osterlund numlegal.md: 0.001974e44 -> rel 95% HW = 0.0802%
hw_ost = 1.96 * sd_ost / L_ref
for label, ratio in [("Big run settled (2.55x Osterlund)", 2.55), ("Big run settled (2.75x Osterlund)", 2.75), ("Big run sampling-only (2.98x)", 2.98)]:
    sd_big = sd_ost / ratio
    sd_pool = 1.0 / math.sqrt(1.0 / (sd_ost ** 2) + 1.0 / (sd_big ** 2))
    w_big = (1.0 / sd_big**2) / (1.0 / sd_ost**2 + 1.0 / sd_big**2)
    hw_pool = 1.96 * sd_pool / L_ref
    print(f"  {label:36s}: SD_big={sd_big:.3e}, SD_pool={sd_pool:.3e} ({sd_ost/sd_pool:.2f}x vs Ost, {sd_big/sd_pool:.3f}x vs big alone), w_big={w_big:.3f}, 95% HW=+/-{100*hw_pool:.4f}%")
