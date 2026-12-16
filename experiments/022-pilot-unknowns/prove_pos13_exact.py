"""Session 5, experiment 022: Exact, 100%-sound exhaustive check of ALL possible pawn-file histories for Position #13.

FEN #13: 4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1

No heuristic assumptions! Every constraint checked here is a 100% proven necessary condition of FIDE chess:
1. Material & promotion bounds:
   - White: 15 men => c_B = 1 capture by Black; W >= 3, wp = 4 => (W, q_w) in {(3,1), (4,0)}.
   - Black: 13 men => c_W = 3 captures by White; B >= 2 (1 Q + 1 light B), bp = 5 => (B, q_b) in {(2,1), (3,0)}.
   - At least one Black promotion MUST happen on a light square (b1, d1, f1, h1), unless a promoted
     piece is captured? No: Black has 2 light bishops (Bg8, Bh3) and only 1 original light bishop (Bc8),
     so AT LEAST ONE Black pawn must promote on a light square (files b=1, d=3, f=5, h=7).
2. Exact pawn file-path enumeration:
   - Each of the 8 White pawns starts on file f0 in 0..7, makes k >= 0 captures moving +-1 file per capture,
     with sum(k_W) <= 3.
   - Each of the 8 Black pawns starts on file f0 in 0..7, makes k >= 0 captures moving +-1 file per capture,
     with sum(k_B) <= 1.
   - Stationary rank-2 White pawn g2 MUST be original g2 with k=0.
   - Stationary rank-7 Black pawns a7, d7 MUST be original a7, d7 with k=0.
   - No Black pawn can promote on g1 (blocked by unmoved Pg2 forever!).
   - No White pawn can promote on a8 or d8 (blocked by unmoved pa7, pd7 forever!).
   - Also check rank feasibility for goal squares: |f_end - f_start| <= (r_end - 2) for W, (7 - r_end) for B,
     and total steps k <= (r_end - 2) for W, (7 - r_end) for B, with k == |f_end - f_start| (mod 2).
3. Exact capture-matching budget (100% sound):
   - Let K_W = sum of White pawn captures (<= 3). Each captured Black pawn (q_b in {0,1}) is EITHER
     captured by one of the K_W White pawn captures (in which case that White pawn's capture target file
     MUST equal a file visited by the captured Black pawn — note that for en passant, the White pawn ALSO
     lands on the captured Black pawn's file!) OR captured by a White non-pawn piece (adding +1 to White
     captures beyond K_W).
     Therefore:
       * If q_b == 1 and K_W == 3: the captured Black pawn's visited files MUST intersect the set of
         target files of the 3 White pawn captures!
       * More precisely, for every capture step (f_prev -> f_next) of a White pawn, its victim is on f_next.
   - Symmetrically for Black (c_B = 1):
       * If q_w == 1 and K_B == 1: the captured White pawn's visited files MUST include the target file
         f_next of Black's sole pawn capture!
4. Non-passing on uncaptured stay-on-file pairs:
   - If White pawn w starts on file f with k_w = 0 and is NOT captured (target rank r_w, 8 for prom),
     and Black pawn b starts on file f with k_b = 0 and is NOT captured (target rank r_b, 1 for prom),
     then r_w < r_b!
   - Also if White pawn w has k_w = 0, ends on file f at rank r_w, and Black pawn b captures ONTO file f
     and ends at rank r_b (k_b = 1): check no impossibility (we only enforce the 100%-certain same-file
     stay-on-file check + exact bh3 check below!).
5. Exact bh3 / Pg2 / pg4 temporal ordering (100% sound):
   - Pg2 occupies g2 for all plies 0..T.
   - bh3 enters h3 for the last time via g4 at t_B < t_g4 (when pg4 lands on g4).
   - After t_B, h3 is occupied by bh3 forever, so NO pawn can occupy or pass through h3 after t_B.
   - If a Black pawn promotes on h1 (file 7) AND its path NEVER visits g3 (in particular, if it starts
     on h7 with k=0), it MUST pass h3 at t_h3 < t_B < t_g4.
   - Wait: can original h7 with k=0 promote on h1 while original h2 (which starts on h2, below h3)
     becomes Pg5 via path [7, 6] (k=1) AND original g7 becomes pg4 via path [6] (k=0)?
     NO! Because h2 leaves h-file in one move (h->g), so t_h2_lands_g = t_h2_leaves_h < t_h3 < t_B < t_g4.
     At t_h2_lands_g, h2 lands on (g, r) with r <= 5 (since h2 ends at (g, 5) with no more captures).
     Since g7 stays on g-file and ends at (g, 4) below (g, 5), g7 cannot pass below h2 on the g-file,
     so g7 must ALREADY be at rank <= 4 (i.e. on g4!) BEFORE h2 lands on (g, r): t_g4 < t_h2_lands_g.
     Cycle: t_g4 < t_h2_lands_g < t_h3 < t_B < t_g4. Contradiction!
"""
import itertools

FILES = "abcdefgh"
W_GOALS = [(0, 4), (5, 5), (6, 5)]  # excluding g2=(6,2) which is forced to f0=6, path=[6]
B_GOALS = [(4, 3), (5, 6), (6, 4)]  # excluding a7=(0,7), d7=(3,7) forced to k=0

def gen_paths(f0, k):
    """All sequences of files [f0, f1, ..., fk] with |f_{i+1}-f_i|=1 and 0<=f_i<=7."""
    if k == 0:
        return [(f0,)]
    out = []
    for p in gen_paths(f0, k - 1):
        last = p[-1]
        if last > 0:
            out.append(p + (last - 1,))
        if last < 7:
            out.append(p + (last + 1,))
    return out


def main():
    # Step 1: enumerate ALL valid Black pawn path-assignments (K_B <= 1, tiny!)
    # Black pawns: f0 in 0..7. f0=0 -> ('goal',(0,7),(0,)); f0=3 -> ('goal',(3,7),(3,)).
    # Remaining 6 Black pawns: 1,2,4,5,6,7.
    b_configs = []
    b_rem_files = [1, 2, 4, 5, 6, 7]
    for q_b in (0, 1):
        B = 3 - q_b
        # Choose which 1 pawn (or none) makes k=1 capture
        for cap_pawn in [None] + b_rem_files:
            # Generate possible file-paths for each of the 6 pawns
            per_pawn_paths = {}
            for f0 in b_rem_files:
                per_pawn_paths[f0] = gen_paths(f0, 1 if f0 == cap_pawn else 0)
            for path_tuple in itertools.product(*(per_pawn_paths[f0] for f0 in b_rem_files)):
                b_paths = {0: (0,), 3: (3,)}
                for f0, pt in zip(b_rem_files, path_tuple):
                    b_paths[f0] = pt
                K_B = 0 if cap_pawn is None else 1
                # Assign 3 of b_rem_files to B_GOALS (matching final file and rank feasibility)
                for bg in itertools.permutations(b_rem_files, 3):
                    ok = True
                    for f0, (gf, gr) in zip(bg, B_GOALS):
                        pt = b_paths[f0]
                        k = len(pt) - 1
                        if pt[-1] != gf or k > 7 - gr:
                            ok = False
                            break
                    if not ok:
                        continue
                    left = [f0 for f0 in b_rem_files if f0 not in bg]  # 3 pawns: B promote, q_b captured
                    for b_cap_set in itertools.combinations(left, q_b):
                        b_proms = [f0 for f0 in left if f0 not in b_cap_set]
                        # Check promotion file legality:
                        # A Black pawn staying on g-file (path==(6,)) cannot pass unmoved Pg2 to reach g1!
                        # (Capturing f2xg1 or h2xg1 IS allowed if len(path)>=2!)
                        if any(b_paths[f0] == (6,) for f0 in b_proms):
                            continue
                        # At least one Black promotion on a light square (b1=1, d1=3, f1=5, h1=7)
                        if not any(b_paths[f0][-1] in (1, 3, 5, 7) for f0 in b_proms):
                            continue
                        b_fates = {0: ('goal', 0, 7), 3: ('goal', 3, 7)}
                        for f0, (gf, gr) in zip(bg, B_GOALS):
                            b_fates[f0] = ('goal', gf, gr)
                        for f0 in b_proms:
                            b_fates[f0] = ('prom', b_paths[f0][-1], 1)
                        for f0 in b_cap_set:
                            b_fates[f0] = ('cap',)
                        b_configs.append((q_b, K_B, b_paths, b_fates, b_cap_set))

    print(f"Valid Black pawn-path configs (K_B <= 1): {len(b_configs)}")

    # Step 2: enumerate ALL valid White pawn path-assignments (K_W <= 3)
    # White pawns: f0=6 -> ('goal', 6, 2), path=(6,). Remaining 7 pawns: 0,1,2,3,4,5,7.
    w_rem_files = [0, 1, 2, 3, 4, 5, 7]
    w_configs = []
    # Distribute K_W in 0..3 captures across the 7 pawns
    def k_tuples(n_vars, max_sum):
        if n_vars == 1:
            for v in range(max_sum + 1):
                yield (v,)
            return
        for v in range(max_sum + 1):
            for rest in k_tuples(n_vars - 1, max_sum - v):
                yield (v,) + rest

    for ks in k_tuples(7, 3):
        K_W = sum(ks)
        per_pawn_paths = [gen_paths(f0, k) for f0, k in zip(w_rem_files, ks)]
        for path_tuple in itertools.product(*per_pawn_paths):
            w_paths = {6: (6,)}
            for f0, pt in zip(w_rem_files, path_tuple):
                w_paths[f0] = pt
            # Assign 3 of w_rem_files to W_GOALS: (0,4), (5,5), (6,5)
            # Filter early by final file matching gf!
            cand0 = [f0 for f0 in w_rem_files if w_paths[f0][-1] == 0 and len(w_paths[f0]) - 1 <= 2]
            cand5 = [f0 for f0 in w_rem_files if w_paths[f0][-1] == 5 and len(w_paths[f0]) - 1 <= 3]
            cand6 = [f0 for f0 in w_rem_files if w_paths[f0][-1] == 6 and len(w_paths[f0]) - 1 <= 3]
            if not cand0 or not cand5 or not cand6:
                continue
            for f_a4 in cand0:
                for f_f5 in cand5:
                    if f_f5 == f_a4: continue
                    for f_g5 in cand6:
                        if f_g5 == f_a4 or f_g5 == f_f5: continue
                        left = [f0 for f0 in w_rem_files if f0 not in (f_a4, f_f5, f_g5)]
                        for q_w in (0, 1):
                            for w_cap_set in itertools.combinations(left, q_w):
                                w_proms = [f0 for f0 in left if f0 not in w_cap_set]
                                # A White pawn staying on a-file (0,) or d-file (3,) cannot pass unmoved pa7/pd7!
                                # (Capturing b7xa8, c7xd8, e7xd8 IS allowed if len(path)>=2!)
                                if any(w_paths[f0] in ((0,), (3,)) for f0 in w_proms):
                                    continue
                                w_fates = {6: ('goal', 6, 2), f_a4: ('goal', 0, 4), f_f5: ('goal', 5, 5), f_g5: ('goal', 6, 5)}
                                for f0 in w_proms:
                                    w_fates[f0] = ('prom', w_paths[f0][-1], 8)
                                for f0 in w_cap_set:
                                    w_fates[f0] = ('cap',)
                                w_configs.append((q_w, K_W, w_paths, w_fates, w_cap_set))

    print(f"Valid White pawn-path configs (K_W <= 3): {len(w_configs)}")

    # Step 3: Pair (w_config, b_config) and check ALL 100%-sound constraints!
    # Pre-index w_configs and b_configs by their stay-on-file mask to make pairing fast!
    # Actually let's check sizes first and filter cleanly.
    survivors_no_bh3 = []
    survivors_with_bh3 = []

    for (q_b, K_B, b_paths, b_fates, b_cap_set) in b_configs:
        # Target file of Black's pawn capture (if K_B == 1)
        b_cap_targets = set()
        for f0, pt in b_paths.items():
            for i in range(1, len(pt)):
                b_cap_targets.add(pt[i])
        # Files visited by captured Black pawn (if q_b == 1)
        b_victim_files = set(b_paths[b_cap_set[0]]) if q_b == 1 else set()
        # Stay-on-file uncaptured Black pawns: map f -> target_rank
        b_stay = {}
        for f in range(8):
            if len(b_paths[f]) == 1 and b_fates[f][0] != 'cap':
                b_stay[f] = b_fates[f][2]

        for (q_w, K_W, w_paths, w_fates, w_cap_set) in w_configs:
            # Constraint 3a: Black capture budget (c_B = 1)
            # If q_w == 1 and K_B == 1: Black's sole capture must be BOTH the pawn capture AND the capture of w_cap_set[0]!
            if q_w == 1 and K_B == 1:
                w_victim_files = set(w_paths[w_cap_set[0]])
                if not (b_cap_targets & w_victim_files):
                    continue
                # Also: a pawn on file f_prev capturing onto f_next captures a pawn on f_next.
                # Could the captured White pawn only visit f_next if it ALSO stayed on rank <= 6 (can't be captured on rank 7? No, Black pawn can capture on rank 6..2; White pawn starts on rank 2..7; fine).

            # Constraint 3b: White capture budget (c_W = 3)
            # If q_b == 1 and K_W == 3: one of White's 3 pawn captures must capture b_cap_set[0]!
            if q_b == 1 and K_W == 3:
                w_cap_targets = set()
                for f0, pt in w_paths.items():
                    for i in range(1, len(pt)):
                        w_cap_targets.add(pt[i])
                if not (w_cap_targets & b_victim_files):
                    continue

            # Constraint 4: Stay-on-file non-passing (100% sound)
            conflict = False
            for f, rb in b_stay.items():
                if len(w_paths[f]) == 1 and w_fates[f][0] != 'cap':
                    rw = w_fates[f][2]
                    if rw >= rb:
                        conflict = True
                        break
            if conflict:
                continue

            # Constraint 4b: Also check if White pawn stays on file f (k=0) and ends at goal/prom,
            # AND some Black pawn ALSO ends on file f (even if k=1)? No, that could cross before/after capture.
            # Wait: what if White pawn promotes on file f (ending at 8) and Black pawn stays on f at rank 7 (a7, d7)? Already excluded!
            # What if Black pawn promotes on file f (ending at 1) and White pawn stays on f at rank 2 (g2)? Already excluded!

            # Constraint 4c: Check Lemma 1 directly? Already implied by K_W<=3, K_B<=1, stay-on-file!
            # Wait: check if a pawn that captured ONTO file f collides with a stationary pawn that NEVER left f?
            # Actually, check ALL collisions of a pawn ending on f (k=0) vs another pawn starting on f (k=0): already checked above!

            # Record survivor BEFORE bh3 constraint:
            survivors_no_bh3.append((q_w, q_b, K_W, K_B, w_paths, w_fates, b_paths, b_fates))

            # Constraint 5: 100%-sound bh3 / Pg2 / pg4 temporal constraint!
            # If original h7 promotes with path (7,) (on h1) OR path (7, 6) (via h2xg1=X),
            # wait: if path is (7, 6), could h7 capture on g6/g5/g4? Then it is on g-file ABOVE g2 and can NEVER reach g1!
            # So to promote on g1 via path (7, 6), h7 MUST stay on h-file down to h2 and play h2xg1=X,
            # which STILL requires h7 to pass h3 at t_h3 < t_B < t_g4!
            # Therefore in BOTH b_paths[7] == (7,) and (b_paths[7] == (7, 6) and b_fates[7][0] == 'prom'),
            # h7 MUST pass h3 at t_h3 < t_B < t_g4, forcing h2 to vacate h-file at t_h2 < t_h3 < t_B < t_g4!
            bh3_bad = False
            if b_fates[7][0] == 'prom' and b_paths[7] in ((7,), (7, 6)):
                if w_paths[7] == (7, 6) and w_fates[7] == ('goal', 6, 5) and b_paths[6] == (6,) and b_fates[6] == ('goal', 6, 4):
                    bh3_bad = True
            if not bh3_bad:
                survivors_with_bh3.append((q_w, q_b, K_W, K_B, w_paths, w_fates, b_paths, b_fates))

    print(f"\nExact survivors WITHOUT bh3: {len(survivors_no_bh3)}")
    print(f"Exact survivors WITH    bh3: {len(survivors_with_bh3)}")
    for idx, s in enumerate(survivors_with_bh3[:25]):
        q_w, q_b, K_W, K_B, wp, wf, bp, bf = s
        print(f"\n  WITH-BH3 SURVIVOR #{idx+1}: q_w={q_w} q_b={q_b} K_W={K_W} K_B={K_B}")
        print("    W:", {FILES[f]: (''.join(FILES[x] for x in wp[f]), wf[f]) for f in range(8)})
        print("    B:", {FILES[f]: (''.join(FILES[x] for x in bp[f]), bf[f]) for f in range(8)})
    if not survivors_with_bh3:
        print("\n--- All WITHOUT-bh3 survivors (every single one killed by bh3 temporal cycle!) ---")
        for idx, s in enumerate(survivors_no_bh3):
            q_w, q_b, K_W, K_B, wp, wf, bp, bf = s
            print(f"  no-bh3 #{idx+1:2d}: q_w={q_w} q_b={q_b} K_W={K_W} K_B={K_B} "
                  f"W_caps={[FILES[f]+'->'+''.join(FILES[x] for x in wp[f][1:])+'('+wf[f][0]+')' for f in range(8) if len(wp[f])>1]} "
                  f"W_cap={[FILES[f] for f in range(8) if wf[f][0]=='cap']} "
                  f"B_caps={[FILES[f]+'->'+''.join(FILES[x] for x in bp[f][1:])+'('+bf[f][0]+')' for f in range(8) if len(bp[f])>1]} "
                  f"B_cap={[FILES[f] for f in range(8) if bf[f][0]=='cap']} "
                  f"h7={bf[7]} h2={wf[7]} g7={bf[6]}")


if __name__ == "__main__":
    main()
