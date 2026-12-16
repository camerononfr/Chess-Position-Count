"""V-H, item H2: recompute four illegality rules on Tromp's uniform 1M sample with python-chess + own code,
compare row by row with experiment 013's feat1m.tsv.gz, and test soundness on every legal position.
Usage: python -I h2_features.py sortedRnd1mFENs Texel.out.94903 feat1m.tsv.gz [stride]
Rules (1 = says illegal):
  adjK     kings on adjacent squares (Chebyshev distance 1)
  ntmChk   king of the side NOT to move is attacked by a non-king piece
  tm3      king of the side to move attacked by >= 3 non-king pieces
  budColour  bishop-colour promotion budget: with proms = max(Q-1,0)+max(R-2,0)+max(LB-1,0)+max(DB-1,0)+max(N-2,0)
           per side, fires if P + proms > 8 (either side), or maxuwp/maxubp < 0 where
           maxuwp = (8 - p_black - proms_black) + caps - proms_white (and symmetric), caps = 32 - men on board,
           or #files with a consecutive white-below-black pawn pair < max(0, P_white - maxuwp).
"""
import sys, gzip, collections
import chess

def budget_colour(board):
    cnt = collections.Counter()
    for sq, pc in board.piece_map().items():
        k = pc.symbol()
        if pc.piece_type == chess.BISHOP:
            k += 'L' if (chess.BB_SQUARES[sq] & chess.BB_LIGHT_SQUARES) else 'D'
        cnt[k] += 1
    def proms(Q, R, BL, BD, N):
        return max(Q - 1, 0) + max(R - 2, 0) + max(BL - 1, 0) + max(BD - 1, 0) + max(N - 2, 0)
    wpr = proms(cnt['Q'], cnt['R'], cnt['BL'], cnt['BD'], cnt['N'])
    bpr = proms(cnt['q'], cnt['r'], cnt['bL'], cnt['bD'], cnt['n'])
    P, p = cnt['P'], cnt['p']
    if P + wpr > 8 or p + bpr > 8:
        return 1
    men = sum(cnt.values())
    caps = 32 - men
    maxuwp = (8 - p - bpr) + caps - wpr
    maxubp = (8 - P - wpr) + caps - bpr
    if maxuwp < 0 or maxubp < 0:
        return 1
    need = max(0, P - maxuwp)
    files = 0
    for f in range(8):
        seq = []
        for r in range(8):
            pc = board.piece_at(chess.square(f, r))
            if pc and pc.piece_type == chess.PAWN:
                seq.append(pc.color)
        if any(a == chess.WHITE and b == chess.BLACK for a, b in zip(seq, seq[1:])):
            files += 1
    return 1 if files < need else 0

def features(fen6):
    b = chess.Board(fen6)
    wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
    adjK = 1 if chess.square_distance(wk, bk) <= 1 else 0
    ntm_king = b.king(not b.turn)
    # checkers exclude the enemy king (a king never gives check; adjacent kings are rule adjK)
    ntmChk = 1 if (b.attackers_mask(b.turn, ntm_king) & ~b.kings) else 0
    tmChecks = chess.popcount(b.attackers_mask(not b.turn, b.king(b.turn)) & ~b.kings)
    tm3 = 1 if tmChecks >= 3 else 0
    return adjK, ntmChk, tmChecks, tm3, budget_colour(b)

def main():
    fen_file, texel_file, feat_file = sys.argv[1:4]
    stride = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    legal = set()
    for l in open(texel_file):
        p = l.split()
        if len(p) > 6 and p[6] == 'legal:':
            legal.add(' '.join(p[:4]))
    print(f'legal positions in {texel_file}: {len(legal)}')
    theirs = {}
    with gzip.open(feat_file, 'rt') as fh:
        hdr = fh.readline().rstrip('\n').split('\t')
        col = {h: i for i, h in enumerate(hdr)}
        for l in fh:
            p = l.rstrip('\n').split('\t')
            i = int(p[0])
            if i % stride == 0:
                theirs[i] = (int(p[col['adjK']]), int(p[col['ntmChk']]), int(p[col['tmChecks']]),
                             int(p[col['tm3']]), int(p[col['budColour']]))
    names = ['adjK', 'ntmChk', 'tmChecks', 'tm3', 'budColour']
    fire = collections.Counter(); agree = collections.Counter(); legal_fire = collections.Counter()
    n = 0; nlegal = 0; dif_examples = []
    for i, line in enumerate(open(fen_file)):
        if i % stride:
            continue
        fen6 = line.split('\t')[0].strip()
        f = features(fen6)
        n += 1
        for k, v in zip(names, f):
            if k != 'tmChecks':
                fire[k] += v
        t = theirs.get(i)
        for j, k in enumerate(names):
            if t is not None and t[j] == f[j]:
                agree[k] += 1
            elif len(dif_examples) < 10:
                dif_examples.append((i, k, f[j], None if t is None else t[j], fen6))
        if ' '.join(fen6.split()[:4]) in legal:
            nlegal += 1
            for k, v in zip(names, f):
                if k != 'tmChecks' and v:
                    legal_fire[k] += 1
    print(f'rows checked: {n} (stride {stride}); legal draws among them: {nlegal} ({nlegal / n:.4f})')
    print('rule        fires   share    95%hw   rows agreeing with feat1m.tsv   fires on legal')
    for k in names:
        if k == 'tmChecks':
            print(f'{k:10s} {"":>7s} {"":>7s} {"":>8s}  {agree[k]:>8d}/{n}')
            continue
        sh = fire[k] / n
        hw = 1.96 * (sh * (1 - sh) / n) ** 0.5
        print(f'{k:10s} {fire[k]:7d} {sh:7.4f} {hw:8.4f}  {agree[k]:>8d}/{n}   {legal_fire[k]}')
    for e in dif_examples:
        print('DIFF', e)

if __name__ == '__main__':
    main()
