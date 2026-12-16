"""V-J Part A.3b: `cprgen gen` (the pilot's code path) vs the separate modes on the fresh set (seed 31415926, chunk 0).

    python -I a3b_gen_consistency.py <scratchdir>
Checks: gen's all.tsv ranks == python ranks; its FENs == `cprgen unrank`; its first-match rule == `cprgen classify`;
survivors == rows of the `features` table where no illegality rule fires (adjK ntmChk tm3 trompDbl epBad cornerB
budColour budTrapped pawnCap retro1 all 0); surv.tsv m_full/m_cpr == `cprgen mults`; surv.fen == 4-field FEN + ' 0 1'.
"""
import sys, os
S = sys.argv[1]
def rl(p):
    return [l.rstrip('\r\n') for l in open(os.path.join(S, p), encoding='utf-8') if l.strip()]
ranks = rl('fresh50k_ranks.txt')[:25000]
fens = rl('fresh50k_fens.txt')[:25000]
cls = rl('fresh50k_classify.txt')[:25000]
feat = [l.split('\t') for l in rl('fresh50k_feat_native.tsv')]
hdr, feat = feat[0], feat[1:25001]
mults = rl('fresh50k_mults.txt')[:25000]
allg = [l.split('\t') for l in rl('gen31415926/c000000.all.tsv')]
surv = [l.split('\t') for l in rl('gen31415926/c000000.surv.tsv')]
sfen = rl('gen31415926/c000000.surv.fen')
rules = ['adjK', 'ntmChk', 'tm3', 'trompDbl', 'epBad', 'cornerB', 'budColour', 'budTrapped', 'pawnCap', 'retro1']
ix = [hdr.index(r) for r in rules]
no_rule = [all(f[k] in ('0', '-1') for k in ix) for f in feat]
# retro1 = -1 only when adjK/ntmChk/tm3 fired, so '-1' never makes a survivor by itself
assert all(not (f[hdr.index('retro1')] == '-1' and not any(f[hdr.index(r)] == '1' for r in ('adjK', 'ntmChk', 'tm3'))) for f in feat)
print(f'gen all.tsv rows {len(allg)}; draw idx 0..: {all(int(a[0]) == i for i, a in enumerate(allg))}')
print(f'ranks equal python: {all(a[1] == r for a, r in zip(allg, ranks))}')
print(f'FENs equal unrank mode: {all(a[2] == f for a, f in zip(allg, fens))}')
print(f'rule equal classify mode: {all(a[3] == c for a, c in zip(allg, cls))}')
gs = [i for i, a in enumerate(allg) if a[3] == 'survivor']
fs = [i for i, ok in enumerate(no_rule) if ok]
print(f'survivors: gen {len(gs)}, features-no-rule {len(fs)}, identical index sets {gs == fs}')
print(f'surv.tsv rows {len(surv)} == gen survivors: {[int(s[0]) for s in surv] == gs}')
ok_m = all(s[3] + ' ' + s[4] == mults[int(s[0])] for s in surv)
ok_r = all(s[1] == ranks[int(s[0])] and s[2] == ' '.join(fens[int(s[0])].split()[:4]) for s in surv)
ok_f = all(x == s[2] + ' 0 1' for x, s in zip(sfen, surv)) and len(sfen) == len(surv)
print(f'surv.tsv m_full m_cpr == mults mode: {ok_m}; rank and 4-field FEN == python/unrank: {ok_r}; surv.fen == FEN4 + " 0 1": {ok_f}')
