# Experiment 041: Proven Lower Bounds on D1-Legal Chess Positions — Summary Report

**Epistemic Integrity Convention (`AGENTS.md`)**: Every claim in this report carries an explicit epistemic label (`[PROVEN]`, `[COMPUTED]`, `[ESTIMATED]`, or `[CONJECTURED]`) and an explicit scope. Every integer, check count, and replay statistic is taken directly from saved artifacts under `experiments/041-lower-bound/` or explicit independent Carbon verification handoff logs. **No overlapping families are ever summed.**

---

## 1. Plain-English Summary

How many legally reachable chess positions exist (counting piece placement, side to move, castling rights, and strictly legal en passant target square — the `D1` definition in `DECISIONS.md`)?

- **Prior upper bounds (`[PROVEN]` / `[COMPUTED]`)**: Tromp's `CountChess.hs` (`e7882b7`) bounds the total at $\le 8.727879 \times 10^{45}$ (tightened from `cpr` `8.726713e45` via C6/C19), our bishop-colour refinement (C16/C19) cuts this to $\le 5.277601 \times 10^{45}$, and the all-18 Bonferroni-2 + 7-role pawn-column DFA bound (C35) brings the best proven upper bound down to **$\le 1.003886 \times 10^{45}$**.
- **Prior statistical estimates (`[ESTIMATED]`)**: Peter Österlund's `texel/doc/numlegal.md` estimates **$\approx 4.823692 \times 10^{44}$** (95% CI `[4.819822e44, 4.827561e44]`), consistent with our `10k` pilot (`4.888414e44`, C13) and `big9e8` Phase-1 interim (`U = 4.827627e44`, C38).
- **Prior exact counts (`[PROVEN]` / `[COMPUTED]`)**: Sampling gives an estimate, not a proven lower bound. Before Experiment 041, exact proven `D1` counts existed only for small subsets: `D1(<= 4) = 1,031,004,320` ($\approx 1.031 \times 10^9$, C34) and `D1_home(32) = 25,452,174` ($\approx 2.545 \times 10^7$, C33).

**What Experiment 041 proves (`[PROVEN]` / `[COMPUTED]`)**: Rather than finding one proof game per position (impossible at $10^{20}$–$10^{41}$ scale), we construct **general pawnless families** whose reachability from the starting position $S_0$ follows from a uniform two-phase highway:
1. **Phase 1 ($S_0 \to H(\sigma)$)**: From $S_0$, move both kings off `e1`/`e8` (permanently clearing castling rights `castling = '-'`), eliminate unwanted material, promote the required pieces (`0` pawns remain, permanently setting `ep = '-'`), match the required side-to-move parity via safe 5-ply triangulation, and park all pieces in a canonical "hub" $H(\sigma)$.
2. **Phase 2 ($H(\sigma) \to P$, via disassembly $P \to H(\sigma)$)**: Keep every non-king piece on squares that never attack the opposing king (`A_c(pt; s_W, s_B)`). By the **Reversibility Lemma (`Design 1B`)**, no piece can ever be pinned or deliver a check/discovered check, so every legal move is cleanly reversible! Using an opposite-color "wiggle" piece to absorb turn-parity mismatches, any target position $P$ in the family is disassembled into $H(\sigma)$, and reversing that disassembly yields a legal forward game $S_0 \to H(\sigma) \to P$.

Because different families impose different structural guarantees in Phase 2, we report **three strictly separated epistemic tiers**:

1. **100%-Unconditional Flagship — `F_{uncond}` (`195,717,858,908,759,120,720 ≈ 1.957179e20`, `[PROVEN]` / `[COMPUTED]`)**:
   Zero `modulo` gaps, zero beam search, and zero unproven invariants. Kings sit on 16 reflected corner-anchor pairs (`BASE_4 = {(a1,g1), (a1,h1), (b1,g1), (b1,h1)}` and reflections); `2..8` pieces per side (`p_W, p_B <= 4`, `b_{WL}, b_{WD}, b_{BL}, b_{BD} <= 2`) occupy ranks 6–8 separated by an empty rank-5 corridor from staging/wiggle zones on ranks 1–4, with at least one White and one Black anchor on the lowest occupied target rank `r_min`. Pieces peel monotonically rank-by-rank into staging pools, verified exhaustively across `16,840 + 1,910,952` checks (`0` failures) and `93/93` `python-chess` proof-game replays (`36,747` plies). This increases the largest 100%-unconditionally proven lower bound on legal chess positions by **$1.90 \times 10^{11}$ times** over `D1(<= 4)` (and is **`1.78×`** larger than `Tier 0`).
2. **Scoped Wiggle-Bank Families — `Track A` (`3.483246e28`) and `Tier 0` (`1.098429e20`) (`[PROVEN modulo stated conditions]` / `[COMPUTED]`)**:
   - **`Track A` (`F_{trackA}`)**: `34,832,458,909,835,004,067,867,112,128` (`3.483246e28`). Pawnless check-free positions with no diagonally adjacent men, empty ranks 4–5 (`411` orbits, `1,644` king pairs), and `b_{cL}, b_{cD} <= 2` promoted bishops. Half-board trap-freedom holds unconditionally for **all** `k >= 0` (`0/411` orbits), and deterministic Wiggle-Bank assembly passes `230/230` saved replays (`239,490` plies) + `30/30` live Carbon replays, **modulo** three explicit Phase-2 analytical conditions (Stage 1 `d=5` `{N,BL,BD}` non-depletion, non-empty `r45` clearing, and Stage 2 `active-strict`/`vacate_det` across all `\Sigma_{ok}^A`).
   - **`Tier 0` (`F_0`)**: `109,842,928,780,949,209,508` (`1.098429e20`). Sparse `<= 1` man per `2x2` subgrid (`<= 14` non-king pieces, `n_W, n_B <= 8`), passing `275/275` saved `expand_sanctuary` replays and `0/342` `T_max` / `0/8,550` bank checks, **modulo** Step 3–4 non-blocking/non-trapping after `no_2x2` break & all-signature `active-strict`.
3. **Conditional Full-Universe Lower Bounds — `Track B` (`1.011220e40` at `k<=4`; `1.809873e41` at `k<=3`, `[PROVEN conditional on ...]` / `[COMPUTED]`)**:
   Subtracts exact/Chernoff upper bounds `U_B` (`B_move`, `B_frag`, `B_trap`) from the full `342`-orbit `K_conn` pawnless universe `Tier 2` plus single-STM-check positions `Tier 2+` (strictly disjoint from `Tier 2`). Reaches **`10,112,204,192,060,436,489,524,287,293,864,527,226,024`** (`1.011220e40`) conditional on `k <= 4` trap exclusion & Stage 2.1 clearing, and **`180,987,293,329,838,302,481,436,444,969,165,649,952,996`** (`1.809873e41`) conditional on `k <= 3` trap exclusion & Stage 2.1 clearing (verified by `845/845` saved M2 replays + `120/120` live Carbon replays).

**Why `Track B` stops at $10^{41}$ vs Österlund's $4.82 \times 10^{44}$**: All constructions here are pawnless ($0$ pawns), which already restricts the universe to $\sim 4.18 \times 10^{41}$ before `U_B` (vs $\sim 10^{44}$ with pawns), and in `Track B`, Chernoff trap bounds diverge for unconstrained $k \ge 4$ / $k \ge 5$ mixed traps.

---

## 2. Headline Results & Strict Non-Summation Contract

> **CRITICAL NON-SUMMATION RULE (`[PROVEN]`)**:
> - $F_{\mathrm{uncond}} \subseteq U$ (NOT $\subseteq F_2$): every non-`K+K` position in $F_{\mathrm{uncond}}$ has $2 \le n_W, n_B \le 8$, which falls inside $B_{\mathrm{move}}$ of $F_2$, so **$F_{\mathrm{uncond}} \cap F_2$ consists strictly of the `32` `K+K` positions**.
> - However, $F_{\mathrm{uncond}}$, $F_0$, $F_{\mathrm{trackA}}$, and `Track B` (`Tier 2 + Tier 2+`) **overlap** pairwise (e.g. $F_0 \subseteq F_2$, $F_{\mathrm{trackA}} \subseteq F_2$, and $F_{\mathrm{uncond}}$ overlaps both $F_{\mathrm{trackA}}$ and $F_0$). **Their counts MUST NEVER be summed together.**
> - Only `Tier 2` (`stm_in_check = False`) and `Tier 2+` (`stm = B`, `stm_in_check = True`) inside `Track B` are strictly disjoint (`Theorem 0.1`, $F_2 \cap F_{2+} = \emptyset$) and validly summed.

| Family / Track | Exact Integer (`D1` Positions) | Scientific | Epistemic Label & Scope | Authoritative Evidence |
|---|---|---|---|---|
| **`F_{uncond}` (Separated-Zone Rank-Peel)** | **`195,717,858,908,759,120,720`** | **`1.957179e+20`** | **`[PROVEN]` / `[COMPUTED]` 100% Unconditional** (zero `modulo` gaps; `16,840` + `1,910,952` exhaustive checks `fails=0`; `93/93` saved + `81/81` multi-seed Carbon replays) | `PROOFS.md` §7, `scripts/uncond_bound.py`, `data/uncond_counts.json`, `logs/uncond_lemmas_check.txt`, `logs/uncond_replay_output.txt` |
| **`Track A` (`F_{trackA}`)** | **`34,832,458,909,835,004,067,867,112,128`** | **`3.483246e+28`** | **`[PROVEN modulo Stage 1 d=5 {N,BL,BD} non-depletion, non-empty r45 clearing, & Stage 2 active-strict/vacate_det across all \Sigma_{ok}^A]` + `[COMPUTED]`** (`0/411` all-`k` half-board traps; `230/230` saved + `30/30` Carbon replays) | `PROOFS.md` §6, `src/count_trackA.cpp`, `scripts/run_trackA.py`, `data/trackA_counts.json`, `logs/trackA_*` |
| **`Tier 0` (`F_0`, subset of `F_2`)** | **`109,842,928,780,949,209,508`** | **`1.098429e+20`** | **`[PROVEN modulo Step 3-4 non-blocking/non-trapping after no_2x2 break & all-signature active-strict]` + `[COMPUTED]`** (`0/342` `T_max` + `0/8,550` banks; `275/275` saved `expand_sanctuary` replays) | `PROOFS.md` §4 & §5.1, `scripts/tier0_count.py`, `scripts/bound_ub.py`, `logs/trackA_invariants_check.txt`, `logs/m2_replay_output.txt` |
| **`Track B` (`Tier 2 + Tier 2+`, `k<=4`)** | **`10,112,204,192,060,436,489,524,287,293,864,527,226,024`** | **`1.011220e+40`** | **`[PROVEN conditional on k<=4 trap exclusion & Stage 2.1 clearing]` + `[COMPUTED]`** (`Tier 2` `k<=4` net; `Tier 2+` `k<=4` clipped at `0`) | `PROOFS.md` §0–3 & §5.2–5.4, `src/count_dp.cpp`, `scripts/bound_ub.py`, `data/ub_bounds.json`, `logs/m2_replay_output.txt` |
| **`Track B` (`Tier 2 + Tier 2+`, `k<=3`)** | **`180,987,293,329,838,302,481,436,444,969,165,649,952,996`** | **`1.809873e+41`** | **`[PROVEN conditional on k<=3 trap exclusion & Stage 2.1 clearing]` + `[COMPUTED]`** (`Tier 2` `1.260403e41` + `Tier 2+` `5.494699e40`; `845/845` saved M2 + `120/120` Carbon replays) | `PROOFS.md` §0–3 & §5.2–5.4, `src/count_dp.cpp`, `scripts/bound_ub.py`, `data/ub_bounds.json`, `logs/m2_replay_output.txt` |

### Benchmark Context

| Benchmark | Value (`D1` Positions) | Epistemic Label | Source |
|---|---|---|---|
| `D1_home(32)` (32-man pawns-at-home) | `25,452,174` (`2.545e7`) | `[PROVEN]` / `[COMPUTED]` | `CLAIMS.md` C33 |
| `D1(<= 4)` (all `<= 4`-man positions) | `1,031,004,320` (`1.031e9`) | `[PROVEN]` / `[COMPUTED]` | `CLAIMS.md` C34 |
| **This work (`F_{uncond}`, 100% unconditional)** | **`195,717,858,908,759,120,720` (`1.957e20`)** | **`[PROVEN]` / `[COMPUTED]`** | `experiments/041-lower-bound/` |
| Österlund `texel/doc/numlegal.md` | `≈ 4.823692e44` (95% CI `[4.819822e44, 4.827561e44]`) | `[ESTIMATED]` | `external/texel/doc/numlegal.md`, `AGENTS.md` |
| All-18 Bonferroni-2 + Mode B Upper Bound | `1,003,885,674,753,729,960,546,325,643,446,745,282,484,163,558` (`1.004e45`) | `[PROVEN]` / `[COMPUTED]` | `CLAIMS.md` C35 |
| Bishop-Colour Upper Bound | `5,277,601,197,936,340,248,908,216,947,114,238,374,379,880,006` (`5.278e45`) | `[PROVEN]` / `[COMPUTED]` | `CLAIMS.md` C16, C19 |
| Tromp `CountChess.hs` (`e7882b7`) / `cpr` | `8.727879e45` (`CountChess.hs`) / `8.726713e45` (`cpr`) | `[PROVEN]` (bound via C19) / `[COMPUTED]` | `CLAIMS.md` C6, C19 |

---

## 3. Detailed Family Breakdowns & Proof Summaries

### 3.1 Flagship 100%-Unconditional Family `F_{uncond}` (`PROOFS.md` §7) `[PROVEN]` / `[COMPUTED]`

- **Construction (`Section 7.1`)**:
  - **16 Disjoint King Pairs**: Generated from `BASE_4 = {(a1,g1), (a1,h1), (b1,g1), (b1,h1)}` under horizontal (`flip_f`) and vertical (`flip_r`) reflections (`4 * 4 = 16` pairwise distinct ordered pairs `(wK, bK)`, all in `K_conn`).
  - **Zones (canonical coordinates)**: Target zone $T = \{\text{ranks } 6\text{--}8\}$ (`24` squares), empty separating corridor $C = \{\text{rank } 5\}$ (`8` squares), staging zone $Z = \{\text{ranks } 1\text{--}4\}$ holding $(wK, bK)$ on rank 1, disjoint file-separated White wiggle pairs `W_WIGGLE_BASE` (`{a,b,c}`) and Black wiggle pairs `B_WIGGLE_BASE` (`{f,g,h}`), and deep staging pools `ZW_DEEP_BASE` (`9` squares) and `ZB_DEEP_BASE` (`9` squares).
  - **Membership**: Pawnless, `castling = '-'`, `ep = '-'`, `stm in {W, B}`, all non-king pieces in $A_c(\tau; wK, bK) \cap T$ (`stm_in_check = False`), and either `K+K` (`16 * 2 = 32` positions) OR $2 \le n_W, n_B \le 8$, $p_W, p_B \le 4$, $b_{WL}, b_{WD}, b_{BL}, b_{BD} \le 2$, and the **Boundary Anchor Condition** (the lowest occupied target rank $r_{\min} \in \{5, 6, 7\}$ holds $\ge 1$ White piece and $\ge 1$ Black piece).
- **Proof (`Lemmas 7.1–7.4, Theorem 7.5`)**:
  - **Lemma 7.1 (`[PROVEN]` + `[COMPUTED]`)**: `Z` and wiggle zones are check-free against $(wK, bK)$, White and Black wiggle pairs are 100% disjoint, every wiggle toggles legally in 1 ply regardless of deep-pool occupancy, and `ZW_DEEP \ (wig_W | wig_B)` / `ZB_DEEP \ (wig_W | wig_B)` always retain enough Light/Dark slots for all remaining $n_c - 1 \le 7$ pieces (`fails = 0` across all `16` pairs, `logs/uncond_lemmas_check.txt:6`).
  - **Lemma 7.2 (`[PROVEN]` + `[COMPUTED]`)**: For the two boundary anchors $(sq_1, sq_2)$ on $r_{\min}$, even when every other square on ranks $\ge r_{\min}$ is occupied, a worst-case downward peel `sq1 -> nbr1` + `nbr1_alt` bounce absorbs both even and odd path lengths $k_2$ of $p_2: sq_2 \leadsto rest_2$ (`tested=16,840, fails=0`, `k2>=2_with_valid_nbr1_alt=13,990`, `8` essential `other2 == nbr1` cases handled cleanly, `logs/uncond_lemmas_check.txt:8-17`).
  - **Lemma 7.3 (`[PROVEN]` + `[COMPUTED]`)**: Removing $(sq_1, sq_2)$ and peeling the remaining $\le 14$ pieces in ascending `(rank, file)` order via `Rank-Peel` (`tested=680, fails=0`) into `ZW_DEEP` / `ZB_DEEP` succeeds universally without any empty-$T$ assumption: exhaustive step-indexed `S_above(sq)` DFS (occupying both `rest0` and `part0` of the anchor wiggle and worst-case opponent blockers) passes **`1,910,952 / 1,910,952` (`fails = 0`)** (`logs/uncond_lemmas_check.txt:18`).
  - **Lemma 7.4 (`[PROVEN]`)**: Disjoint-file zero-capture promotion (`b_{cL}, b_{cD} <= 2`, $p_W + p_B \le 8$), five-stage deadlock-free Phase 1 assembly (King evacuation clearing `castling = '-'`, sequential one-file-at-a-time promotion clearing `ep = '-'`, $T$-parking + $K_{\mathrm{conn}}$ King routing, deepest-rank-first $Z$-loading, and exact $\mathrm{stm}_H$ parity closure via slider `try_unpack_and_3cyc` or pre-load 5-ply 2-King triangulation for pure-Knight targets).
  - *Critic precision note (`m1_critic_carbon_r6`, `81d05bfe`, non-blocking)*: In `PROOFS.md:471` (`Lemma 7.4(2)(ii)`), when up to `18` total men (`<= 16` non-king + `2` kings) are present with $\ge 1$ active pawn on file $f$, the `7` off-file files (`56` squares) strictly have $\ge 56 - 17 = 39$ empty squares total and $\ge 28 - 17 = 11$ empty central-rank off-file squares (rather than `>= 40` / `>= 20`), which preserves deadlock-freedom without affecting soundness.
- **Exact Count (`data/uncond_counts.json`, `logs/uncond_counts_output.txt`) `[COMPUTED]`**:
  - Canonical `BASE_4` `1x` (excl. `K+K`): `(a1,g1) = 6,086,820,032,483,407,845`, `(a1,h1) = 5,086,321,397,110,921,235`, `(b1,g1) = 7,204,770,901,517,153,161`, `(b1,h1) = 6,086,820,032,483,407,845`; 4-pair sum = `24,464,732,363,594,890,086` (via exact Bonferroni lower bound `base_rmin - upw - upb` on $p_W \ge 5, p_B \ge 5$).
  - 16-pair direct (`1x` excl. `K+K`): `97,858,929,454,379,560,344` (`== 4 * tot_net_4`).
  - Total `F_{uncond}` (`2x` incl. `32` `K+K`): **`195,717,858,908,759,120,720`** (`1.957179e+20`).
  - Cross-checks: `4flag_match = True` across all 4 `BASE_4` pairs; `3x3` brute force `12,575 == 12,575`; `N = 50,000` MC `24,766` hits (`z = -1.731`).
- **End-to-End `python-chess 1.11.2` Replays**:
  - Saved suite (`logs/uncond_replay_output.txt`, `data/uncond_replay_summary.json`): **`93 / 93` PASSED (`0` failures)** across `36,747` plies (`min=154, max=950, mean=395.13`), covering all `16` king pairs, `K+K`, pure-type, `N=18`, `other2==nbr1`, `r_min=7`, `p_W=p_B=4`, all Round 3–6 regressions, `50` DP-uniform trials (`seed=42041`), and `15` multi-seed DP-uniform trials (`seeds=99041, 12345`).
  - Independent Carbon Round 7 verification (`33c67852`): exact reproduction of `--dp`, `--lemmas`, `--replay` (`93/93`), plus **`81 / 81` PASSED** (`32,910` plies) across `seeds = 11111, 33333, 44444, 55555, 66666` and `1k4K1/8/8/8/8/Br2RQ2/1rqRbrN1/r1B1q2B w - -`.

---

### 3.2 Scoped Families: `Track A` (`F_{trackA}`) and `Tier 0` (`F_0`)

#### Track A (`F_{trackA}`, `PROOFS.md` §6) `[PROVEN modulo stated conditions]` / `[COMPUTED]`
- **Definition**: Pawnless check-free `K_conn` positions with no diagonal adjacencies (`no_diag_adj`), completely empty ranks 4–5 (`411` `r45`-preserving orbits = `1,644` pairs), `\Sigma_{ok}^A` ($n_W, n_B \le 15$, $N \le 26$, $p_W, p_B \le 8$, $p_W+p_B \le 12$, $b_{cL}, b_{cD} \le 2$), minus $B_{\text{move}}^A$.
- **Unconditional Sub-Results (`[PROVEN]` / `[COMPUTED]`)**:
  - `Theorem 6.1`: Exhaustive all-`k` (`k >= 0`) half-board trap DFS across all `411` orbits (`822` half-boards) gives **`top24_traps = 0, bot24_traps = 0`** (`logs/trackA_invariants_check.txt:4`).
  - Phase 1 (`S_0 -> H(\sigma, stm_H)`): `0` `\Sigma_{bad}`/`Parity-3333` misses (`p_B^{\max} \le 2`), `build_hub` succeeds on `1,644 / 1,644` extremal $N=26$ hubs (`max_outer_idx = 39`, `touch_c3f6 = 0`), disjoint Wiggle-Banks exist in `10,275 / 10,275` `(orbit, pt_W, pt_B)` pairs (`OUTER_ORDER[36..63]`, or `[16..63]` for the `6` `N<=6` pure same-Bishop cases).
- **Explicit Scope (`Theorem 6.2`)**: Deterministic Phase-2 disassembly is `[PROVEN modulo Stage 1 d=5 {N,BL,BD} non-depletion, non-empty r45 clearing, & Stage 2 active-strict/vacate_det across all \Sigma_{ok}^A]`. (`active-strict + s3_ok` passed `1,644 / 1,644` extremal `N=26` cases in `logs/trackA_invariants_check.txt:6`.)
- **Exact Counts (`data/trackA_counts.json`, `logs/trackA_counts_output.txt`) `[COMPUTED]`**:
  - Raw (`1x` / `2x`): `45,573,002,810,240,795,130,025,679,152` / `91,146,005,620,481,590,260,051,358,304`.
  - `\Sigma_{ok}^A` (`1x` / `2x`): `17,434,010,922,772,420,166,510,507,764` / `34,868,021,845,544,840,333,021,015,528`.
  - `U_{B,move}^A` (`2x`): `35,562,935,709,836,265,153,903,400` (`0.1020%` of `\Sigma_{ok}^A`).
  - **Net (`1x` / `2x`)**: `17,416,229,454,917,502,033,933,556,064` / **`34,832,458,909,835,004,067,867,112,128`** (`3.483246e+28`).
  - Cross-checks: `5`-orbit pure-Python DP (`0` diffs), `4x4` brute force (`0` diffs), `N=200,000` MC (`z_sigma_ok = +0.247`, `z_net = +0.386`).
- **Replays**: **`230 / 230` PASSED** (`200` uniform + `30` adversarial, `239,490` plies, `strict_used=0, relax_unanchored=0, stage1_fallback=0`, `logs/trackA_replay_output.txt`) + **`30 / 30` live Carbon replays** (`acb22611`, `22,965` plies).

#### Tier 0 (`F_0`, `PROOFS.md` §4 & §5.1) `[PROVEN modulo stated conditions]` / `[COMPUTED]`
- **Definition & Scope (`Theorem 4.1`)**: Pawnless check-free `K_conn` positions with `<= 1` man per `2x2` subgrid (`<= 14` non-king pieces, `n_W, n_B <= 8`), minus `B_{move}(F_0)`. Note `F_0 \subseteq F_2` (do not add to Track B). Scoped `[PROVEN modulo Step 3-4 non-blocking/non-trapping after no_2x2 break & all-signature active-strict]`.
- **Invariants (`logs/trackA_invariants_check.txt:8`)**: `build_hub` `0` failures (`max_outer_idx = 23 <= 34`), `8,550 / 8,550` disjoint Wiggle-Banks in `OUTER_ORDER[35..63]`, `T_max(OUTER_ORDER[0..34]) == 0` (`0/342`), `T_max(OUTER_ORDER[35..63]) == 0` (`empty 0/342`, `pinned (Q,Q) 0/342`, `all 25 banks 0/8,550`), `active-strict + s3` `0 / 3,078` failures across `342 x 9` extremal signatures.
- **Exact Counts (`data/exact_counts.json`, `data/ub_bounds.json`, `logs/tier0_output.txt`) `[COMPUTED]`**:
  - Raw `F_0` placements (`1x`, `nw<=8, nb<=8, S<=14`): `57,226,200,576,402,903,304`. *(Editorial note per `m1_reviewer_carbon` `aed0c3e8`: this `1x` figure is pre-parity, whereas `111,085,386,832,178,079,148 = 2 * 55,542,693,416,089,039,574` is post-parity `F_0` after subtracting the 4-way bishop tail UB `1,683,507,158,801,002,448` and `pw >= 13` UB `1,512,861,282`.)*
  - `U_{B,move}(F_0)` (`2x` / `1x`): `1,242,458,051,228,869,640` / `621,229,025,614,434,820` (`1.1185%`).
  - **Tier 0 NET (`2x`)**: **`109,842,928,780,949,209,508`** (`1.098429e+20`).
- **Replays**: **`275 / 275` PASSED** via `expand_sanctuary` (`250` uniform + `25` adversarial, `logs/m2_replay_output.txt`, `data/m2_replay_summary.json`).

---

### 3.3 Conditional Track B (`Tier 2` + `Tier 2+`, `PROOFS.md` §0–3 & §5.2–5.4) `[PROVEN conditional on ...]` / `[COMPUTED]`

- **Universes & Exact `count_dp.cpp` Counts (`data/exact_counts.json`, `logs/count_dp_output.txt`)**:
  - `342` $D_4$ orbits (`185` $D_4 \times \mathbb{Z}_2$ orbits, `2,684` `K_conn` king pairs).
  - `Tier 2` (`U_relaxed` `2x`): `224,545,486,510,329,867,809,715,513,822,132,506,079,720`; after `tail_b` (`2x`): `192,996,536,407,036,168,395,800,062,945,880,281,572,176` (`1.929965e+41`).
  - `Tier 2+` (`U_+valid`, `1x`, `stm=B`, `16,263` `V_1step`-valid configs): `344,376,875,224,958,652,824,469,265,617,167,756,789,576`; after `tail_b`: `224,914,887,886,321,904,766,837,726,139,046,489,024,128` (`2.249149e+41`).
  - Combined `Tier 2 + Tier 2+` after `tail_b` (`Theorem 0.1` disjoint): `417,911,424,293,358,073,162,637,789,084,926,770,596,304` (`4.179114e+41`).
  - Cross-checks (`logs/count_dp_validation.txt`): small-board brute-force (`37,240`, `233,280`, `138,428` `DIFF=0`), `12` `unapply_square` roundtrip tests (`0` bit diffs), `D_4`/`D_4 x Z_2` orbit checks (`0` mismatches), and `5 x 1,000,000`-draw MC (`|z| <= 1.45`).
- **Upper-Bound Subtractions (`scripts/bound_ub.py`, `data/ub_bounds.json`, `logs/bound_ub_output.txt`)**:
  - **Tier 2**:
    - `U_{parity_extra}` (`Parity-3333` `c=5`): `223,679,184,952,147,296,877,672,458,644,466,752`
    - `U_{B,move}`: `8,961,740,326,816,265,442,619,450,105,932,488,561,896` (`4.6435%`)
    - `U_{B,frag}` (`no_2x2` + `half4x8>=19` + `BL|BD>=8`): `36,565,288,231,855,491,540,195,778,943,731,144,457,600` (`18.9461%`)
    - `U_{B,trap}` (`k=0..3` / `k=0..4`): `21,428,985,694,134,002,902,677,625,873,044,212,809,728` (`11.1033%`) / `137,357,079,977,119,022,776,163,668,929,893,476,859,904` (`71.1707%`)
    - **Tier 2 NET (`k <= 3`)**: `126,040,298,475,045,456,363,010,330,350,713,791,276,200` (`1.260403e+41`, `65.3070%`)
    - **Tier 2 NET (`k <= 4`)**: **`10,112,204,192,060,436,489,524,287,293,864,527,226,024`** (`1.011220e+40`, `5.2396%`)
  - **Tier 2+**:
    - `U_{+,parity_extra}` (`<= 125 * U_{parity_extra}`): `13,979,949,059,509,206,054,854,528,665,279,172,000`
    - `U_{B,+,move}`: `39,421,393,454,858,036,004,311,693,920,123,835,171,516` (`17.5272%`)
    - `U_{B,+,frag}`: `66,971,186,668,997,300,479,812,535,978,335,317,244,392` (`29.7762%`)
    - `U_{B,+,trap}` (`k=0..3` / `k=0..4`): `63,561,332,958,614,212,958,232,527,093,470,198,759,424` (`28.2602%`) / `396,317,195,509,697,146,527,152,476,710,268,240,396,288` (`176.2076%`)
    - **Tier 2+ NET (`k <= 3`)**: `54,946,994,854,792,846,118,426,114,618,451,858,676,796` (`5.494699e+40`, `24.4301%`)
    - **Tier 2+ NET (`k <= 4`)**: `-277,808,867,696,290,087,450,493,834,998,346,182,960,068` (vacuous; clipped to `0`)
  - **Combined (`Tier 2 + Tier 2+`)**:
    - **Combined NET (`k <= 3`)**: **`180,987,293,329,838,302,481,436,444,969,165,649,952,996`** (`1.809873e+41`, `43.3076%`)
    - **Combined NET (`k <= 4`, clipped)**: **`10,112,204,192,060,436,489,524,287,293,864,527,226,024`** (`1.011220e+40`; unclipped `-267,696,663,504,229,650,960,969,547,704,481,655,734,044`)
- **Replays**: **`845 / 845` PASSED** (`275 F_0 + 290 F_2 + 280 F_{2+}`, `755,411` total plies, `logs/m2_replay_output.txt`) + **`120 / 120` live Carbon replays** (`4e804753`, `103,792` plies).

---

## 4. Exact Reproduction Environment, Commands, Seeds, and Logs

- **Environment**:
  - OS/CPU: Windows 11 (`Windows-11-10.0.26300-SP0`), `Intel64 Family 6 Model 151 Stepping 5, GenuineIntel`
  - Python: `D:\tools\venv\Scripts\python.exe -B -I` (`Python 3.12.16`, `python-chess 1.11.2`)
  - C++ Compiler: `D:\tools\winlibs\mingw64\bin\g++.exe` (`MinGW-W64 x86_64-ucrt-posix-seh, built by Brecht Sanders, r3, 16.2.0`)
  - Out-of-tree C++ binaries: `D:\tools\builds\041-lower-bound\{count_dp.exe, count_trackA.exe, sample_positions.exe}`
  - Resource Constraints: `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `BELOW_NORMAL_PRIORITY_CLASS (0x00004000)`, `<= 2` local CPU threads team-wide.
- **Seeds**: `42041` (primary across all scripts/C++ samplers); `99041` and `12345` (additional DP-uniform replay seeds in `uncond_bound.py`).
- **Authoritative Commands & Outputs**:
  1. `F_{uncond}` (`--all` runs `--dp`, `--lemmas`, `--replay`):
     `D:\tools\venv\Scripts\python.exe -B -I experiments/041-lower-bound/scripts/uncond_bound.py --all`
     -> `data/uncond_counts.json`, `data/uncond_replay_summary.json`, `logs/uncond_counts_output.txt`, `logs/uncond_lemmas_check.txt`, `logs/uncond_replay_output.txt`, `logs/uncond_replay_games_sample.txt`
  2. `Track A` & `Tier 0` invariants (`--all` runs `--invariants`, `--counts`, `--replay`):
     `D:\tools\venv\Scripts\python.exe -B -I experiments/041-lower-bound/scripts/run_trackA.py --all`
     -> `data/trackA_counts.json`, `data/trackA_replay_summary.json`, `data/trackA_sampled_positions.jsonl.gz`, `logs/trackA_invariants_check.txt`, `logs/trackA_counts_output.txt`, `logs/trackA_replay_output.txt`, `logs/trackA_replay_games_sample.txt`
  3. Phase 1 & `K_conn` structural checks:
     `D:\tools\venv\Scripts\python.exe -B -I experiments/041-lower-bound/scripts/phase1_reachability_check.py`
     -> `logs/phase1_reachability_check.txt`
  4. `Track B` & `Tier 0` exact DP counts:
     `D:\tools\venv\Scripts\python.exe -B -I experiments/041-lower-bound/scripts/run_exact_counts.py`
     -> `data/exact_counts.json`, `logs/count_dp_validation.txt`, `logs/count_dp_output.txt`, `logs/tier0_output.txt`
  5. `Track B` & `Tier 0` `U_B` bounds:
     `D:\tools\venv\Scripts\python.exe -B -I experiments/041-lower-bound/scripts/bound_ub.py`
     -> `data/ub_bounds.json`, `logs/bound_ub_output.txt`
  6. `M2` (`F_0`, `F_2`, `F_{2+}`) sampling & `845`-position `python-chess` replay:
     `D:\tools\venv\Scripts\python.exe -B -I experiments/041-lower-bound/scripts/run_m2_replay.py`
     -> `data/m2_replay_summary.json`, `data/m2_sampled_positions.jsonl.gz`, `logs/m2_phase1_unit_test.txt`, `logs/m2_replay_output.txt`, `logs/m2_replay_games_sample.txt`

---

## 5. Independent Gemini 4 Carbon Verification Record

Per `ORIGINAL_REQUEST.md` R3, every `PROVEN` / `COMPUTED` deliverable was audited by independent Gemini 4 Carbon (high) verifiers who did not author the constructions, code, or proofs. Iterative Critic/Reviewer rounds identified and drove fixes to completion (`APPROVE` in Round 6 Critic & Round 7 Reviewer).

| Agent Role | Conversation ID | Scope Audited | Verdict | Key Verified Evidence |
|---|---|---|---|---|
| `m2_challenger_carbon` | `4e804753-c029-4a7b-8380-c7950e26c16c` | M2 solver, `sample_positions.cpp`, `845` records (`F_0`, `F_2`, `F_{2+}`) | **`CONFIRM` / `APPROVE`** | `sample_positions.exe --self-test` PASS; `21/21` Phase 1 unit tests; standalone `K_conn` (`2,684`), `has_k04_trap` (`0` diffs on `290` `F_2`), disjointness (`F_2 \cap F_{2+} = \emptyset`) on `845/845`; `12/12` saved + **`120/120` fresh stratified replays** (`103,792` plies, `0` fails). |
| `m1_reviewer_carbon` | `aed0c3e8-865d-4fdd-bbc2-0c221ce94dd2` | M1 BigInts, `PROOFS.md` §§0–6, `Track A`, `Tier 0`, `Track B` | **`APPROVE`** | `55/55` BigInts (`>= 10` digits) matched across `PROOFS.md` & JSON/logs; `count_dp.exe` `--test-small`, `--validate-unapply` (`0` diffs), `--validate-orbits` (`0` mismatches); `count_trackA.exe --check-traps` (`411` orbits, `0` traps); `230/230` `trackA_sampled_positions` valid; `10` saved + `50` freshly solved Track A replays (`53,378` plies, `0` fails). |
| `m1_reviewer_carbon_r2` | `acb22611-f261-417b-b2e9-422f6e59e9e5` | `Track A` fixes (`Rule 1`, `Rule 2b`, `alt2_sq`, removal of fallbacks) | **`APPROVE`** | Verified removal of `relax_unanchored` / `stage1_fallback` / `strict_used`; `count_trackA.exe --check-traps` (`411` orbits, `0` traps); **`30/30` live Track A replays** (`15` uniform + `15` tight `d=5` `{N,BL,BD}`, `22,965` plies, `0` fails). |
| `m1_critic_carbon` (r1) | `f15c2676-2a9f-48db-9e46-97a2aee281a1` | Adversarial audit of `PROOFS.md` §§0–6 (Round 1) | `REQUEST_CHANGES` | Verified §§0–3 & `U_B` bounds; flagged `Theorem 4.1` (`F_0`) and `Theorem 6.2` (`Track A`) Phase-2 gaps. |
| `m1_critic_carbon_r2` | `336954ad-2a85-4dc9-82e5-dcb2a3ecf570` | Adversarial re-audit of `PROOFS.md` §§0–6 (Round 2) | `REQUEST_CHANGES` | Verified `(27,0)` fix; flagged `Theorem 4.1` Steps 3–5 wording (`cheb=1`, `>=9`, `T_max` logs), `Theorem 6.2` Option B scope, and unlogged citations. |
| `m1_critic_carbon_r3` | `35d08961-841b-4e55-9dae-e67f7b730d93` | Adversarial audit of r2 fixes + initial `Section 7` (`F_{uncond}`) | `REQUEST_CHANGES` | **PASS on all §§0–6 / Track A / Tier 0 fixes** (`Theorem 6.2` Option B scope, `Theorem 4.1` Steps 3–5, `T_max(OUTER_ORDER[35..63]) == 0`, `Theorem 6.1` DFS fix); exposed `part0` omission & `Lemma 7.3` counterexample in initial `Section 7`, plus `PROOFS.md:15` subset note. |
| `m1_reviewer_carbon_r3` | `aee8a196-250f-43a7-892e-e4e1966aef41` | Track A `c1e1413d` + `Tier 0` `T_max` + initial `Section 7` solver | `REQUEST_CHANGES` | **PASS on Track A (`411` orbits, `0` traps) & `Tier 0` (`0/8,550` banks)**; exposed 2 `uncond_bound.solve_phase1` crashes on unseen seeds `99041` / `12345`. |
| `m1_critic_carbon_r4`, `r4` Rev, `r5` Critic, `r5` Rev, `r6` Rev | `d064dfee`, `e520c50b`, `92440225`, `3b2cd424`, `3aa394b4` | Iterative tightening to `b<=2` (`1.957e20`), `part0` fix, `Lemma 7.4` & `solve_phase1` edge cases | `REQUEST_CHANGES` | Verified `b<=2` DP (`195,717,858,908,759,120,720`), `16,840 + 1,910,952` lemmas, and progressively eliminated all `solve_phase1` & `Lemma 7.4` edge cases (`reg_r4_*`, `reg_r5_*`, `reg_r6_reviewer_ms66666_p12`). |
| `m1_critic_carbon_r6` | `81d05bfe-75f2-4d04-b902-fb19ee7d0998` | Final adversarial proof audit of `PROOFS.md` §7 (`F_{uncond}`) | **`APPROVE`** | Verified `Lemma 7.4(2)(ii)-(v)` repairs, `195,717,858,908,759,120,720` DP, `16,840 + 1,910,952` lemmas, and **`43/43` independent adversarial probes** (boxed sliders, `H_stage` double-blocked, pure-Knight, `p=4` extremal). Noted non-blocking `>=39` (`>=11` central) boundary wording in `Lemma 7.4(2)(ii)`. |
| `m1_reviewer_carbon_r7` | `33c67852-ea85-4187-9135-9c530dfa9080` | Final code/log/stress verification of `uncond_bound.py` & `PROOFS.md` | **`APPROVE`** | Verified `fallback_cond` fix & all 24 `move_king_safe` call sites; exact field-for-field reproduction of `--dp` (`195,717,858,908,759,120,720`), `--lemmas` (`16,840 + 1,910,952`), and `--replay` (**`93/93`, `36,747` plies**); plus **`81/81` multi-seed stress test** (`32,910` plies across `5` seeds + `ms66666_p12`). |

---

## 6. Proposed `CLAIMS.md` Entries (PROPOSED — DO NOT EDIT `CLAIMS.md` DIRECTLY)

*(Per `ORIGINAL_REQUEST.md` R4, `CLAIMS.md` itself was NOT modified; the current last entry in `CLAIMS.md` is `C38`. Below are the proposed `C39`–`C42` entries formatted to match `CLAIMS.md`.)*

### Proposed C39. Unconditional D1 Lower Bound of `195,717,858,908,759,120,720` (`1.957179e20`) via Separated-Zone Rank-Peel (`F_{uncond}`)
- **Statement**: Under `DECISIONS.md` D1, at least **`195,717,858,908,759,120,720`** ($\approx 1.957179 \times 10^{20}$) chess positions are legally reachable from the standard starting position $S_0$, proven unconditionally (`0` `modulo` gaps) via the separated-zone rank-peel family $F_{\mathrm{uncond}} \subseteq U$:
  - `16` pairwise disjoint corner-anchor king pairs generated by `BASE_4 = {(a1,g1), (a1,h1), (b1,g1), (b1,h1)}` under `D_4` reflections `(flip_f, flip_r)`;
  - Pawnless, `castling = '-'`, `ep = '-'`, `stm in {W, B}`, all non-king pieces on target zone $T$ (ranks 6–8, mirrored under `flip_r`) within $A_c(\tau; wK, bK)$, separated from staging zone $Z$ (ranks 1–4) by an empty corridor $C$ (rank 5);
  - Either `K+K` (`32` positions), or $2 \le n_W, n_B \le 8$, $p_W, p_B \le 4$, $b_{WL}, b_{WD}, b_{BL}, b_{BD} \le 2$, with $\ge 1$ White and $\ge 1$ Black anchor on the lowest occupied target rank $r_{\min}(P)$.
  - Note: $F_{\mathrm{uncond}} \cap F_2$ is strictly the `32` `K+K` positions, and $F_{\mathrm{uncond}}$ overlaps `F_0` and `F_{trackA}` (never summed with them).
- **Epistemic label**: **`PROVEN`** (theorems `0.2`, `7.1–7.5`) + **`COMPUTED`** (exact 12-variable BigInt DP + Bonferroni lower bound, 3 cross-checks, exhaustive `16,840` + `1,910,952` lemma checks, and `93/93` + `81/81` `python-chess 1.11.2` replays).
- **Verification status**: **PROPOSED (Carbon-verified)** — independently audited & approved by `m1_critic_carbon_r6` (`81d05bfe`, `43/43` adversarial probes, `APPROVE`) and `m1_reviewer_carbon_r7` (`33c67852`, exact `--dp`/`--lemmas`/`--replay` reproduction + `81/81` multi-seed stress test across `32,910` plies, `APPROVE`).
- **Evidence**: `experiments/041-lower-bound/PROOFS.md` (§7), `scripts/uncond_bound.py`, `data/uncond_counts.json`, `data/uncond_replay_summary.json`, `logs/uncond_counts_output.txt`, `logs/uncond_lemmas_check.txt`, `logs/uncond_replay_output.txt` (`93/93`, `36,747` plies). Cross-checks: `4flag_match=True`, `16-pair direct == 4 * 4-pair`, `3x3` brute force `12,575 == 12,575`, `50k` MC `z = -1.731`.
- **What it changes**: Level 3 / general lower bound — raises the 100%-unconditionally proven lower bound on D1-legal chess positions by `1.90e11×` above `D1(<= 4)` (`1,031,004,320`, C34).

### Proposed C40. Track A Deterministic Wiggle-Bank Pawnless Lower Bound: `34,832,458,909,835,004,067,867,112,128` (`3.483246e28`, Scoped)
- **Statement**: On the `r45`-empty, diagonally non-adjacent pawnless check-free family $F_{\text{trackA}} = (F_{\text{no\_diag}} \cap \{\text{ranks 4–5 empty}\}) \setminus (\Sigma_{\text{bad}}^A \cup B_{\text{move}}^A) \subseteq F_2$ (`411` orbits, `1,644` `K_conn` king pairs, $b_{cL}, b_{cD} \le 2$), exact BigInt counting yields **`34,832,458,909,835,004,067,867,112,128`** (`3.483246e28`) `D1` positions (`99.8980%` of `\Sigma_{ok}^A`), with **zero half-board traps for all $k \ge 0$** (`top24_traps = 0, bot24_traps = 0` across all `411` orbits) and `230/230` deterministic `python-chess` proof-game replays (`239,490` plies, `0` beam search, `0` fallbacks). Reachability of the full family holds modulo Stage 1 `d=5` `{N,BL,BD}` non-depletion, non-empty `r45` clearing, and Stage 2 `active-strict`/`vacate_det` across all `\Sigma_{ok}^A`.
- **Epistemic label**: Theorem `6.1` (half-board all-`k` trap-freedom) + Phase 1 (`S_0 -> H(\sigma)`) **`PROVEN`**; Theorem `6.2` (Phase 2) **`PROVEN modulo stated Stage 1/Stage 2 conditions`**; BigInt counts, cross-checks, and `230/230` replays **`COMPUTED`**.
- **Verification status**: **PROPOSED (Carbon-verified)** — audited & approved by `m1_reviewer_carbon` (`aed0c3e8`), `m1_reviewer_carbon_r2` (`acb22611`, `30/30` live replays incl. `15` tight `d=5` `{N,BL,BD}`), `m1_critic_carbon_r3` (`35d08961`), and `m1_reviewer_carbon_r3` (`aee8a196`, live `count_trackA.exe --check-traps`).
- **Evidence**: `experiments/041-lower-bound/PROOFS.md` (§6), `src/count_trackA.cpp`, `scripts/run_trackA.py`, `data/trackA_counts.json`, `data/trackA_replay_summary.json`, `logs/trackA_invariants_check.txt`, `logs/trackA_counts_output.txt`, `logs/trackA_replay_output.txt`.

### Proposed C41. Tier 0 (`F_0`) `2x2`-Sparse Wiggle-Bank Sub-Benchmark: `109,842,928,780,949,209,508` (`1.098429e20`, Scoped)
- **Statement**: On the pawnless check-free `<= 1` man per `2x2` subgrid family $F_0 \setminus B_{\text{move}}(F_0) \subseteq F_2$ (`342` $D_4$ orbits, $n_W, n_B \le 8$, $N \le 14$), exact BigInt counting yields **`109,842,928,780,949,209,508`** (`1.098429e20`) `D1` positions (`98.8815%` of post-parity `F_0`), with `T_max(OUTER_ORDER[0..34]) == 0` (`0/342`), `T_max(OUTER_ORDER[35..63]) == 0` (`0/342` empty, `0/8,550` pinned across all `25` bank pairs), `0/3,078` `active-strict + s3` failures, and `275/275` `expand_sanctuary` `python-chess` replays (`logs/m2_replay_output.txt`), **modulo** Step 3–4 non-blocking/non-trapping after `no_2x2` break & all-signature `active-strict`.
- **Epistemic label**: Theorem `4.1` **`PROVEN modulo stated Step 3–4 & all-signature scope`**; BigInt DP (`tier0_count.py` + `bound_ub.py`), invariant sweeps, and `275/275` replays **`COMPUTED`**.
- **Verification status**: **PROPOSED (Carbon-verified)** — audited & approved by `m1_reviewer_carbon` (`aed0c3e8`), `m2_challenger_carbon` (`4e804753`, `40/40` live `F_0` replays), `m1_critic_carbon_r3` (`35d08961`), and `m1_reviewer_carbon_r3` (`aee8a196`).
- **Evidence**: `experiments/041-lower-bound/PROOFS.md` (§4, §5.1), `scripts/tier0_count.py`, `scripts/bound_ub.py`, `data/exact_counts.json`, `data/ub_bounds.json`, `logs/trackA_invariants_check.txt`, `logs/m2_replay_output.txt`.

### Proposed C42. Conditional Track B (`Tier 2 + Tier 2+`) Pawnless Lower Bounds: `1.809873e41` (`k<=3`) and `1.011220e40` (`k<=4`)
- **Statement**: Combining the strictly disjoint `K_conn` pawnless families `Tier 2` (`2x`, `stm_in_check = False`) and `Tier 2+` (`1x`, `stm = B`, `stm_in_check = True` with $\ge 1$ valid 1-step uncheck predecessor in `F_2`) via `count_dp.cpp` (`417,911,424,293,358,073,162,637,789,084,926,770,596,304` post-`tail_b` positions) and subtracting exact/Chernoff upper bounds `U_B` (`bound_ub.py`: `B_move`, `B_frag`, `B_trap`, `Parity-3333`) yields:
  - Conditional on `k <= 4` trap exclusion & Stage 2.1 clearing: **`10,112,204,192,060,436,489,524,287,293,864,527,226,024`** (`1.011220e40`, `Tier 2` only; `Tier 2+` clipped at `0`);
  - Conditional on `k <= 3` trap exclusion & Stage 2.1 clearing: **`180,987,293,329,838,302,481,436,444,969,165,649,952,996`** (`1.809873e41` = `1.260403e41` `Tier 2` + `5.494699e40` `Tier 2+`).
- **Epistemic label**: Theorems `0.1–0.2`, `1.1–1.4`, `2.1–2.3`, `3.1` **`PROVEN`**; Theorem `2.4` **`PROVEN conditional on k<=4 / k<=3 trap exclusion & Stage 2.1 clearing`**; exact 192-bit DP counts, upper bounds, 4-way validation, and `845/845` (`755,411`-ply) replays **`COMPUTED`**.
- **Verification status**: **PROPOSED (Carbon-verified)** — audited & approved by `m1_reviewer_carbon` (`aed0c3e8`) and `m2_challenger_carbon` (`4e804753`, `845/845` standalone checks + `120/120` live replays across `103,792` plies).
- **Evidence**: `experiments/041-lower-bound/PROOFS.md` (§§0–3, §§5.2–5.4), `src/count_dp.cpp`, `src/sample_positions.cpp`, `scripts/bound_ub.py`, `scripts/proof_game_solver.py`, `scripts/run_m2_replay.py`, `data/exact_counts.json`, `data/ub_bounds.json`, `data/m2_replay_summary.json`, `logs/count_dp_validation.txt`, `logs/bound_ub_output.txt`, `logs/m2_replay_output.txt`.
