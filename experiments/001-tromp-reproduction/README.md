# Experiment 001: Exact Reproduction of Tromp's Rankable Count & Bijection

## Objective
Reproduce John Tromp's `ChessPositionRanking` rankable space count (`8726713169886222032347729969256422370854716254`), verify the full 14-stage rank/unrank bijection and `Legality.hs` filter against Tromp's golden files, and explain every combinatorial factor.

## Build Block & Methodology
- **Upstream Haskell build (`ghc`)**: **BLOCKED** — GHC, Cabal/Stack, and `make` are not installed in this environment (and `C:` has only 9.4 GB free, so we deferred installing toolchains until user approval; see `HANDOFF.md` and `DECISIONS.md`).
- **Exact standalone reproduction**: Implemented a zero-dependency Node.js (`BigInt`) port of `CountChess.hs`, `CountNoProms.hs`, `Chess/Position.hs`, `Chess/Position/Ranking.hs`, `Data/Ranking.hs`, and `Legality.hs` in `tromp_cpr.mjs`, and verified it against all golden test sets in `external/ChessPositionRanking` (commit `e7882b7`).

## Environment & Exact Command
- **OS / Hardware**: Windows 11 Home 10.0.26300, Intel i5-12400F (6 cores / 12 logical), 31.83 GB RAM
- **Runtime**: Node.js `v26.12.1`
- **Seeds**: N/A (deterministic exact arithmetic + Tromp's precomputed golden files)
- **Command**:
  ```powershell
  node experiments/001-tromp-reproduction/run_reproduction.mjs | Tee-Object -FilePath experiments/001-tromp-reproduction/raw_output.txt
  ```

## Results (`COMPUTED` here; raw output in `raw_output.txt`)
1. **Exact `cpr` / `Ranking.hs` rankable space size**:
   - Total: `8726713169886222032347729969256422370854716254` (**EXACT MATCH** to `README.md:26` and `CountChess.hs:182`).
   - All **18/18** `(fixwr, fixbr, ep)` sub-counts match `CountChess.hs:164-181` to the last digit.
   - `CPRTable` built directly from the 14-stage `Ranking.hs` bijection matches the exact same integer (`15.3 s` startup).
2. **Exact HEAD `e7882b7` `CountChess.hs` size** (after commit `e7882b7` added non-EP opposing pairs on the two EP files via `epWxBw`/`epWxBb`):
   - Total: `8727878536878208144190883427864082859392620550`
   - Delta (`HEAD - cpr`): `+1165366991986111843153458607660488537904296` (`+0.013354%`), occurring exclusively in the 9 `ep=1` cases.
3. **Exact `CountNoProms.hs` diagram upper bound**:
   - `2891398339895958031893456691621753206624` (**EXACT MATCH** to `CountNoProms.hs:96`).
4. **Golden bijection & legality tests (100% pass)**:
   - `sortedRnd100`: `100/100` unrank, `100/100` rank (`11.8 ms`).
   - `sortedRnd1k`: `1,000/1,000` unrank, `1,000/1,000` rank (`52.4 ms`).
   - `sortedRnd10k`: `10,000/10,000` unrank, `10,000/10,000` rank (`399.9 ms`).
   - `sortedRnd100kLegalFENs[0..4999]`: `5,000/5,000` `rank -> unrank` exact round-trip (`114.0 ms`).
   - `sortedRnd100Research`: `100/100` exact string match.
   - `sortedRnd1kResearch`: `1,000/1,000` exact string match.
5. **Direct reproduction of `Ranking.hs` EP multiplicity bug**:
   - Witness (`sortedRnd1mFENs:495150`): `2N1B1r1/p3Np2/1Nq1pQQK/p2pP1p1/2brpb2/3P4/2knPP2/b2n4 w - d6 1 4`.
   - `n0 = 0, 1, 3` rank and round-trip cleanly; `n0 = 2` (`oppList = [[36, 52]]`, i.e., `(e4, e2)` on the white EP file) crashes `unplaceOpp`, proving its true `cpr` multiplicity is **3**, not `4`.

---

## Factor-by-Factor Explanation of Tromp's Count

Tromp's count sums over disjoint classes of **uniquely rankable positions (`URPosition`)**:
$$N = 2 \sum_{\text{fixwr}=0}^{2}\sum_{\text{fixbr}=0}^{2}\sum_{\text{ep}=0}^{1} \text{multFR}(\text{fixwr}) \cdot \text{multFR}(\text{fixbr}) \cdot \text{multEP}(\text{ep}) \cdot \text{count}(\text{fixwr}, \text{fixbr}, \text{ep})$$

1. **Side to move (`× 2`)**: By swapping colors and vertically flipping ranks `1..8`, White-to-move and Black-to-move urpositions are in exact 1-to-1 correspondence (`4363356584943111016173864984628211185427358127` each).
2. **Castling fixed pieces (`fixwr, fixbr ∈ {0,1,2}` and `multFR`)**:
   - If a side has `fixr = 0` castling rights, neither king nor rooks are fixed (`fixk = 0`, `multFR(0) = 1`).
   - If `fixr = 1`, the king is fixed on `e1`/`e8` (`fixk = 1`) and 1 rook is fixed on either `a1`/`h1` (or `a8`/`h8`), giving `multFR(1) = 2`.
   - If `fixr = 2`, the king and both corner rooks are fixed (`fixk = 1`, `multFR(2) = 1`).
   - Notice `fixwr=0, fixbr=0, ep=0` alone contributes `98.94%` of the entire space!
3. **En passant fixed structure (`ep ∈ {0,1}` and `multEP`)**:
   - `ep = 0`: no fixed EP pawns (`multEP(0) = 1`).
   - `ep = 1`: fixes one adjacent `(P, p)` pair on rank 5 (if White to move; rank 4 if Black to move) AND forces the 2 squares behind the double-pushed pawn (skipped square + origin square) to remain empty (4 squares fixed in total on ranks 2..7). There are 7 adjacent pairs of files `(a,b), ..., (g,h)` and 2 orderings (`P` left of `p` or `p` left of `P`), giving `multEP(1) = 14`. When a pushed pawn lands between *two* enemy pawns, both orderings generate the same chess position (multiplicity ×2).
4. **Feasible armies (`armies(fixr, fixp)`)**:
   - With `ur = 2 - fixr` unfixed original rooks and `np0 = 8 - fixp` unfixed pawns, any army `(q, r, b, n, p)` must satisfy:
     $$\text{proms} = \max(q-1,0) + \max(r-\text{ur},0) + \max(b-2,0) + \max(n-2,0) \le \text{np0}, \qquad 0 \le p \le \text{np0} - \text{proms}.$$
   - Armies sharing identical `(tot, p, proms, facProd)` have identical placement counts and are grouped with multiplicity `wmul`, `bmul`.
5. **Capture-budget & opposing-pawn guard (`minopp`)**:
   - Let `caps = 32 - wtot - btot` be total captures, `wpx = (8-ep) - wp - wproms` and `bpx = (8-ep) - bp - bproms` be captured pawns.
   - Each white pawn can only pass its original black counterpart if either pawn was captured or some pawn made a capture. Thus at most `maxuwp = bpx + caps - wproms` white pawns can remain unopposed (and `maxubp = wpx + caps - bproms` for black).
   - If `maxuwp < 0` or `maxubp < 0`, no legal position exists (pruned).
   - Otherwise, at least `minopp = max(0, ep + wp - maxuwp)` distinct files must contain an opposing pair `(p above P)` (algebraically symmetric: `wp - maxuwp == bp - maxubp`). Note that choosing which `minopp` opposing pairs to designate creates multiplicity up to $\binom{8}{4} = 70$ (times 2 for double-flanked EP = max multiplicity `140`).
6. **Opposing-pawn + free-pawn placement (`pawns(ep, wp, bp, minopp)`)**:
   - `mopps(p, s, n)` counts ways to choose `p` files out of `n` and place a nearest opposing `(p, P)` pair in each chosen file on ranks 7..2 so that the total number of strictly intervening ("sandwiched") pawn-free squares across those `p` files is `s`. In a single file, an opposing pair sandwiching `i ∈ {0..4}` squares can be placed in `5 - i` vertical shifts.
   - For `ep = 0`:
     $$\sum_{s=0}^{4\,\text{opp}} \text{mopps}(\text{opp}, s, 8) \cdot \binom{48 - 2\,\text{opp} - s}{\text{wp}-\text{opp},\;\text{bp}-\text{opp},\;\text{rest}}$$
     where the trinomial places remaining free white and black pawns on the `48 - 2*opp - s` pawn squares outside the opposing pairs and their `s` pawn-free sandwiched squares (ensuring each chosen `(p, P)` pair is genuinely nearest with no pawn between them).
   - For `ep = 1`: splits opposition choices on the 2 EP files from `mopps(opp', s', 6)` on the remaining 6 files, placing free pawns on `44 - dw - db - 2*opp' - ds - s` squares (`Ranking.hs` only allows opposing pairs involving `wep`/`bep` itself on those 2 files; HEAD `CountChess.hs` also sums over non-EP opposing pairs on the 2 EP files).
7. **Free non-pawn piece placement (`fp(space, wpcs+bpcs) / (wprod * bprod)`)**:
   - Unfixed non-pawn pieces (including unfixed kings — adjacent kings are permitted) are placed on the `space = 64 - 4*ep - fixwk - fixbk - fixwr - fixbr - wp - bp` squares not occupied by pawns, fixed castling pieces, or the 2 empty EP trail squares (pieces *are* permitted on the `s` pawn-free sandwiched squares).
   - Dividing falling power $\text{space}^{\underline{\text{wpcs}+\text{bpcs}}}$ by `wprod * bprod` ($\prod c_i!$) accounts for indistinguishable pieces of identical color and type.
