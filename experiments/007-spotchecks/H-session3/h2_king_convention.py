"""V-H: how much does 'side not to move in check' change if an adjacent enemy KING counts as an attacker?
(013 and h2_features.py exclude kings; adjacency is rule adjK.)  Every 10th line of the 1M sample."""
import sys, chess
n = a = b = 0
for i, l in enumerate(open(sys.argv[1])):
    if i % 10: continue
    bd = chess.Board(l.split('\t')[0].strip()); n += 1
    k = bd.king(not bd.turn)
    a += bool(bd.attackers_mask(bd.turn, k) & ~bd.kings)
    b += bd.is_attacked_by(bd.turn, k)
print(f'n={n}: ntmChk excluding kings {a/n:.4f}; including an adjacent king {b/n:.4f}')
