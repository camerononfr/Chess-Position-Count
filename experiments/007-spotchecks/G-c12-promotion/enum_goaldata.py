# V-G (independent verifier), item B.
# Re-implements ProofKernel::PawnColumn::computeGoalData from the ORIGINAL source
# (external/texel/lib/texelutillib/pg/proofkernel.cpp:324-392, proofkernel.hpp:529-553, :453-475)
# and checks the per-column facts that claim C12 part 1 relies on.
#
# Encoding (from proofkernel.hpp):
#   data is a U8; nPawns(data) = BitUtil::lastBit(data) = index of the highest set bit (sentinel);
#   bit i (0 <= i < nPawns) = colour of the i-th pawn, 1 = BLACK, 0 = WHITE;
#   index 0 is the lowest rank (posToState adds pawns from y=1 upward at the end).
#   nPawnConfigs = 1 << (maxPawns+1) = 256; data and goalData both run over 1..255.
#   canPromForwardMask: bit0 = white can promote forward on this file, bit1 = black.
#
# Run: D:\tools\venv\Scripts\python.exe -I enum_goaldata.py > raw/enum_goaldata.txt

WHITE, BLACK = 0, 1
MAXPAWNS = 7
NCONF = 1 << (MAXPAWNS + 1)


def n_pawns(d):
    return d.bit_length() - 1          # lastBit


def get_pawn(d, i):
    return BLACK if (d >> i) & 1 else WHITE


def n_promotions(d, c, can_fwd):       # proofkernel.cpp:453-475
    if not can_fwd:
        return 0
    np_ = n_pawns(d)
    cnt = 0
    if c == WHITE:
        for i in range(np_ - 1, -1, -1):
            if get_pawn(d, i) == BLACK:
                break
            cnt += 1
    else:
        for i in range(np_):
            if get_pawn(d, i) == WHITE:
                break
            cnt += 1
    return cnt


def compute_promotions(d, g, offs):    # the lambda at proofkernel.cpp:333-358
    gp, pawns = n_pawns(g), n_pawns(d)
    for i in range(gp):
        if get_pawn(d, offs + i) != get_pawn(g, i):
            return -1, -1
    wp = 0
    for i in range(pawns - 1, offs + gp - 1, -1):
        if get_pawn(d, i) == BLACK:
            break
        wp += 1
    bp = 0
    for i in range(offs):
        if get_pawn(d, i) == WHITE:
            break
        bp += 1
    return wp, bp


def compute_goal_data_entry(g, mask, d):   # body of the data loop, proofkernel.cpp:329-389
    gp, pawns = n_pawns(g), n_pawns(d)
    maxW = n_promotions(d, WHITE, mask & 1)
    maxB = n_promotions(d, BLACK, mask & 2)
    wProm = bProm = -1
    complete = False
    opts = []
    for offs in range(0, pawns - gp + 1):
        wp, bp = compute_promotions(d, g, offs)
        if wp + bp > wProm + bProm:
            wProm, bProm = wp, bp
        if wp >= 0 and bp >= 0 and min(wp, maxW) + min(bp, maxB) + gp == pawns:
            complete = True
        if wp >= 0:
            opts.append((offs, wp, bp))
    unique = True
    for offs in range(0, pawns - gp + 1):
        wp, bp = compute_promotions(d, g, offs)
        if wp > wProm or bp > bProm:
            unique = False
            break
    wCap, bCap = min(wProm, maxW), min(bProm, maxB)
    nPromW = wCap if unique else -1
    nPromB = bCap if unique else -1
    return dict(maxW=maxW, maxB=maxB, unique=unique, complete=complete,
                nPromW=nPromW, nPromB=nPromB, opts=opts)


def count_colour(d, c):
    return sum(1 for i in range(n_pawns(d)) if get_pawn(d, i) == c)


def leaf_completable_offsets(d, g, mask):
    """Independent semantic model of a column at a kernel leaf (no captures left):
    white pawns can only leave the file by promoting forward from the top (each must be
    white and the file must allow white forward promotion), black ones from the bottom.
    Return the offsets o such that removing the o bottom pawns and the top n-o-g pawns
    this way leaves exactly the goal pattern."""
    gp, n = n_pawns(g), n_pawns(d)
    res = []
    for o in range(0, n - gp + 1):
        if any(get_pawn(d, o + i) != get_pawn(g, i) for i in range(gp)):
            continue
        below_ok = all(get_pawn(d, i) == BLACK for i in range(o)) and (o == 0 or (mask & 2))
        k = n - o - gp
        above_ok = all(get_pawn(d, i) == WHITE for i in range(o + gp, n)) and (k == 0 or (mask & 1))
        if below_ok and above_ok:
            res.append(o)
    return res


def main():
    total = 0
    tied = 0
    tied_by_mask = [0] * 4
    tied_and_complete = 0
    complete_cnt = 0
    nomatch = 0
    errors = []
    tied_examples = []
    tied_mask0 = []
    # extra checks
    complete_semantic_mismatch = 0
    tied_semantic_completable = 0
    bound_violations = 0          # some option has capped value > surplus
    eq_surplus_not_complete = 0   # option with capW==surW and capB==surB but state not complete
    eq_surplus_tied = 0           # ... and state tied  (THE counterexample shape for part 1)
    nonunique_dom_fail = 0        # unique state whose chosen value is not the componentwise max
    complete_not_dominating = 0   # complete offset does not dominate all other matching offsets
    tied_capped_dominated = 0     # tied, but after capping one option dominates all (info only)
    for mask in range(4):
        for g in range(1, NCONF):
            for d in range(1, NCONF):
                total += 1
                e = compute_goal_data_entry(g, mask, d)
                opts = e['opts']
                if not opts:
                    nomatch += 1
                    if not (e['unique'] and e['nPromW'] == -1 and e['nPromB'] == -1):
                        errors.append(('nomatch-not--1', mask, g, d))
                if e['complete']:
                    complete_cnt += 1
                if not e['unique']:
                    tied += 1
                    tied_by_mask[mask] += 1
                    if mask == 0:
                        tied_mask0.append((g, d))
                    if len(tied_examples) < 12 and mask == 3:
                        tied_examples.append((g, d, opts))
                    if e['complete']:
                        tied_and_complete += 1
                        errors.append(('tied-and-complete', mask, g, d))
                    capped = [(min(wp, e['maxW']), min(bp, e['maxB'])) for _, wp, bp in opts]
                    mw = max(x for x, _ in capped)
                    mb = max(y for _, y in capped)
                    if (mw, mb) in capped:
                        tied_capped_dominated += 1
                # semantic completeness
                sem = leaf_completable_offsets(d, g, mask)
                if bool(sem) != e['complete']:
                    complete_semantic_mismatch += 1
                    errors.append(('semantic-mismatch', mask, g, d))
                if sem and not e['unique']:
                    tied_semantic_completable += 1
                # complete offsets dominate every matching offset (uncapped), i.e. lemma (a)
                for o in sem:
                    _, wo, bo = next(t for t in opts if t[0] == o)
                    for _, wp, bp in opts:
                        if wp > wo or bp > bo:
                            complete_not_dominating += 1
                            errors.append(('complete-not-dominating', mask, g, d, o))
                # per-colour surplus bounds used in part 1(b)
                surW = count_colour(d, WHITE) - count_colour(g, WHITE)
                surB = count_colour(d, BLACK) - count_colour(g, BLACK)
                for o, wp, bp in opts:
                    cw, cb = min(wp, e['maxW']), min(bp, e['maxB'])
                    if cw > surW or cb > surB or cw < 0 or cb < 0:
                        bound_violations += 1
                        errors.append(('bound', mask, g, d, o))
                    if cw == surW and cb == surB:
                        if not e['complete']:
                            eq_surplus_not_complete += 1
                            errors.append(('eq-surplus-not-complete', mask, g, d, o))
                        if not e['unique']:
                            eq_surplus_tied += 1
                            errors.append(('eq-surplus-tied', mask, g, d, o))
                # the value texel stores for a unique state is the componentwise max over offsets
                if e['unique'] and opts:
                    mw = max(min(wp, e['maxW']) for _, wp, _ in opts)
                    mb = max(min(bp, e['maxB']) for _, _, bp in opts)
                    if (e['nPromW'], e['nPromB']) != (mw, mb):
                        nonunique_dom_fail += 1
                        errors.append(('unique-not-max', mask, g, d))

    def show(d):
        return ''.join('B' if get_pawn(d, i) == BLACK else 'W' for i in range(n_pawns(d))) or '-'

    print("V-G enumeration of computeGoalData (original source logic)")
    print(f"entries (mask x goalData x data) = {total}  (expected 4*255*255 = {4*255*255})")
    print(f"tied (uniqueBest == false): {tied}   per mask: {tied_by_mask}")
    print(f"tied AND complete: {tied_and_complete}")
    print(f"complete entries: {complete_cnt}")
    print(f"no matching offset (nProm = -1 without a tie): {nomatch}")
    print(f"complete[] vs independent leaf-semantics mismatches: {complete_semantic_mismatch}")
    print(f"tied states that are leaf-completable (semantic model): {tied_semantic_completable}")
    print(f"complete offsets not dominating another matching offset: {complete_not_dominating}")
    print(f"options with capped promotions > per-colour surplus (or < 0): {bound_violations}")
    print(f"options with capW==surplusW and capB==surplusB but state not complete: {eq_surplus_not_complete}")
    print(f"options with capW==surplusW and capB==surplusB in a TIED state: {eq_surplus_tied}")
    print(f"unique states whose stored value != componentwise max over offsets: {nonunique_dom_fail}")
    print(f"tied states where, AFTER capping, one offset dominates all (info): {tied_capped_dominated}")
    print(f"errors: {len(errors)}")
    for x in errors[:20]:
        print("  ", x)
    print()
    print("All tied (goal, data) pairs for mask 0 (bottom->top, W/B); tie set is mask-independent:")
    for g, d in tied_mask0:
        print(f"  goal={show(g):8s} data={show(d):8s}")
    print()
    print("Examples (mask 3) with per-offset (offs, wp, bp):")
    for g, d, opts in tied_examples:
        print(f"  goal={show(g):8s} data={show(d):8s} opts={opts}")


if __name__ == "__main__":
    main()
