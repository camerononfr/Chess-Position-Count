# Experiment 020: exact-count design (session 4, task 3). Design only; no big runs.

Sources: `notes/tablebase-counts.md` (research subagent, session 4; every number there is quoted from a source it
opened or computed by it). This folder adds `static3.py`, a kept re-creation of its unsaved 3-man enumeration.

## 1. Do tablebase statistics already give exact counts?
**For positions reachable under D1: no, for any k ≥ 3 men** (notes/tablebase-counts.md, "Answers").
- Kryukov's NULP (= OEIS A318266; 2-8 men: 462; 368,079; 125,246,598; 25,912,594,054; …) and the Syzygy generator
  statistics count **static** legality (one king each, no pawn on rank 1/8, side not to move not in check), reduced
  by symmetry. Bleicher & Haworth (2010): "No attempt is made to eliminate unreachable positions in EGT statistics"
  (quoted by the subagent). Nalimov and Lomonosov publish index sizes, not position counts.
- Closest: Lippold (1996; ICCA J. 1997) classified 3- and 4-man endgames by reachability, but without castling and
  with a model that adds "capture" positions; his reachable ("correct") and static ("complete") counts coincide only
  for KQK and KRK with White to move. So no published exact D1 count exists even for 3 men.

## 2. How "reachable from the start" (D1) differs from tablebase legality
(Details and examples: notes/tablebase-counts.md §3-4; labels as there.)

| difference | effect | first matters at |
|---|---|---|
| castling rights (D1 keeps historical rights; tablebases have none; NULP adds all static K+R-at-home cases) | adds positions; NULP's cases with the castling side **not** to move are unreachable (PROVEN: that side's last move must have been made by a man that has never moved) | k = 3 (≤ 194 positions) |
| en passant (D1: strictly legal capture **and** a reachable pre-push position; Syzygy stats exclude e.p.; NULP counts pseudo-legal e.p.) | adds positions; some pseudo-legal e.p. positions are unreachable (e.g. the pre-push position had the side to move giving check) | k = 4 (KPKP only) |
| impossible checks (a check that no last move can have given) | removes positions | k = 3: pawn on its own 2nd rank checking (1,552 = 2 × 776, COMPUTED here), corner bishop checks (1,196), corner rook checks (12) |
| impossible double checks | removes | k = 4 |
| no legal predecessor at all (retro-stalemate) | removes | k = 3 (8) |
| pawn/capture/promotion counting (pawn file changes, promotion budgets) | **never binding for k ≤ 5** (PROVEN, ≥ 27 captures available) | k ≥ 6 at the earliest |
| local blocking (bishop behind its unmoved b/g pawn; pawn whose origins are occupied by unmoved pawns) | removes | k = 4 (bishop corner), k = 5 |

Reaching a few-man position from the start is never the obstacle in itself (there are 27-30 captures to spend); the
differences are all about the **last few moves**: whether some legal predecessor exists and is itself reachable.

## 3. The smallest exact count that would be genuinely new
**D1(3): the number of positions with exactly 3 men (two kings and one other man) reachable from the start, with
side to move and castling rights (e.p. is impossible with 3 men).** Together with D1(2) = 7,224 it gives the number
of reachable positions with at most 3 men.

What is known (COMPUTED here with `static3.py`, `static3_output.txt`, agreeing with the subagent and with Syzygy
statistics un-reduced by Burnside's lemma):
- static 3-man positions without castling: **3,891,168** (KQK 144,508 + 223,944 per colour; KRK 175,168 + 223,944;
  KBK 193,284 + 223,944; KNK 205,496 + 223,944; KPK 163,328 + 168,024; owner to move + opponent to move);
- of these, 1,552 have a pawn on its own second rank giving check (unreachable, PROVEN);
- static positions with a castling right (one colour): 97 with the castling side to move, 114 with the other side
  to move (the 114 are unreachable, PROVEN; the 97 CONJECTURED reachable). Both colours: ≤ 194 to add.
- Hence **D1(3) ≤ 3,891,168 − 2,768 + 194 = 3,888,594** (PROVEN upper bound, using the subagent's U ≥ 2,768 =
  1,552 + 1,196 + 12 + 8, of which only the 1,552 is re-computed here; the 1,196 and 12 are its hand/enumeration
  counts).

Why it is the right first target: it is the smallest k for which D1 differs from tablebase legality in both
directions (castling adds, impossible checks and retro-stalemates remove), it needs no estimation at all, the whole
space is 3.9e6 positions, and every ingredient (static rules, 1-ply retro analysis with uncaptures, proof games) is
already in the project. A wrong answer is also easy to catch: Lippold's KQK/KRK/KPK figures and the static numbers
above are independent oracles.

## 4. Method (proposed for session 5; no new software beyond what we have, a few hundred lines)
For every 3-man candidate x (static positions + castling cases), produce a **certificate**:
1. **Unreachable**: a one-ply retro proof. Enumerate every predecessor y with a legal move y → x, including
   un-captures (y has 4 men: any man of the side to move of x, of any type allowed on that square, standing on the
   capture square), un-promotions, un-castling, and the e.p. un-capture; y must be statically legal with the side to
   move of y not giving check... (i.e. the side not to move in y not in check). If there is no such y, x is
   unreachable. Our `hasPossibleLastMove` (experiments/002, sound, 0 false rejections on 113,466 legal positions)
   is the starting point; for exactness it must be made complete for k = 3 (it already enumerates un-captures with
   a stand-in piece, which suffices because only blocking matters). If needed, a two-ply version for the few
   positions whose only predecessors are themselves unreachable.
2. **Reachable**: a witness chain. (a) Seeds: for each of the 10 material classes (KXK, X ∈ {Q,R,B,N,P}, both
   colours) a handful of positions proven reachable by texel `proofgame` games, replayed in python-chess (the
   10k pilot shows texel finds 150-190-ply games for positions with many men; 3-man positions need ~29 captures and
   should be easy). (b) Forward closure inside the 3-man space: every position reachable from a reachable 3-man
   position by legal moves (quiet moves, and promotions KPK → KQK, KRK, KBK, KNK) is reachable. Castling-right
   positions: closure from a seed that still has the right (king and rook never move in the closure). (c) For
   candidates not reached by (b) and not refuted by 1: find a 4-man predecessor y (the last move was a capture
   into x) and prove y reachable by texel; Lippold's KRK list says about 42 such positions per colour.
3. **Exactness check**: every candidate gets exactly one certificate; if some get none, report them and the count
   as an interval (never drop them).
4. **Independent verification**: a second implementation of step 1 (python-chess's own move generator run
   backwards via brute force over 4-man y), replay of every seed game, and a re-run of the closure.

Cost (ESTIMATED): the closure and the retro checks touch ~4e6 positions × ~30 moves: seconds in C++, minutes in
Python; seeds: ~20-50 texel searches. Expected outcome: an exact D1(3) between ~3,887,000 and 3,888,594.

**Next step after that: D1(4)** (~1.0e9 static positions, ESTIMATED from NULP): the same method plus e.p. (KPKP),
castling with two men, double checks and the bishop-corner blocking rule; compute is hours in C++ (the closure is
a BFS over ~1e9 states with a bitset of 128 MB per side to move). D1(4) would make Level 3's "≤ 4 men" target exact.
D1(5) (~1.6e11 static, k = 5 rules include pins for e.p.) is the realistic limit of this machine.

## Files
`static3.py`, `static3_output.txt` (first version had the pawn attack direction reversed and gave 1,632 pawn
checks; fixed before use, see LOG). Research notes: `notes/tablebase-counts.md`.
