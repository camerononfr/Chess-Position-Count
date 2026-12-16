# Experiment 016: fast native candidate generator for Tromp's space (session 4, task 1a)

## What it is
`cprgen.cpp` (one file, C++17, no dependencies) is an exact port of
- the session-1 Node unranker `experiments/001-tromp-reproduction/tromp_cpr.mjs` (Tromp's `Ranking.hs` bijection
  between [0, N) and the urpositions of the `cpr` space, N = 8726713169886222032347729969256422370854716254, plus
  `toPosition` with Tromp's num0/num1 and his FEN format), and
- the sound cheap rules of `experiments/013-illegality-causes/features.mjs` and `experiments/002-pilot-pipeline/classifier.mjs`
  (adjK, ntmChk, tm3, trompDbl via the `Legality.hs` port, epBad, cornerB, budColour, budTrapped, pawnCap, retro1),
plus a seeded uniform sampler. Integers are fixed 3×64-bit limbs; every add, subtract and multiply checks for
overflow (all ranks and block sizes are < 2^160). The pair-offset tables (≈ 34 million 192-bit prefix sums, about
0.8 GB) are built at start-up in 1.6 s; the e.p.-free cases are shared between the two sides to move.

Sampler: xoshiro256** (Blackman-Vigna) seeded with splitmix64(seed); chunk c starts after c `jump()`s (2^128 steps
each), so chunks are independent streams and any chunk can be redone alone. A rank is three outputs r0 (low limb),
r1, r2 & (2^25 − 1) (N has 153 bits), accepted if < N (rejection sampling, exact uniformity; acceptance 0.764).

Build (WinLibs GCC 16.2.0, static): `g++ -O2 -std=c++17 -static -Wall -Wno-unused-function -o D:\tools\builds\cprgen\cprgen.exe cprgen.cpp`
(binary SHA-256 4ca56de3…8397, source 37843424…0aed at the time of the pilot).

Modes: `size`, `unrank <ranks>`, `features <fens>`, `mults <fens>`, `classify <fens>`, `ranks <seed> <chunk> <n>`,
`gen <seed> <chunk0> <nchunks> <draws> <threads> <outdir> [--all]`, `bench <seed> <n>`; see the header of `cprgen.cpp`.
`gen` writes per chunk `cNNNNNN.surv.tsv` (draw index, rank, 4-field FEN, m_full = Tromp's num1, m_cpr),
`cNNNNNN.surv.fen` (texel input) and `cNNNNNN.stats` (draws, rank rejections, first-matching rule counts, seconds),
each written to a temporary name and renamed; `.stats` last, so its presence marks a finished chunk.

m_cpr is the number of urpositions of the `cpr` space that map to the position (num1 counts also the urpositions
with the e.p.-file pairs that `Ranking.hs` omits, CLAIMS C6). The estimator uses m_cpr and adds C7's estimate of the
legal positions outside the space (B_omit).

## Verification (all COMPUTED; outputs in `verification/`)
| check | result |
|---|---|
| `cprgen size` | N = 8726713169886222032347729969256422370854716254, equal to `cpr`'s size; the 36 per-(side, case) sizes printed |
| `unrank` of Tromp's golden `sortedRnd{100,1k,10k,100k,1m}Ranks` vs his `…FENs` (CR stripped) | **identical**, 1,111,100 lines (final binary; `golden_and_features.txt`) |
| `unrank` of 25,000 fresh ranks of our own sampler (seed 777, chunks 0 and 37) vs the Node port | **identical** (`node_port_comparison.txt`) |
| `gen --all` (chunk 37) vs `ranks` and `unrank` modes | identical ranks and FENs; 389 survivors in both |
| `features` on Tromp's `sortedRnd1mFENs` vs session 3's `feat1m.tsv.gz` (all 17 columns) | **identical**, 1,000,001 lines, SHA-256 6b0d42cb… both |
| first-match `classify` (generator order) vs "no rule fires" from the feature table | 82,606 survivors in both, row for row; 0 disagreements |
| `mults` on Tromp's 1M | m_full = num1 on all 1,000,000; m_full ≠ m_cpr on exactly 16 draws (V-H found 16 in session 3) |

Speed (`bench`, one thread, 200,000 draws, idle machine): **9.3 µs per draw (107,000 draws/s)**: 8.6 µs to draw and
unrank, 0.65 µs for the rules. 12 threads: 4,000,000 draws in 6.9 s (583,000 draws/s, including file output).
The Node port needed 2.2-6.3 ms per draw: about 250-700× faster.

## Survivor share: a small discrepancy with Tromp's 1M sample (observation)
Share of draws that survive all rules: Tromp's 1M sample 0.082606; our sampler on 4,000,000 draws (seed 777)
0.083313; V-H's fresh 1M sample from session 3 (Python `random.randrange`, independent code) 0.083525. The two
independent samples agree (0.0834 ± 0.0003); Tromp's is 2.7 SE lower. All other rule shares agree within error
(`survivor_shares.txt`). Either chance (p ≈ 0.007 two-sided) or a small non-uniformity of Haskell random-1.1, which
produced Tromp's sample (CONJECTURED; not pursued: it moves only which sample is used to measure shares, not any
estimate of ours).

## Files
`cprgen.cpp`, `node_unrank.mjs` (Node reference unranker for comparisons), `verification/`.
Scratch outputs (1M FEN lists etc.) are in `D:\tools\tmp\s4\golden\` and `…\nodecmp\`.
