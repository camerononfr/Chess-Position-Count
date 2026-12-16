# Experiment 004: Tromp En Passant Ranking Discrepancy (Claim C6)

## Summary

We investigated the discrepancy discovered in Session 1 between `CountChess.hs` (`HEAD e7882b7`) and `Chess/Position/Ranking.hs` (`cpr`) in John Tromp's `ChessPositionRanking` repository (`external/ChessPositionRanking`, unmodified).

- **History & Status (`PROVEN` / verified via git + GitHub API)**:
  - Open GitHub issues `#927` and `#928` (filed `2026-08-11` by `MichaelSpece`) reported the exact unrankable EP position bug (`#927`, awarded Tromp's `$256` bounty on `2026-08-11`) and the wrong-multiplicity consequence (`#928`, ruled part of the same issue — no separate `$128` bounty — on `2026-09-09`). Pull request `#929` (by `iQodeIT`, `2026-08-12`) remains open.
  - On `2026-09-29`, Tromp committed `e7882b7` (*"fix incorrect ep counts bug"*), updating **only** `src/CountChess.hs` (raising its count from `8,726,713,169,886,222,032,347,729,969,256,422,370,854,716,254` to `8,727,878,536,878,208,144,190,883,427,864,082,859,392,620,550`, a difference of $\Delta N = 1,165,366,991,986,111,843,153,458,607,660,488,537,904,296$, or `+0.013354%`).
  - As of `HEAD e7882b7`, `src/Chess/Position/Ranking.hs`, `README.md`, `src/estimate.pl`, and the comment header in `src/CountChess.hs` remain un-updated and out of sync with `src/CountChess.hs`.

- **Bounty Assessment (`PROVEN`)**: Neither the `$256` nor the `$128` bounty is claimable — `$256` was already awarded for `#927`, and Tromp declined `#928` as a duplicate root cause. What remains open is the `CountChess.hs` vs `Ranking.hs`/`README.md` desynchronization at `e7882b7` and the unbiased quantification of its impact on the 1M/2M estimates.

---

## Task 2(b): Native Haskell Reproduction (`COMPUTED`)

Built natively with GHC `9.8.4` / Cabal `3.10.2.0` (`-O2`, copied to `D:\tools\builds\cpr`, `external/` untouched):

| Native executable / test | Result |
|---|---|
| `countChess.exe` (`HEAD e7882b7`) | `8727878536878208144190883427864082859392620550` |
| `noproms.exe` | `2891398339895958031893456691621753206624` |
| `cpr.exe size` | `8726713169886222032347729969256422370854716254` |
| `sortedRnd100` (`unrank`, `rank`, `legal`) | `0`, `0`, `0` diff lines |
| `sortedRnd1k` (`unrank`, `rank`, `legal`) | `0`, `0`, `0` diff lines |
| `cpr.exe rank` on 10-ply witness (`k=0, m=1`) | Crashes (`exit=1`): `src\Chess\Position\Ranking.hs:(389,5)-(398,39): Non-exhaustive patterns in function unplaceOpp` |
| `cpr.exe rank` on `sortedRnd1mFENs:495150` (`k=2, m=4`) | Crashes (`exit=1`): same `unplaceOpp` non-exhaustive pattern error |
| `cpr.exe rank` + `unrank` on `sortedRnd1mFENs:495150` (`k=0, 3, 1`) | Ranks `4317733425403080666624448076292175675307501979`, `4317733425552424594578492898343492941870061979`, `4317733425750855403235498213332544020415981979`; each unranks back reporting multiplicity `4`, though only `3` urpositions exist in `cpr` (`m_cpr = 3 != m_rep = 4`) |
| `cpr.exe rank` + `unrank` on `#928` (`rnb1kbnr/pp2pppp/8/2Pp4/q2p4/8/PP1PPPPP/RNB1KB1R w KQkq d6 2 7`) | Ranks to `4363356584929715826103678165113065649322854083` and unranks back reporting `2 7`, though `m_cpr = 1 != m_rep = 7` |

---

## Task 2(c): Independent 10-Ply Legal Counterexample (`PROVEN` & `COMPUTED`)

### Full SAN and Final FEN (verified in `python-chess 1.11.2`)
- **Game (10 plies)**: `1. d4 e5 2. Nf3 Nc6 3. Ng1 e4 4. Nf3 Ne5 5. dxe5 d5`
- **Final FEN**: `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6 0 6`
- **Verification**: `experiments/003-hypotheses-verification/verify_python_chess.py` confirmed every ply is FIDE-legal, `board.has_legal_en_passant() == True`, and `legal_ep_moves_san == ['exd6']`.

### Why `cpr` Cannot Represent It & Hand Derivation of True Multiplicity
1. **Material / opposition counts**:
   - `wtm = True`, `ep = 1` (`wep = e5`, `bep = d5`, `d6/d7` empty trail `:`), `fixwr = 2`, `fixbr = 2`.
   - Total pieces: `wtot = 16` (`8` white pawns: `wep = e5` + `wp = 7` free), `btot = 15` (`8` black pawns: `bep = d5` + `bp = 7` free; only `Nc6` was captured on `e5`).
   - Captures: `caps = 32 - 16 - 15 = 1`, promotions: `wproms = bproms = 0`.
   - Unopposed white pawn cap: `maxuwp = (8 - 1 - 7 - 0) + 1 - 0 = 1`.
   - Required opposing pawn pairs: **`minOpp = ep + wp - maxuwp = 1 + 7 - 1 = 7`**.
2. **Opposing pairs (`mkOpps diag`) on all 8 files**:
   - `a`-file: `(a7, a2)` (1 pair)
   - `b`-file: `(b7, b2)` (1 pair)
   - `c`-file: `(c7, c2)` (1 pair)
   - `d`-file (`bep` file): `d7, d6` empty, `d5=p`, no white pawn below `d5` → **0 pairs**
   - `e`-file (`wep` file): `e7` empty, `e5=P`, **`e4=p`, `e2=P`** → **1 pair: `(e4, e2)`** — which does **NOT** involve `wep = e5`!
   - `f`-file: `(f7, f2)` (1 pair)
   - `g`-file: `(g7, g2)` (1 pair)
   - `h`-file: `(h7, h2)` (1 pair)
3. **True multiplicity (`urChoices`)**:
   - `eps = [(e5, d5)]` (1 capturing choice).
   - Non-empty opposed files = `7` (`a, b, c, e, f, g, h`), each with `1` pair.
   - Number of `minOpp = 7`-element selections from `7` opposed files: $\binom{7}{7} \cdot 1^7 = 1$.
   - Hence true `urChoices` multiplicity is **`m_full = 1`**: the unique urposition has `oL = [(a7,a2), (b7,b2), (c7,c2), (e4,e2), (f7,f2), (g7,g2), (h7,h2)]`.
4. **Why `cpr` crashes (`m_cpr = 0`)**:
   - In `Ranking.hs:131-132,386`, `wEPOpp` and `epOpps` ONLY partition pairs `(b, w)` where `w == wep` or `b == bep`. Because `(e4, e2)` has `w = e2 != e5 = wep`, `wEPOpp = 0`, `epOpps = []`, and `(e4, e2)` is left inside `opps`.
   - `unplaceEPOpp` then passes `opps` (containing file `e`!) to `unplaceOpp fs s' opps` where `fs = [0..7] \\ [file(e5), file(d5)] = [a, b, c, f, g, h]` (only 6 files!).
   - `unplaceOpp` scans past `a, b, c, f, g, h` looking for file `e`, runs out of files with `os = [(e4, e2), ...]` non-empty, and crashes with `Non-exhaustive patterns in function unplaceOpp`.
   - Because `opposeRanking` only generates pairs involving `wep`/`bep` on the two EP files, **no rank in `[0, N_CPR - 1]` unranks to this position** (`m_cpr = 0`).

---

## Task 2(d): Exhaustive Mathematical Characterization & Code Diff (`PROVEN` & `COMPUTED`)

### Complete Characterization of Affected Configurations (`PROVEN`)
For White to move (`wep` on rank 5 of file $w_f$, `bep` on rank 5 of adjacent file $b_f$, empty EP trail squares `:` on ranks 7 and 6 of $b_f$; Black to move is the exact rank-reflection swapping ranks $r \leftrightarrow 9-r$ and colors):

- All valid opposing pairs $(b_{\text{rank}}, w_{\text{rank}})$ on a standard file (with $7 \ge b_{\text{rank}} > w_{\text{rank}} \ge 2$) are the $\binom{6}{2} = 15$ pairs.
- On the capturing file **$w_f$** (`wep` fixed as `P` on rank 5):
  - `Ranking.hs` (`epRCase`, lines 364–367) encodes **only** the `2` pairs with `w == wep`: `(7, 5)` and `(6, 5)` (`epWxBw = 2` for `wopp = 1`, sep $\in \{0, 1\}$).
  - **Omitted non-EP pairs on $w_f$** (`4` pairs, all with $w_{\text{rank}} \neq 5$):
    - Above `wep` (`b=7, w=6`): **`(7, 6)`** (sep `0`) — wait: a white pawn on rank 6 above `wep` with a black pawn on rank 7!
    - Below `wep`: **`(4, 3)`** (sep `0`), **`(3, 2)`** (sep `0`), **`(4, 2)`** (sep `1`)!
    - *(Note: `(7, 4), (7, 3), (7, 2), (6, 4), (6, 3), (6, 2)` cannot be nearest opposing pairs because `wep = P` on rank 5 intervenes, and `(5, *)` is impossible because `wep = P` occupies rank 5.)*
  - Total valid opposing pairs on $w_f$ = `2` (involving `wep`, `wpOpp` consumes 0 extra free white pawns) + **`4` omitted non-EP pairs** (consume 1 extra free white pawn and 1 free black pawn, matching `CountChess.hs` `epWxBw` terms: `2` with sep 0 below + `1` with sep 1 below + `1` with sep 0 above, plus `1` non-EP pair `(7,6)` can even coexist with a below-pair `(4,3)/(3,2)/(4,2)` — Wait: in `mkOpps`, a file can yield 2 nearest pairs `(7,6)` and `(4,2)`, and `mkOppLists` picks AT MOST 1 pair per file, so `epWxBw` counts choices of 1 pair on $w_f$ = `2` EP pairs + `4` non-EP pairs!).
- On the pushed file **$b_f$** (`bep` fixed as `p` on rank 5, trail `:` forcing ranks 7 and 6 empty):
  - `Ranking.hs` (`epRCase`, lines 364–367) encodes **only** the `3` pairs with `b == bep`: `(5, 4)`, `(5, 3)`, `(5, 2)` (sep $\in \{0, 1, 2\}$).
  - **Omitted non-EP pairs on $b_f$** (`3` pairs, all below `bep`):
    - **`(4, 3)`** (sep `0`), **`(3, 2)`** (sep `0`), **`(4, 2)`** (sep `1`).
    - *(Ranks 7 and 6 are fixed empty `:`, so no pair exists above `bep`.)*
- **Exact Necessary & Sufficient Condition (`PROVEN`)**:
  A position $P$ with `ep != '-'` has $m_{\text{cpr}}(P) < m_{\text{full}}(P)$ **if and only if** $\text{minOpp}(P) \ge 1$ and there exists an EP capturing choice $(wep, bep) \in \text{eps}(P)$ and a `minOpp`-element selection `oL` from `mkOpps(diag)` such that `oL` includes at least one of the 4 omitted non-EP pairs on $w_f$ or 3 omitted non-EP pairs on $b_f$.
  - **Unrankability ($m_{\text{cpr}}(P) = 0$)**: occurs iff for *every* $(wep, bep) \in \text{eps}(P)$, the number of files with a `cpr`-allowed pair (all 6 non-EP files plus $w_f$ iff it has `(7,5)`/`(6,5)`, plus $b_f$ iff it has `(5,4)`/`(5,3)`/`(5,2)`) is strictly less than `minOpp(P)`. This can occur for **any** `minOpp` in `1..8` (not only `minOpp = 7` or `8`!).
  - **Wrong multiplicity ($0 < m_{\text{cpr}}(P) < m_{\text{full}}(P)$)**: occurs iff at least one `cpr`-allowed `oL` exists AND at least one omitted `oL` exists (so `toPosition` computes `n1 = size(urChoices) = m_full > m_cpr`).

### Exhaustive Check: Any Other Differences Between `CountChess.hs` (`e7882b7`) and `Ranking.hs`? (`PROVEN` & `COMPUTED`)
Line-by-line comparison of `src/CountChess.hs` (`HEAD e7882b7`) against `src/Chess/Position/Ranking.hs`, confirmed by our exact big-integer reimplementation (`experiments/004-tromp-ep-bug/analyze_ep_bug.mjs`):
1. The **only** mathematical difference between `CountChess.hs` (`e7882b7`) and `Ranking.hs` is the 4 omitted non-EP pairs on $w_f$ (`3` with sep 0, `1` with sep 1) and 3 omitted non-EP pairs on $b_f$ (`2` with sep 0, `1` with sep 1), giving exact difference:
   $$\Delta N = N_{\text{HEAD}} - N_{\text{CPR}} = 1,165,366,991,986,111,843,153,458,607,660,488,537,904,296$$
   across `771,875` `(wtm, fixwr, fixbr, wAS, bAS, wCase, bCase, p', s')` parameter blocks.
2. Notice a subtle property verified in `CountChess.hs` (`e7882b7`): when a non-EP pair `(7,6)` is chosen on $w_f$ (or `(4,3)/(3,2)/(4,2)` on $w_f$ or $b_f$), the two pawns of the non-EP pair are **not** the fixed EP pawns (`wep`/`bep`), so they consume 1 free white pawn and 1 free black pawn (`wp' = wp - mo + wepopp_epOnly`, `bp' = bp - mo + bepopp_epOnly`) AND remove `2 + sep` squares from `pspace = 48 - 4 - ...` (just like an opposing pair on any non-EP file). `CountChess.hs` (`e7882b7`) implements this **exactly** and matches `urChoices` (`mkOpps`/`mkOppLists`) with 0 remaining omissions.
3. No other differences exist between `CountChess.hs` (`e7882b7`) and `Ranking.hs` (`sideToMove`, `case`, `armies`/`armyStats`, `guard`, `castle`, `ep` 14 pairs, `sandwich`, `oppose` on non-EP files, `pawn`, and `piece` rankings are identical).

---

## Task 2(e): Impact on Tromp's Estimates, Upper Bound, and Österlund's Result

### Exact Two-Stratum Unbiased Estimator (`PROVEN` formula, `ESTIMATED` values)
Let $U_{\text{cpr}}$ be the rankable urposition space of size $N_{\text{CPR}} = 8.726713\ldots\times 10^{45}$, $U_{\text{full}}$ be the full `CountChess.hs` (`e7882b7`) urposition space of size $N_{\text{HEAD}} = 8.727878\ldots\times 10^{45}$, and $\Delta U = U_{\text{full}} \setminus U_{\text{cpr}}$ be the omitted slice of exact size $\Delta N = N_{\text{HEAD}} - N_{\text{CPR}} = 1.165367\times 10^{42}$.

For any chess position $P$, let $m_{\text{full}}(P)$ be the multiplicity reported by `toPosition` (`urChoices`), $m_{\text{cpr}}(P)$ be the number of preimages of $P$ in $U_{\text{cpr}}$, and $\Delta m(P) = m_{\text{full}}(P) - m_{\text{cpr}}(P)$ be the number of preimages of $P$ in $\Delta U$.

Tromp's published Horvitz–Thompson estimator samples $X \sim \text{Unif}(U_{\text{cpr}})$ and outputs $Y_{\text{Tromp}}(X) = \mathbf{1}_{P(X)\text{ legal}} \cdot N_{\text{CPR}} / m_{\text{full}}(P(X))$. Its exact expectation is:
$$\mathbb{E}[Y_{\text{Tromp}}] = \sum_{P\text{ legal}} m_{\text{cpr}}(P) \cdot \frac{1}{m_{\text{full}}(P)} = L - \underbrace{\sum_{\substack{P\text{ legal}\\ m_{\text{cpr}}(P)=0}} 1}_{B_{\text{omit}} = L_{\text{omit}}} - \underbrace{\sum_{\substack{P\text{ legal}\\ 0 < m_{\text{cpr}}(P) < m_{\text{full}}(P)}} \frac{\Delta m(P)}{m_{\text{full}}(P)}}_{B_{\text{mult}}}$$
Therefore, the **exact missing bias** $B_{\text{total}} = L - \mathbb{E}[Y_{\text{Tromp}}]$ equals:
$$B_{\text{total}} = \sum_{P\text{ legal}} \frac{\Delta m(P)}{m_{\text{full}}(P)} = \Delta N \cdot \mathbb{E}_{Z \sim \text{Unif}(\Delta U)}\!\left[\frac{\mathbf{1}_{P(Z)\text{ legal}}}{m_{\text{full}}(P(Z))}\right]$$
Decomposing by $m_{\text{cpr}}(P(Z)) = 0$ vs $m_{\text{cpr}}(P(Z)) > 0$ gives exact unbiased estimators for BOTH $B_{\text{omit}} (= L_{\text{omit}})$ and $B_{\text{mult}}$ from a single uniform sample $Z_1, \dots, Z_{n_\Delta} \sim \text{Unif}(\Delta U)$, and $\hat{L}_{\text{corr}} = \hat{L}_{\text{Tromp}} + \hat{B}_{\text{total}}$ is **strictly unbiased for $L$**, with $\text{Var}(\hat{L}_{\text{corr}}) = \text{Var}(\hat{L}_{\text{Tromp}}) + \text{Var}(\hat{B}_{\text{total}})$ by independence of the two strata!

### 1. Audit of Tromp's Entire 2,000,000-Position Corpus (`COMPUTED`)
Audited all `190,447` `Legality.hs` survivors (`112,754` legal, incl. `372` EP legal) in `Texel.out.94903` + `Texel.out.95544` (`analyze_ep_bug.mjs`):
- **Affected legal positions (`m_cpr < m_full`)**: **`0 / 112,754`** (`0` in 1M#1, `0` in 1M#2).
- **Affected illegal survivors (`m_cpr < m_full`)**: `9` (`4` in 1M#1, `5` in 1M#2).

### 2. Direct Uniform Sampling of $\Delta U$ (`n_delta = 10,000`, `COMPUTED` & `ESTIMATED`)
- Built an exact unranker over $\Delta U$ (`analyze_ep_bug.mjs`, exact total verified `=== N_HEAD - N_CPR`).
- Drew `n_delta = 10,000` uniform random urpositions from $\Delta U$ (fixed seed `tromp-ep-delta-slice-10k-v1`):
  - `9,677` rejected by sound static + 1-ply retro filter (`classifier.mjs`).
  - `323` survivors passed to native `texelutil.exe -j 12 proofgame -f -o` (`delta_10k_texel_out.txt`, 20 passes `out00..out19`, 555 s):
    - **`89` legal** (`57` with `m_cpr == 0`, `32` with `m_cpr > 0`), **`234` illegal** (`232` `No possible last move, all moves rejected`, `2` `Other`), **`0` unknown**.
  - All **`89 / 89`** legal proof games independently replayed and verified in **`python-chess`** (all 89 have strictly legal EP capture!).
- **Unbiased bias decomposition (`ESTIMATED`, 95% normal CI)**:
  - $B_{\text{omit}} (= L_{\text{omit}}) = (6.6426 \pm 1.7196) \times 10^{39}$ (`SE = 8.7737e+38`)
  - $B_{\text{mult}} = (1.5344 \pm 0.5489) \times 10^{39}$ (`SE = 2.8005e+38`)
  - **$B_{\text{total}} = (8.1770 \pm 1.8029) \times 10^{39}$** (`SE = 9.1987e+38`)
  - **Rigorous deterministic bound (`PROVEN`)**: $0 \le B_{\text{total}} \le \Delta N = 1.165367 \times 10^{42}$.
  - *Why naive ratio rescaling is wrong*: Rescaling Tromp's estimate by $N_{\text{HEAD}}/N_{\text{CPR}} = 1.00013354$ would add $+6.44 \times 10^{40}$, **overestimating the true bias by ~7.9×** because $\Delta U$'s weighted legal fraction (`0.7017%`) is ~7.9× lower than $U_{\text{cpr}}$'s (`5.5255%`), due to the extra EP-trail and opposing-pawn constraints.

### 3. Recomputed Tromp Estimates & CIs (`ESTIMATED`)

| Sample | Published (biased) | Exact Corrected (unbiased) | Corrected 95% CI | Shift |
|---|---|---|---|---|
| 1M #1 (`Texel.out.94903`) | `4.790819e+44 ± 3.876911e+42` | **`4.790900e+44 ± 3.876911e+42`** | `[4.752131e+44, 4.829670e+44]` | `+0.00171%` (`0.211%` of CI half-width) |
| 1M #2 (`Texel.out.95544`) | `4.853040e+44 ± 3.900327e+42` | **`4.853122e+44 ± 3.900328e+42`** | `[4.814119e+44, 4.892125e+44]` | `+0.00168%` (`0.210%` of CI half-width) |
| Combined 2M | `4.821929e+44 ± 2.749684e+42` | **`4.822011e+44 ± 2.749685e+42`** | `[4.794514e+44, 4.849508e+44]` | `+0.00170%` (`0.297%` of CI half-width) |

### 4. Valid Upper Bound & Österlund's Estimate (`PROVEN`)
- **Upper bound**: `8726713169886222032347729969256422370854716254` (`cpr size`) is **NOT** a valid combinatorial superset upper bound on legal chess positions (it omits $L_{\text{omit}} \approx 6.64 \times 10^{39}$ legal positions, proven nonempty by explicit legal games). **`8727878536878208144190883427864082859392620550`** (`CountChess.hs`, `HEAD e7882b7`) **IS** the corrected valid combinatorial upper bound. *(Numerically both exceed $L \approx 4.82 \times 10^{44}$ by ~18×, but only the larger number is a valid superset bound.)*
- **Österlund's `4.823692e44` (`texel/doc/numlegal.md`)**: **Completely unaffected** (`0` impact). Österlund uses an independent multiplicity-1 sampler (`texelutil rndfen`) over a separate candidate space of size $N \approx 2.19645 \times 10^{53}$ and does not call `cpr` or use Tromp's `N`.

---

## Reproducibility: Files & Exact Commands

- `analyze_ep_bug.mjs` → `analyze_output.txt`, `tromp_2m_audit.json`, `delta_10k_survivors.json`, `delta_10k_survivors.fen`
  - Command: `node experiments/004-tromp-ep-bug/analyze_ep_bug.mjs`
- `delta_10k_texel_out.txt`
  - Command: `D:\tools\builds\texel\texelutil.exe -j 12 proofgame -f -o D:\tools\tmp\delta10k\out < experiments/004-tromp-ep-bug/delta_10k_survivors.fen` (output `out19` copied to `delta_10k_texel_out.txt`)
- `compute_corrected_estimate.py` → `corrected_estimate.json`, `corrected_estimate_output.txt`
  - Command: `D:\tools\venv\Scripts\python.exe experiments/004-tromp-ep-bug/compute_corrected_estimate.py`
- `issue-report.md`: Concise draft suitable for a GitHub issue (not submitted externally).

---

## Session 2b corrections (2026-12-03, added by the session-2b lead; original text above left as written)
Checked by independent subagents (`experiments/007-spotchecks/C…`, `D-ep-scope-and-replays/`, `A-tromp-delta/`):
1. **GitHub facts.** Issues #927 and #928 are still **open**. On #927 Tromp congratulated the reporter on winning the bounty (payment not visible); on #928 he wrote that it is not a separate issue from #927. PR #929 has a second commit (2026-08-13) that changes `Ranking.hs`; it is open and unmerged. Tromp's comment on #927 (2026-09-09, edited 2026-09-29) already gives the new size 8727878536878208144190883427864082859392620550 and says the estimates are unaffected. So the discrepancy is known upstream; what we add is the measured size of the effect.
2. **Task 2(d).** The pair lists above are exactly right ((7,6) is a genuine omitted nearest pair). But affected positions occur only for `minOpp` = **1..7**, not 1..8: an omitted pair leaves an EP pawn unpaired, so `minOpp` ≤ 7. The m_cpr = 0 condition also needs m_full ≥ 1, and "all 6 non-EP files" should read "the non-EP files that have a nearest pair".
3. **10-ply game.** Standard SAN for move 4 is `Ne5` (only the c6 knight can reach e5); the real move counters are `0 6`.
4. **Upper bound.** "8726713…254 is NOT a valid upper bound" is too strong. It is no longer a bound *by construction*, but it still exceeds the number of legal positions by a factor of ~18 on every estimate (ESTIMATED). The construction-backed bound is 8727878…550, as far as `CountChess.hs` counts a superset (Tromp's construction, not re-proved).
5. **Bounty.** Neither bounty is open to us: $256 is for the *first* unrankable legal position (#927), and Tromp folded the multiplicity case (#928) into the same issue.
