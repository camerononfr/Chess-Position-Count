"""Independent re-derivation of the C35 'Mode B' pawn-column predicate (cross-model review, 2026-12-07).

Written from my own reading of the chess facts, not from 036's code:
  * per file, the column string of pawns read from rank 2 up to rank 7 ("W"/"B");
  * a file whose capture-graph component is a single file with 0 captures stays "WB";
    with exactly one capture of a Black man (piece takes the b-pawn) it ends in {"", "W"};
    with one capture of a White man it ends in {"", "B"};
  * a two-file component with exactly one capture (a White pawn capturing a Black man,
    cost (w,b)=(0,1)): source file ends in {"", "B"}, target file ends in
    TGT_B = {"", "W", "WB", "WW", "WWB", "WBW"}; mirror for a Black pawn capture (cost (1,0));
  * any component of length L>=2 can also be paid with L-1 (L=2: 2) captures split freely.
The predicate PASS(columns; wM, bM) asks whether the files can be cut into contiguous intervals
whose costs fit the budget. This module builds a layered DFA over per-file "role" symbols and
writes it to a text file for the C++ pawn DP.

Usage: python -I modeb_dfa.py wM bM out.txt
"""
import sys

LONE_B = {"", "W"}          # single file, one Black man captured on it
LONE_W = {"", "B"}          # single file, one White man captured on it
SRC_B = {"", "B"}           # source file of a White-pawn capture (the W left)
TGT_B = {"", "W", "WB", "WW", "WWB", "WBW"}
SRC_W = {"", "W"}
TGT_W = {"", "B", "WB", "BB", "WBB", "BWB"}

REPS = ["", "WB", "W", "B", "WW", "BB", "BW"]  # one representative per role class


def role_of(s):
    if s == "":
        return 0
    if s == "WB":
        return 1
    if s == "W":
        return 2
    if s == "B":
        return 3
    if s in ("WW", "WWB", "WBW"):
        return 4
    if s in ("BB", "WBB", "BWB"):
        return 5
    return 6


def feat(role):
    s = REPS[role]
    # sanity: every member of a class has the same features
    return s


def close_options(cfg):
    """cfg = (wf, bf, flex, kind, a, b); return list of (wf, bf, flex) after closing open interval."""
    wf, bf, flex, kind, a, b = cfg
    out = []
    if kind == 1:
        s = REPS[a]
        if s == "WB":
            out.append((wf, bf, flex))
        if s in LONE_B:
            out.append((wf, bf + 1, flex))
        if s in LONE_W:
            out.append((wf + 1, bf, flex))
    elif kind == 2:
        sa, sb = REPS[a], REPS[b]
        if (sa in SRC_B and sb in TGT_B) or (sb in SRC_B and sa in TGT_B):
            out.append((wf, bf + 1, flex))
        if (sa in SRC_W and sb in TGT_W) or (sb in SRC_W and sa in TGT_W):
            out.append((wf + 1, bf, flex))
        out.append((wf, bf, flex + 2))
    elif kind == 3:
        out.append((wf, bf, flex))
    return out


def feasible(wf, bf, flex, wM, bM):
    return wf <= wM and bf <= bM and wf + bf + flex <= wM + bM


def step(state, role, wM, bM):
    new = set()
    for cfg in state:
        wf, bf, flex, kind, a, b = cfg
        if kind == 0:
            new.add((wf, bf, flex, 1, role, 0))
            continue
        # extend current interval
        if kind == 1:
            new.add((wf, bf, flex, 2, a, role))
        elif kind == 2:
            new.add((wf, bf, flex + 2, 3, 0, 0))  # length 3 -> pending cost 2
        else:
            new.add((wf, bf, flex + 1, 3, 0, 0))
        # close and start a new interval
        for (w2, b2, f2) in close_options(cfg):
            if feasible(w2, b2, f2, wM, bM):
                new.add((w2, b2, f2, 1, role, 0))
    # prune configurations that can no longer be feasible
    pr = set()
    for cfg in new:
        wf, bf, flex, kind, a, b = cfg
        lo = flex + (1 if kind == 2 else 0)
        if feasible(wf, bf, lo, wM, bM):
            pr.add(cfg)
    return frozenset(pr)


def accepts(state, wM, bM):
    for cfg in state:
        for (w2, b2, f2) in close_options(cfg):
            if feasible(w2, b2, f2, wM, bM):
                return True
    return False


def brute_pass(roles, wM, bM):
    """Reference: try all 2^7 cuts into intervals and all cost options."""
    n = len(roles)
    for mask in range(1 << (n - 1)):
        ivs = []
        start = 0
        for i in range(n - 1):
            if mask >> i & 1:
                ivs.append((start, i))
                start = i + 1
        ivs.append((start, n - 1))
        # each interval: list of (w,b,flex)
        opts = [(0, 0, 0)]
        ok = True
        for (L, R) in ivs:
            ln = R - L + 1
            if ln == 1:
                cs = [(c[0], c[1], c[2]) for c in close_options((0, 0, 0, 1, roles[L], 0))]
            elif ln == 2:
                cs = close_options((0, 0, 0, 2, roles[L], roles[R]))
            else:
                cs = [(0, 0, ln - 1)]
            if not cs:
                ok = False
                break
            opts = list({(o[0] + c[0], o[1] + c[1], o[2] + c[2]) for o in opts for c in cs})
        if ok and any(feasible(w, b, f, wM, bM) for (w, b, f) in opts):
            return True
    return False


def build(wM, bM):
    layers = [[frozenset([(0, 0, 0, 0, 0, 0)])]]
    trans = []
    for L in range(8):
        idx = {s: i for i, s in enumerate(layers[L])}
        nxt = {}
        tl = []
        for s in layers[L]:
            row = []
            for role in range(7):
                t = step(s, role, wM, bM)
                if t not in nxt:
                    nxt[t] = len(nxt)
                row.append(nxt[t])
            tl.append(row)
        trans.append(tl)
        order = sorted(nxt.items(), key=lambda kv: kv[1])
        layers.append([k for k, _ in order])
    final_fail = [0 if accepts(s, wM, bM) else 1 for s in layers[8]]
    return minimize([len(l) for l in layers], trans, final_fail)


def minimize(sizes, trans, final_fail):
    """Backward layered Myhill-Nerode minimisation (exact: merges only states with identical futures)."""
    cls = [None] * 9
    cls[8] = list(final_fail)
    for L in range(7, -1, -1):
        sig = {}
        c = []
        for s in range(sizes[L]):
            key = tuple(cls[L + 1][t] for t in trans[L][s])
            if key not in sig:
                sig[key] = len(sig)
            c.append(sig[key])
        cls[L] = c
    ncls = [max(c) + 1 for c in cls]
    ntrans = []
    for L in range(8):
        rows = [None] * ncls[L]
        for s in range(sizes[L]):
            rows[cls[L][s]] = [cls[L + 1][t] for t in trans[L][s]]
        ntrans.append(rows)
    nfinal = [None] * ncls[8]
    for s in range(sizes[8]):
        nfinal[cls[8][s]] = final_fail[s]
    layers = [[None] * n for n in ncls]
    return layers, ntrans, nfinal


def run_dfa(trans, final_fail, roles):
    s = 0
    for L, r in enumerate(roles):
        s = trans[L][s][r]
    return final_fail[s]


if __name__ == "__main__":
    wM, bM, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    # class sanity
    for s in ["", "WB", "W", "B", "WW", "WWB", "WBW", "BB", "WBB", "BWB", "BW", "WWW", "WBWB"]:
        r = role_of(s)
        rep = REPS[r]
        for S in (LONE_B, LONE_W, SRC_B, TGT_B, SRC_W, TGT_W):
            assert (s in S) == (rep in S), (s, rep)
    layers, trans, final_fail = build(wM, bM)
    # cross-check DFA against brute-force interval search on random role sequences
    import random
    rng = random.Random(1234 + 10 * wM + bM)
    nchk = 0
    for _ in range(10000):
        roles = [rng.randrange(7) for _ in range(8)]
        assert run_dfa(trans, final_fail, roles) == (0 if brute_pass(roles, wM, bM) else 1), roles
        nchk += 1
    # also a biased sample near "WB" everywhere
    for _ in range(10000):
        roles = [1 if rng.random() < 0.7 else rng.randrange(7) for _ in range(8)]
        assert run_dfa(trans, final_fail, roles) == (0 if brute_pass(roles, wM, bM) else 1), roles
        nchk += 1
    with open(out, "w") as f:
        f.write(f"{wM} {bM}\n")
        f.write(" ".join(str(len(l)) for l in layers) + "\n")
        for L in range(8):
            for row in trans[L]:
                f.write(" ".join(map(str, row)) + "\n")
        f.write(" ".join(map(str, final_fail)) + "\n")
    print(f"wM={wM} bM={bM} layer sizes={[len(l) for l in layers]} fail_final={sum(final_fail)} "
          f"dfa_vs_bruteforce_checks={nchk} OK")
