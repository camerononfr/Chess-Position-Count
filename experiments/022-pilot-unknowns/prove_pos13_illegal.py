"""Session 5, experiment 022: Exhaustive pawn-trajectory + bh3 temporal-ordering check for Position #13.

FEN #13: 4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1

We want to know WITH ZERO GAPS whether ANY legal game can reach Position #13.
Key facts from the board alone:
- White has 15 men: K, 3Q, 2R, 2B (Be4 light, Bd6 dark), 3N, 4P (a4, f5, g5, g2).
  => Missing White men = 1 => Black made EXACTLY c_B = 1 capture total.
  => Surviving promoted White pieces >= (3-1) + (3-2) = 3 => W >= 3.
  => Since wp = 4 and W + q_w = 4, and q_w <= c_B = 1:
     (W, q_w) in {(3, 1), (4, 0)}.
- Black has 13 men: k, 2q, 1r, 3b (Bg8 light, Bh3 light, Be7 dark), 1n, 5p (a7, d7, e3, f6, g4).
  => Missing Black men = 3 => White made EXACTLY c_W = 3 captures total.
  => Surviving promoted Black pieces >= (2-1) + (2-1 light B) = 2 => B >= 2.
  => Original Black missing non-pawns: at least 1 rook (r=1<2) and 1 knight (n=1<2) = 2 non-pawn pieces!
  => Wait: if Black promoted extra pieces that were later captured, total captured Black non-pawns is
     at least 2 + (B - 2) = B? Let's be exact:
     Total missing Black men = 3 = q_b + (captured Black non-pawns).
     On board Black has 7 non-king non-pawn pieces (2q, 1r, 3b, 1n).
     Initially Black had 7 non-king non-pawn pieces, gained B by promotion, lost cap_B_nonpawn:
     7 + B - cap_B_nonpawn = 7  =>  cap_B_nonpawn = B!
     WAIT A SECOND! That's an EXACT identity:
     cap_B_nonpawn = B, and cap_B_total = c_W = 3 = q_b + cap_B_nonpawn = q_b + B!
     (Which is just 8 - bp = 3 = B + q_b, ALREADY giving B + q_b = 3!)
     Wait: also cap_B_nonpawn >= 2 (since Black has only 1 rook and 1 knight, missing >=1 original R and >=1 original N),
     which ALREADY matches B >= 2!
     So (B, q_b) in {(2, 1), (3, 0)}.

Now look at the critical structural / temporal constraints:
1. Pg2 is on rank 2 => unmoved original White g2 pawn; occupies g2 on EVERY ply 0..T.
2. bh3 is a Black bishop on h3 (light square). Its only diagonal neighbours are g2 and g4.
   Since g2 is occupied on all plies 0..T, bh3 MUST enter h3 for the LAST time via g4 at some ply t_B.
   After t_B, h3 is occupied by bh3 until T, so NO pawn can ever enter or pass through h3 after t_B.
   Also at ply t_B, the final Black pawn pg4 is NOT on g4, so pg4 arrives on g4 at some ply t_g4 > t_B.
3. Now we exhaustively search ALL possible assignments of the 8 original White pawns (a2..h2) and
   8 original Black pawns (a7..h7) to their fates:
   - White fates: the 4 surviving pawns {a4, f5, g5, g2}, W promotions (on files 0..7), q_w captures.
   - Black fates: the 5 surviving pawns {a7, d7, e3, f6, g4}, B promotions (on files 0..7), q_b captures.
   Using exact minimum capture costs AND checking the opposing-file potential O_t >= 8 - c_t - q_t
   AND checking the exact temporal constraint on h7 / h2 / g7 / pg4 / Pg5 / bh3!
"""
import itertools

FILES = "abcdefgh"

# Goal pawns: (file_idx, rank_1based)
W_GOAL = [(0, 4), (5, 5), (6, 5), (6, 2)]  # a4, f5, g5, g2
B_GOAL = [(0, 7), (3, 7), (4, 3), (5, 6), (6, 4)]  # a7, d7, e3, f6, g4

# Note: White pawn starting at (f0, 2) reaching (f1, r1) needs |f1 - f0| <= r1 - 2 and min captures = |f1 - f0|.
# Black pawn starting at (f0, 7) reaching (f1, r1) needs |f1 - f0| <= 7 - r1 and min captures = |f1 - f0|.
# White pawn on rank 2 (g2) can ONLY come from g2 with 0 captures.
# Black pawns on rank 7 (a7, d7) can ONLY come from a7, d7 with 0 captures.

def min_cap_to_sq(is_white, f0, f1, r1):
    dr = (r1 - 2) if is_white else (7 - r1)
    df = abs(f1 - f0)
    if df > dr:
        return None
    return df

def check_all_assignments():
    # Enumerate ALL assignments of White's 8 pawns and Black's 8 pawns that respect:
    # - c_W_pawn_caps <= 3, c_B_pawn_caps <= 1
    # - exact fate counts (W, q_w) in {(3,1),(4,0)}, (B, q_b) in {(2,1),(3,0)}
    # - promotion files: for a pawn promoting on file fp, cost >= |fp - f0| (and <= 6 steps)
    # - Wait: to be 100% sound (NO false rejections!), we compute the MINIMUM possible captures
    #   needed by any legal game realizing that fate assignment!

    # First: White pawn g2 MUST be original g2 (rank 2).
    # Black pawns a7, d7 MUST be original a7, d7 (rank 7).
    # For each remaining pawn, its fate is one of:
    #   ('goal', sq_idx)   - reaches that goal square
    #   ('prom', prom_file) - promotes on prom_file (0..7)
    #   ('cap',)           - captured while a pawn

    # Wait: even simpler and stronger! Let's check for EVERY subset of:
    # - White pawn assignments to W_GOAL (g2 fixed to g2), plus which 1 (or 0) White pawn is captured (q_w),
    #   and the remaining W pawns promote.
    # - Black pawn assignments to B_GOAL (a7->a7, d7->d7 fixed), plus which 1 (or 0) Black pawn is captured (q_b),
    #   and the remaining B pawns promote.
    # For any candidate assignment (before even choosing promotion files), let's check:
    # 1. File-distance lower bound for surviving pawns.
    # 2. Blocking / crossing lower bound:
    #    Consider the set of NON-CAPTURING pawns (those that make 0 pawn captures and stay on their starting file).
    #    - Any uncaptured White pawn staying on file f that must reach rank r_w (r_w=8 for prom)
    #      and any uncaptured Black pawn staying on file f that must reach rank r_b (r_b=1 for prom)
    #      MUST satisfy r_w < r_b! (Because neither ever left file f and neither was captured!)
    #    - In particular, on any file f where BOTH original pawns f_W and f_B are uncaptured and have
    #      target ranks r_w >= r_b (e.g., either promotes, or White goes above Black as on g-file where g5 > g4),
    #      AT LEAST ONE of (f_W, f_B) MUST make >= 1 pawn capture!
    # 3. Temporal bh3 / g2 / g4 / h3 constraint:
    #    Can Black's h7 pawn promote on h1 WITHOUT making a capture?
    #    If original h7 stays on h-file and promotes on h1 (0 captures by h7), it MUST pass h3 at t_h3 < t_B < t_g4.
    #    Then original h2 MUST vacate the h-file BEFORE t_h3 < t_g4!
    #    Can h2 be the White pawn that ends on g5 (Pg5) via h4xg5 BEFORE t_g4?
    #    Wait: IF original g7 ends on g4 (with 0 captures by g7), then g7 stays on g-file and travels 7->6->5->4,
    #    so g7 MUST pass g5 at t_g5 < t_g4. If h2 landed on g5 BEFORE t_h3 < t_g4, wait: could g7 pass g5 BEFORE h4xg5,
    #    stopping on g4?! NO! If g7 was ALREADY on g4 before h4xg5, then t_g4 < t_h2 < t_h3 < t_B < t_g4 -> CYCLE!
    #    Wait: what if g7 passed g5 to g4 AFTER bh3 entered h3?!
    #    Let's check ALL 4 events' timestamps if:
    #      (i) h7 stays on h-file and promotes on h1  =>  t_h2_leaves_h < t_h7_passes_h3 < t_B_enters_h3 < t_g4_arrives
    #      (ii) h2 becomes Pg5 (via h4xg5) AND g7 becomes pg4 (staying on g-file):
    #           For g7 to reach g4 without jumping over Pg5 on g5, g7 MUST vacate g5 (i.e. move g5->g4!)
    #           BEFORE h2 lands on g5!!
    #           Wait: g7 moving g5->g4 IS t_g4_arrives!!
    #           So t_g4_arrives < t_h2_lands_g5 = t_h2_leaves_h (since h2 leaves h-file in 1 move h4xg5)!
    #           WAIT A SECOND! Could h2 leave h-file on an EARLIER rank (say h2xg3 or h3xg4) and reach g5 later?
    #           If h2 lands on g3 or g4, then g7 CANNOT pass below it on the g-file to reach g4!
    #           Wait: what if h2 leaves h-file on h4xg5? That's simultaneous with landing on g5, so
    #           t_g4_arrives < t_h2_leaves_h < t_h7_passes_h3 < t_B_enters_h3 < t_g4_arrives => CONTRADICTION!
    #           What if h2 leaves h-file on h2xg3, then captures g3xf4, then f4xg5 (3 captures by h2 alone!)?
    #           Then h2 makes >= 3 captures! Let's allow that explicitly in our check!

    print("Enumerating ALL pawn-fate assignments for Position #13...")
    w_other_goals = [(0, 4), (5, 5), (6, 5)]  # a4, f5, g5 (g2 is forced to orig g2)
    b_other_goals = [(4, 3), (5, 6), (6, 4)]  # e3, f6, g4 (a7->a7, d7->d7 forced)

    w_orig = [0, 1, 2, 3, 4, 5, 7]  # excluding g2 (file 6)
    b_orig = [1, 2, 4, 5, 6, 7]     # excluding a7 (0), d7 (3)

    survivors = []
    # Also track survivors WITH and WITHOUT the bh3 temporal constraint to see its exact effect!
    survivors_no_bh3 = []

    for q_w in (0, 1):
        W = 4 - q_w
        for q_b in (0, 1):
            B = 3 - q_b
            # Choose which White pawns reach w_other_goals (ordered tuple of 3 distinct from w_orig)
            for w_g in itertools.permutations(w_orig, 3):
                # Quick distance check for surviving White pawns
                w_base_caps = 0
                w_moves = {}
                ok = True
                for orig_f, (gf, gr) in zip(w_g, w_other_goals):
                    d = min_cap_to_sq(True, orig_f, gf, gr)
                    if d is None:
                        ok = False
                        break
                    w_base_caps += d
                    w_moves[orig_f] = ('goal', gf, gr, d)
                if not ok or w_base_caps > 3:
                    continue
                w_rem = [f for f in w_orig if f not in w_g]  # 4 pawns: W promote, q_w captured
                for w_cap_set in itertools.combinations(w_rem, q_w):
                    w_proms = [f for f in w_rem if f not in w_cap_set]
                    # Choose which Black pawns reach b_other_goals
                    for b_g in itertools.permutations(b_orig, 3):
                        b_base_caps = 0
                        b_moves = {}
                        okb = True
                        for orig_f, (gf, gr) in zip(b_g, b_other_goals):
                            d = min_cap_to_sq(False, orig_f, gf, gr)
                            if d is None:
                                okb = False
                                break
                            b_base_caps += d
                            b_moves[orig_f] = ('goal', gf, gr, d)
                        if not okb or b_base_caps > 1:
                            continue
                        b_rem = [f for f in b_orig if f not in b_g]  # 3 pawns: B promote, q_b captured
                        for b_cap_set in itertools.combinations(b_rem, q_b):
                            b_proms = [f for f in b_rem if f not in b_cap_set]

                            # Now we have exact fates of all 16 pawns!
                            # Build full fate tables:
                            # White fate[f]: ('goal', gf, gr, d) or ('prom',) or ('cap',)
                            wf = {6: ('goal', 6, 2, 0)}
                            for f, info in w_moves.items(): wf[f] = info
                            for f in w_proms: wf[f] = ('prom',)
                            for f in w_cap_set: wf[f] = ('cap',)

                            bf = {0: ('goal', 0, 7, 0), 3: ('goal', 3, 7, 0)}
                            for f, info in b_moves.items(): bf[f] = info
                            for f in b_proms: bf[f] = ('prom',)
                            for f in b_cap_set: bf[f] = ('cap',)

                            # Check promotion-file & crossing capture lower bound:
                            # We can actually enumerate ALL possible extra captures (each promoting pawn
                            # chooses a promotion file pf in 0..7 with |pf - f0| captures, subject to
                            # total W pawn caps <= 3 and total B pawn caps <= 1)!
                            # Even stronger: a pawn that stays on its file (d=0) and is uncaptured can still
                            # capture off and back? That costs >= 2 captures!
                            # Let's check for EVERY file f in 0..7 whether original pair (w_f, b_f) is FORCED
                            # to resolve an opposition!
                            # Specifically:
                            # For each file f, can BOTH w_f and b_f stay on file f with 0 captures (and neither captured)?
                            # Only if BOTH stay on file f AND target_rank(w_f) < target_rank(b_f)!
                            # Wait: if w_f is 'prom', its target rank is 8; if b_f is 'prom', its target rank is 1.
                            # If w_f is 'goal' on file gf != f, w_f ALREADY makes >= |gf-f| >= 1 capture (counted in w_base_caps)!
                            # If w_f is 'goal' on file f, its target rank is gr.
                            # If w_f is 'cap', it was captured (by Black: uses Black's capture? Wait: even if captured by a Black piece,
                            #   that still resolves file f with 0 extra pawn captures!).
                            # So define a file f to be "UNRESOLVED" if:
                            #   - w_f is NOT 'cap', and either w_f is ('prom',) or ('goal', f, gr_w, 0)
                            #   - b_f is NOT 'cap', and either b_f is ('prom',) or ('goal', f, gr_b, 0)
                            #   - AND (w_f is 'prom' OR b_f is 'prom' OR gr_w >= gr_b)
                            # Wait: on EVERY unresolved file f, AT LEAST ONE of (w_f, b_f) MUST make >= 1 pawn capture!
                            # (Note: if w_f is ('goal', f, gr_w, 0), to leave file f and return to file f takes >= 2 captures!
                            #  If w_f is ('prom',), leaving file f to promote elsewhere takes >= 1 capture!)
                            # Wait: ALSO check if a pawn that captured ONTO file f collides with a stationary pawn on file f!
                            # Let's compute minimum extra pawn captures needed across ALL unresolved files:
                            extra_w_min = 0
                            extra_b_min = 0
                            either_need = 0  # files where at least one of (W, B) needs >= 1 extra cap (or 2 if returning to own file)
                            w_cost_on_file = {}
                            b_cost_on_file = {}
                            for f in range(8):
                                wi = wf[f]
                                bi = bf[f]
                                # If either is captured, or already left file f (d >= 1), file f is resolved!
                                if wi[0] == 'cap' or bi[0] == 'cap':
                                    continue
                                if wi[0] == 'goal' and wi[1] != f:
                                    continue
                                if bi[0] == 'goal' and bi[1] != f:
                                    continue
                                rw = 8 if wi[0] == 'prom' else wi[2]
                                rb = 1 if bi[0] == 'prom' else bi[2]
                                if rw < rb:
                                    continue  # no conflict on file f!
                                # Conflict! Either wi leaves file f, or bi leaves file f!
                                # Cost for wi to leave file f: 1 if 'prom', 2 if 'goal' (must return to f), INF if f==6 (g2 unmoved!)
                                cw = 1 if wi[0] == 'prom' else (99 if (f == 6 and wi[2] == 2) else 2)
                                # Cost for bi to leave file f: 1 if 'prom', 2 if 'goal' (must return), INF if rb==7 (a7,d7 unmoved!)
                                cb = 1 if bi[0] == 'prom' else (99 if bi[2] == 7 else 2)
                                w_cost_on_file[f] = cw
                                b_cost_on_file[f] = cb

                            # Check if there exists a choice (for each conflicted file f, assign to W with cost cw or B with cost cb)
                            # such that w_base_caps + sum_W <= 3 AND b_base_caps + sum_B <= 1!
                            # WAIT: Also if q_b == 1 (some Black pawn captured) AND that capture was NOT already a White pawn capture,
                            # wait: a White pawn capture CAN capture a Black pawn (so it doesn't add to c_W beyond 3).
                            # Can a pawn capture a piece? Yes, total W captures <= 3, total B captures <= 1.
                            # What if a White pawn is captured by Black (q_w == 1)? That ALREADY uses Black's 1 capture (c_B = 1),
                            # UNLESS the capture of that White pawn IS ALSO the Black pawn capture!
                            # Wait: if Black has a pawn capture (b_tot_caps >= 1), that 1 Black capture can simultaneously be the
                            # capture of the White pawn (q_w = 1)! So b_tot_caps <= 1 is valid even when q_w = 1!
                            # What if q_w == 1 and b_tot_caps == 0? Fine, a Black piece captured the White pawn.
                            # What about White? Total White captures c_W = 3; any White pawn capture uses 1 of those 3;
                            # if q_b == 1, the captured Black pawn is 1 of the 3 (could be taken by a White pawn or piece).
                            # WAIT: What about Black's 2 missing original non-pawns (1 Rook, 1 Knight) when B == 2?
                            # When B == 2, q_b == 1: White's 3 captures are 1 Black pawn + 2 Black non-pawns (R, N).
                            # All 3 could STILL be White pawn captures (pawn captures R, pawn captures N, pawn captures pawn)!
                            # So w_tot_caps <= 3 is always the exact bound on total White pawn captures!
                            # Wait: check ONE MORE thing: if a promoting White pawn on file f is assigned to capture (cw=1),
                            # could it capture onto an adjacent file f+-1 that is ALSO blocked by an unmoved Black pawn (a7 or d7)?
                            # Let's check exact file assignments below if ANY solution passes this relaxed test!

                            conflict_files = sorted(w_cost_on_file.keys())
                            feasible_choices = []
                            for mask in range(1 << len(conflict_files)):
                                ew = 0
                                eb = 0
                                chosen = {}
                                for i, f in enumerate(conflict_files):
                                    if (mask >> i) & 1:
                                        eb += b_cost_on_file[f]
                                        chosen[f] = 'B'
                                    else:
                                        ew += w_cost_on_file[f]
                                        chosen[f] = 'W'
                                if w_base_caps + ew <= 3 and b_base_caps + eb <= 1:
                                    feasible_choices.append((ew, eb, chosen))

                            if not feasible_choices:
                                continue

                            # Also check: Black must be able to promote at least 1 pawn on a LIGHT square (b1,d1,f1,h1)
                            # (Always checkable once we know b_proms & remaining Black caps.)
                            survivors_no_bh3.append((q_w, q_b, wf, bf, w_base_caps, b_base_caps, feasible_choices))

                            # NOW CHECK THE bh3 TEMPORAL CONSTRAINT!
                            # Look at h7 (bf[7]) and h2 (wf[7]) and g7 (bf[6]) and who became pg4 (6,4) and Pg5 (6,5):
                            # Case 1: bh3 MUST enter h3 via g4 at t_B < t_g4.
                            # After t_B, h3 is permanently occupied by bh3.
                            # Therefore:
                            # If bf[7] == ('prom',) AND h7 stays on h-file (does NOT use a Black capture to leave h-file on ranks 7..4):
                            #   Then h7 MUST pass h3 at t_h3 < t_B < t_g4!
                            #   Therefore h2 MUST vacate the h-file at t_h2 < t_h3 < t_B < t_g4!
                            #   Wait: can h2 vacate the h-file before t_g4?
                            #   - If wf[7] == ('goal', 6, 5, 1) (i.e. h2 becomes Pg5 via 1 capture h4xg5):
                            #     Can h2 reach g5 BEFORE t_g4?
                            #     If bf[6] == ('goal', 6, 4, 0) (g7 stays on g-file to become pg4):
                            #       IMPOSSIBLE! Because g7 must pass g5 -> g4 (t_g4) BEFORE h2 lands on g5 (t_h2),
                            #       giving t_g4 < t_h2 < t_h3 < t_B < t_g4!
                            #     Wait: could h2 leave h-file BEFORE t_g4 by capturing h2xg3, then g3xf4, then f4xg5?
                            #       That uses 3 captures by h2 alone (extra +2 captures beyond w_base_caps's 1)!
                            #       Let's check if w_base_caps + 2 + ew <= 3!
                            #   - If wf[7] == ('prom',) and h2 stays on h-file? Impossible, h2 & h7 conflict on h-file!
                            #   - What if bf[7] == ('prom',) uses a Black capture to leave h-file BEFORE h3 (e.g. h5xg4? No, it wants to promote!
                            #     Wait: h7xg6 or h6xg5 puts h7 on g-file -> blocked by g2!! So h7 STILL cannot promote on g1 unless it makes a 2nd capture,
                            #     and Black only has 1 capture total!!).
                            #   WHOA!! READ THAT AGAIN!!
                            #   Even if h7 uses Black's ONLY capture (c_B = 1) to leave the h-file (h7xg6, h6xg5, or h5xg4),
                            #   it lands on the g-file ABOVE g2 (unmoved White pawn Pg2!) and has 0 captures left,
                            #   so it can NEVER leave the g-file and can NEVER pass g2 to promote on g1!!
                            #   THEREFORE, if bf[7] == ('prom',), h7 MUST promote on h1 (cannot leave h-file and promote!),
                            #   so h7 MUST pass h3 BEFORE t_B < t_g4, AND h2 MUST vacate h-file BEFORE t_h3 < t_B < t_g4!!
                            for ew, eb, chosen in feasible_choices:
                                ok_bh3 = True
                                if bf[7] == ('prom',):
                                    # h7 MUST pass h3 before t_B < t_g4 (since g2 blocks g-file promotion and c_B <= 1).
                                    # So h2 MUST vacate h-file before t_g4!
                                    if wf[7] == ('goal', 6, 5, 1) and bf[6] == ('goal', 6, 4, 0):
                                        # h2 -> g5 via 1 capture (h4xg5) requires g7 to already be on g4 (t_g4 < t_h2),
                                        # contradiction unless h2 takes >= 3 captures (h->g->f->g): extra +2 caps!
                                        if w_base_caps + ew + 2 > 3:
                                            ok_bh3 = False
                                if ok_bh3:
                                    survivors.append((q_w, q_b, wf, bf, w_base_caps, b_base_caps, ew, eb, chosen))

    print(f"Total assignments passing WITHOUT bh3 temporal constraint: {len(survivors_no_bh3)}")
    print(f"Total assignments passing WITH    bh3 temporal constraint: {len(survivors)}")
    for idx, s in enumerate(survivors[:30]):
        q_w, q_b, wf, bf, wb, bb, ew, eb, ch = s
        print(f"  SURVIVOR {idx+1}: q_w={q_w} q_b={q_b} w_caps={wb}+{ew} b_caps={bb}+{eb} ch={ch}")
        print(f"    W: { {FILES[k]: v for k,v in sorted(wf.items())} }")
        print(f"    B: { {FILES[k]: v for k,v in sorted(bf.items())} }")

    if not survivors:
        print("\n*** ZERO SURVIVORS WITH bh3 TEMPORAL CONSTRAINT! ***")
        print("Let's inspect the assignments that passed WITHOUT bh3 (first 10):")
        for idx, s in enumerate(survivors_no_bh3[:10]):
            q_w, q_b, wf, bf, wb, bb, fc = s
            print(f"  no-bh3 #{idx+1}: q_w={q_w} q_b={q_b} w_base={wb} b_base={bb} n_choices={len(fc)} h2={wf[7]} h7={bf[7]} g7={bf[6]}")

if __name__ == "__main__":
    check_all_assignments()
