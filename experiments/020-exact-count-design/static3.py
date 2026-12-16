"""Session 4, experiment 020: static counts of 2- and 3-man positions (no symmetry reduction), to re-create the
research subagent's unsaved check (notes/tablebase-counts.md section 2) with a kept script.

Static legality here = tablebase legality: one king each, kings not adjacent, no pawn on rank 1 or 8, the side not
to move not in check. No castling, no e.p. (impossible with <= 3 men except castling, counted separately below).
Also counts two classes of statically legal but unreachable 3-man positions that are easy to state exactly:
  P2: a pawn on its own 2nd rank giving check (it never moved; a king move cannot uncover a pawn check; no capture
      or promotion can produce it), side in check to move.
  and the castling-right positions (K on e1 + R on h1 or a1 with the right; or Black's mirror) that are statically
  legal, split by side to move.
Usage: python -I static3.py
"""
import itertools

FILES = 'abcdefgh'


def sq(f, r):
    return r * 8 + f


def adj(a, b):
    return max(abs(a % 8 - b % 8), abs(a // 8 - b // 8)) <= 1


def attacks(piece, white, frm, target, occ):
    """Does `piece` (Q,R,B,N,P) of colour `white` on frm attack target, with occupied squares occ?"""
    fx, fy = frm % 8, frm // 8
    tx, ty = target % 8, target // 8
    dx, dy = tx - fx, ty - fy
    if piece == 'N':
        return (abs(dx), abs(dy)) in ((1, 2), (2, 1))
    if piece == 'P':
        return abs(dx) == 1 and dy == (-1 if white else 1)  # row 0 = rank 8: White pawns attack towards row - 1
    if piece == 'K':
        return max(abs(dx), abs(dy)) == 1
    straight = dx == 0 or dy == 0
    diag = abs(dx) == abs(dy)
    if (dx, dy) == (0, 0):
        return False
    if piece == 'R' and not straight:
        return False
    if piece == 'B' and not diag:
        return False
    if piece == 'Q' and not (straight or diag):
        return False
    sx = (dx > 0) - (dx < 0)
    sy = (dy > 0) - (dy < 0)
    x, y = fx + sx, fy + sy
    while (x, y) != (tx, ty):
        if sq(x, y) in occ:
            return False
        x += sx
        y += sy
    return True


def main():
    kk = [(w, b) for w in range(64) for b in range(64) if w != b and not adj(w, b)]
    print(f'k=2: {len(kk)} king placements x 2 sides to move = {2 * len(kk)}')
    total = 0
    p2_checks = 0
    rows = []
    for piece in 'QRBNP':
        for white_has in (True, False):
            cnt = {True: 0, False: 0}  # by "owner of the extra man is to move"
            for wk, bk in kk:
                for s in range(64):
                    if s in (wk, bk):
                        continue
                    r = s // 8
                    if piece == 'P' and r in (0, 7):
                        continue
                    occ = {wk, bk, s}
                    own_k, opp_k = (wk, bk) if white_has else (bk, wk)
                    gives_check = attacks(piece, white_has, s, opp_k, occ)
                    for owner_to_move in (True, False):
                        # side not to move must not be in check: if the owner moves, the opponent king must not be
                        # attacked by the extra man (king-king adjacency already excluded)
                        if owner_to_move and gives_check:
                            continue
                        cnt[owner_to_move] += 1
                        if piece == 'P' and not owner_to_move and gives_check:
                            home_rank = 6 if white_has else 1  # row index of the pawn's own 2nd rank (row 0 = rank 8)
                            if r == home_rank:
                                p2_checks += 1
            # note: with White to move and White owning the man: 'owner_to_move' True
            rows.append((piece, 'white' if white_has else 'black', cnt[True], cnt[False]))
            total += cnt[True] + cnt[False]
    for piece, owner, mv, nmv in rows:
        print(f'  K{piece} ({owner} owns it) vs K: owner to move {mv}, opponent to move {nmv}')
    print(f'k=3 static total (no castling): {total}')
    print(f'  of which a pawn on its own 2nd rank gives check (unreachable): {p2_checks}')
    # castling-right positions for one colour: White K e1, R h1 (right K) or R a1 (right Q), black king anywhere legal
    for side_to_move in ('white', 'black'):
        n = 0
        for rook in (sq(7, 7), sq(0, 7)):  # h1, a1 (row 7 = rank 1)
            wk = sq(4, 7)
            for bk in range(64):
                if bk in (wk, rook) or adj(wk, bk):
                    continue
                occ = {wk, bk, rook}
                chk = attacks('R', True, rook, bk, occ)
                if side_to_move == 'white' and chk:
                    continue  # black (not to move) in check
                n += 1
        print(f'  castling-right KR vs K (White has the right), {side_to_move} to move: {n}')


if __name__ == '__main__':
    main()
