# Draft Short-Paper Outline: Counting Reachable Chess Positions — A Proven Tighter Upper Bound, Soundness Audits, an Independent Two-Phase Estimator, and Exact 3-Man Reachability

> **Document Status**: Pre-submission detailed short-paper outline (target venues: *ICGA Journal* or arXiv `cs.GT` / `math.CO`), synthesizing all independently verified results recorded in `CLAIMS.md` (`C1`–`C26`) and the saved GitHub API record `experiments/028-side-research/upstream_github_20261206.txt` as of 2026-12-06.
>
> **PENDING / PLACEHOLDER NOTICE**: A pre-registered $9 \times 10^8$-draw independent estimation run (`experiments/018-big-run/big_run.json` v2, `C26`) is currently executing. **No final or interim big-run results exist or are reported anywhere in this draft.** Section 4.5 contains an explicit placeholder slot containing only the pre-registered configuration and pre-run `ESTIMATED` projections.
>
> **Epistemic Labelling Convention**: Every quantitative or logical statement in this draft carries an explicit epistemic label matching `AGENTS.md` and `CLAIMS.md`: `PROVEN` (mathematical proof or constructive FIDE proof game / exhaustive case check), `COMPUTED` (exact deterministic computation, enumeration, replay, or raw API observation logged under `experiments/`), `ESTIMATED` (statistical Monte Carlo estimate, confidence interval, or cost/precision model), or `CONJECTURED` (unproved hypothesis).

---

## Working Title & Metadata

- **Working Title**: *Counting Reachable Chess Positions: A Proven $5.28 \times 10^{45}$ Upper Bound, Soundness Audits of Proof-Game Estimators, an Independent Two-Phase Sampler, and the Exact 3-Man Count*
- **Target Format**: Short research paper / technical note (8–12 pages formatted, plus reproducibility appendix / supplementary archive).
- **Primary Subject Classes**: `cs.GT` (Computer Science and Game Theory), `math.CO` (Combinatorics); *ICGA Journal* Research Note / Full Article (once the $9 \times 10^8$-draw run completes).

---

## Draft Abstract

Determining the exact number $L$ of chess positions reachable by legal play from the standard starting position remains infeasible, so progress rests on three pillars: rigorous combinatorial upper bounds, statistically sound Monte Carlo estimation via retrograde proof-game classifiers, and exact reachability counts for restricted subsets. Under the standard four-field FEN state-space definition $D_1$ (piece placement, side to move, historical castling rights, and strictly legal FIDE en passant rights; matching Tromp and Österlund), we establish four verified contributions:

1. **Proven Tighter Upper Bound (`PROVEN` + `COMPUTED`)**: We formally prove Condition P (`C19`)—showing that Tromp's opposing-pawn inequality holds with the *true* promotion counts of any legal game via the potential invariant $O(x) \ge 8 - c - q$—and compute an exact bishop-square-colour refinement of Tromp's `CountChess.hs` (`e7882b7`) enumeration (`C16`). This proves both Tromp's corrected bound $L \le 8,727,878,536,878,208,144,190,883,427,864,082,859,392,620,550 \approx 8.7279 \times 10^{45}$ and the tightest documented, proven upper bound to date:
   $$L \le 5,277,601,197,936,340,248,908,216,947,114,238,374,379,880,006 \approx 5.2776 \times 10^{45},$$
   a $39.53\%$ reduction below Tromp's `CountChess.hs` bound (and $31.71\%$ below his undocumented $7.729 \times 10^{45}$ web-page bound).
2. **Soundness Audits of Existing Estimators (`PROVEN` + `COMPUTED` + `ESTIMATED`)**: We construct verified legal proof-game witnesses demonstrating two Stage-1 false-rejection bugs in `texelutil proofgame -f` (`b1883f8`): omitted en passant predecessors (`C9`) and assumed unforced irreversible captures (`C10`), both confirmed upstream by Österlund (`peterosterlund2/texel#10`, 2026-12-05). We prove a third Stage-1 caveat (tied promotion counts in `ProofKernel::isGoal`, `C12`) harmless in Stage 1, and establish via zero-event testing across $2.01 \times 10^6$ draws that C9, C10, and the move-generation side of C12 jointly bias Österlund's published $4.823692 \times 10^{44}$ benchmark by at most $1.65 \times 10^{40}$ at $95\%$ confidence ($\le 0.0034\%$ of $L$, $\le 4.3\%$ of his half-width; `C11`). We also quantify the downward bias of Tromp's `Ranking.hs` en passant omission (`C6`, `C7`) as $B = 8.18 \times 10^{39}$ ($\text{SE} = 9.2 \times 10^{38}$, $+0.0017\%$), yielding a corrected 2M estimate of $4.822011 \times 10^{44}$, $95\%$ CI $[4.794514 \times 10^{44}, 4.849508 \times 10^{44}]$.
3. **Fast Independent Pipeline, Sound Stage-2 Protocol, and Settled $10^7$-Draw Pilot (`COMPUTED` + `ESTIMATED` + `PROVEN`)**: We build a native exact unranker and static pre-filter (`cprgen`, $9.3\;\mu\text{s}$/draw/thread, `C18`) and execute a $10^7$-draw two-phase pilot in Tromp's space with C9/C10-patched Stage 1 (`C21`, `C23`). Diagnosing a Stage-2 `TEXEL_PATCH_NFI` capture-exhaustion artifact solves $23/24$ pilot unknowns automatically, and we prove the sole remaining position (`#13`) illegal via a temporal-cycle argument corroborated by exhaustive search, cutting the Stage-2 unresolved rate $24\times$ to $0.035\%$. The fully settled $10^7$ pilot yields $L = 4.823004 \times 10^{44}$, $95\%$ CI $[4.810653 \times 10^{44}, 4.835355 \times 10^{44}]$ ($\pm 0.256\%$, $-0.11\;\text{SE}$ from Österlund). We formalize a sound Stage-2 protocol ("never trust Stage-2 `illegal:`", bare-FEN Stage 2, null-move replay rejection, and one-ply predecessor fallback; `C25`). **[PLACEHOLDER: A pre-registered $9 \times 10^8$-draw run (`C26`) using this protocol is currently in progress; final results will be inserted here upon completion and independent verification.]**
4. **First Exact Reachable 3-Man Count (`PROVEN` + `COMPUTED`)**: Contrasting reachability under $D_1$ against static endgame tablebase enumerations (`C20`), we prove and constructively certify the first exact reachable position count for $k \ge 3$ men: $D_1(3) = 3,888,250$ ($3,895,474$ for $\le 3$ men; `C24`), completely partitioning all $3,891,590$ statically legal 3-man states into $3,888,250$ reachable and $3,340$ unreachable positions—including $344$ newly identified unreachable configurations ($252$ edge-blocked bishop checks, $80$ opponent-king corner retro-stalemates, and $12$ two-ply `KBK` deadlocks).

---

## Section 0: Preliminaries — State-Space Definition ($D_1$) & Notation

### 0.1 Exact Definition $D_1$ (`PROVEN` from upstream sources; `DECISIONS.md` D1)
A **chess position** is a 4-tuple corresponding to the first four FEN fields (excluding halfmove clock, fullmove counter, 50/75-move draw claims, and threefold-repetition history):
1. **Piece placement** on the 64 squares `a1..h8`.
2. **Side to move** (`w` or `b`).
3. **Historical castling rights** (`K`, `Q`, `k`, `q`; a 4-bit mask), recording whether the relevant king (`e1`/`e8`) and rook (`h1`/`a1`/`h8`/`a8`) have never moved or been captured. Current tactical castling legality (clear path, absence of check/attacked transit squares) is *not* required for the right to exist.
4. **Strictly legal en passant right** (`-` or a target square on rank 6 for White to move / rank 3 for Black to move), following the FIDE Laws of Chess Art. 9.2 / X-FEN convention: the immediately preceding move must have been a double pawn push across the target square **and** at least one *strictly legal* en passant capture onto that square must exist (pinned pawns or unresolved checks strip the e.p. right).

A position $x$ is **legal** ($x \in \mathcal{L}$) iff there exists a finite sequence of FIDE-legal moves from the standard starting position (`rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -`) reaching $x$. Let $L = |\mathcal{L}|$ and let $D_1(k)$ denote the number of legal positions with exactly $k$ men on the board.

- **Exact alignment with benchmarks (`PROVEN` by source reading, `DECISIONS.md` D1)**:
  - Österlund's `texel` (`b1883f8`): `position.hpp:335-346` (`drawRuleEquals`), `position.cpp:42-52,292-293` (historical castling), `textio.cpp:96-104,176,181-201` (`fixupEPSquare`), `proofgame.cpp:94-98,113-116` (`Lossy FEN conversion` rejects non-strictly-legal e.p.).
  - Tromp's `ChessPositionRanking` (`e7882b7`): `Ranking.hs:149-150,278-299` uses identical historical castling; while Tromp's ranker generates pseudo-legal adjacent-pawn e.p. candidates (`README.md:28`, `Ranking.hs:71,75,151-152,302-320`), his published 1M and 2M legal counts classify via `texelutil proofgame` (which rejects `491` non-strictly-legal e.p. positions in `Texel.out.94903` and `4` in `Texel.923` as `Lossy FEN conversion`), thereby estimating the exact same set $\mathcal{L}$.

### 0.2 Notation Summary
- $w_p, b_p$: numbers of White and Black pawns in position $x$ (including e.p. pawns when summing totals); $c = 32 - \text{men}(x)$ total captures; $q_w, q_b$ captured White/Black pawns ($q = q_w + q_b$); $W, B$ true promotion counts in a reaching game $G$; $W'(x), B'(x)$ position-computable lower bounds on $W, B$.
- $O(x)$: number of files holding at least one *opposing pair* (two pawns consecutive among pawns on that file, Black above White; Tromp's `mkOpps`, `Chess/Position.hs:117-120`).
- $U_{\text{cpr}}$ (size $N_{\text{cpr}}$), $U_{\text{head}}$ (size $N_{\text{head}}$), $\Delta U = U_{\text{head}} \setminus U_{\text{cpr}}$ (size $\Delta N = N_{\text{head}} - N_{\text{cpr}}$): urposition multisets of `Ranking.hs` and `CountChess.hs` (`e7882b7`); $m_{\text{cpr}}(x)$, $m_{\text{full}}(x)$: preimage multiplicities of $x$ in $U_{\text{cpr}}$ and $U_{\text{head}}$.

---

## Section 1: Introduction & Related Work

### 1.1 Motivation & Research Landscape
- **Outline points**:
  - Contrast Shannon's (1950) order-of-magnitude remark ($64!/(32!\,(8!)^2\,2^6) \approx 4.63 \times 10^{42}$, 32-man placements with no captures, promotions, or legality) and Allis's (1994) loose bound ($\le 5 \times 10^{52}$, guess $\approx 10^{50}$) with modern combinatorial upper bounds (Chinchalkar 1996, Entriken 2006–2007, Tromp `chess.html` and `ChessPositionRanking` 2021–2026) and retrograde proof-game Monte Carlo estimators (Tromp + Österlund 2022; Österlund `texel/doc/numlegal.md` 2026).
  - Note the computational complexity backdrop: generalized $n \times n$ retrograde chess legality is PSPACE-hard (Brunner, Demaine et al., 2020, arXiv:2010.09271), and in practice `texelutil` is the only published automated engine capable of disproving legality on unconstrained random positions (whereas composed-problem proof-game solvers such as Euclide, Natch, Jacobi, Popeye, and Retractor require a fixed move budget; `notes/literature.md`).
  - Note method comparators: Ishii & Tanaka (2024/2026, arXiv:2409.00129, 2604.06189) apply Tromp-style combinatorial ranking to Minishogi and Shogi ($(6.5506 \pm 0.0033) \times 10^{68}$, $3\sigma$ half-width $0.050\%$ from $\sim 5 \times 10^9$ draws), where drops enable short backward search to a king-only goal set; chess lacks drops, so classification throughput and soundness dominate.
  - Distinguish **diagrams without promotion** (Steinerberger 2015, Tromp `CountNoProms.hs` $2.89 \times 10^{39}$, Gourion 2022/2025 $\le 3.7422 \times 10^{37}$) and **ply-bounded exact counts** (Labelle / OEIS A083276, $n \le 11$, $a(11) = 726,155,461,002$, matching $D_1$'s e.p. rule) from **static tablebase counts** (Kryukov NULP / OEIS A318266, Syzygy, Nalimov, Lomonosov) and **exact reachability counts for $k$-man chess**.

### 1.2 Benchmark & Prior-Work Summary Table
*(Read provenance follows `notes/literature.md`, `notes/literature-counting.md`, and `notes/tablebase-counts.md`: `LOCAL` = directly read in `external/`, `FULL` = full text read, `SUMMARY` = fetch summary with long integers verified digit-by-digit, `ABSTRACT` = abstract only, `SECONDARY` = cited via other sources.)*

| Source | Year | Reported Figure | Kind & Epistemic Status | Object Counted | Provenance |
|---|---|---|---|---|---|
| Shannon (*Phil. Mag.*) | 1950 | $\approx 10^{43}$ ($4.6347 \times 10^{42}$, `COMPUTED`) | Remark (not a bound) | 32-man placements, no legality | `FULL` |
| Allis (PhD thesis) | 1994 | $\le 5 \times 10^{52}$; guess $\approx 10^{50}$ | Unproved bound + guess | Reachable positions | `FULL` (chess §) |
| Chinchalkar (*ICCA J.*) | 1996 | $1.77894 \times 10^{46}$ | Upper bound | Positions (STM, castling, e.p.) | `SECONDARY` + code `SUMMARY` |
| Tromp (`chess.html`) | ~2010 / ? | $4.519 \times 10^{46}$; $7.7288 \times 10^{45}$ | Upper bounds (latter self-declared unverifiable) | Positions | `SUMMARY` (L3 re-checked) |
| Tromp (`ChessPositionRanking`) | 2021–26 | $N_{\text{cpr}} = 8.7267 \times 10^{45}$; $N_{\text{head}} = 8.7279 \times 10^{45}$; 2M est. $(4.82193 \pm 0.02750) \times 10^{44}$ | Urposition count + `ESTIMATED` 95% CI | $D_1$ (via `texelutil`) | `LOCAL` (reproduced natively, `C6`, `C14`) |
| Österlund (`texel/doc/numlegal.md`) | 2026 | $4.823692 \times 10^{44}$, 95% CI $[4.819822, 4.827561] \times 10^{44}$ ($\pm 0.0802\%$) | `ESTIMATED` ($2.746 \times 10^{15}$ draws, $6.03 \times 10^6$ cand., $10^5$ Stage 2) | $D_1$ | `LOCAL` (recomputed, Session 1) |
| Gourion (*ICGA J.*; arXiv v2) | 2022/25 | $\le 3.7422 \times 10^{37}$ (conj. $1\text{--}3.5 \times 10^{37}$) | Upper bound + `CONJECTURED` | Diagrams without promotion | `FULL` (L3 re-checked) |
| Labelle / OEIS A083276 | to 2022 | $a(11) = 726,155,461,002$ | Exact (`n <= 11` plies) | $D_1$ positions after $n$ plies | `SUMMARY` |
| Kryukov NULP / OEIS A318266 | 2013–25 | $368,079$ (3-man); $4.238 \times 10^{14}$ (7-man) | Exact of **different** object | Static legality, $\le 16\times$ sym., static C, weak e.p. | `FULL` (`tablebase-counts.md`) |
| Lippold (Kaiserslautern; *ICCA J.*) | 1996/97 | Reachable vs static bounds for selected 3–4 man endgames | Partial reachability | No castling; adds capture/prom states | `FULL` (rendered PDF) |
| **This work** | **2026** | **$L \le 5.2776 \times 10^{45}$; $10^7$ pilot $4.8230 \times 10^{44} \pm 0.256\%$; $D_1(3) = 3,888,250$** | **`PROVEN` bound + audits + `ESTIMATED` pilot + `PROVEN`/`COMPUTED` exact $D_1(3)$** | **$D_1$** | **`CLAIMS.md` C1–C26** |

---

## Section 2: A Proven Upper Bound via Condition P and Bishop Square Colours (`C16`, `C19`)

### 2.1 Motivation: Closing the Proof Gap in Tromp's Construction
- Tromp's `CountChess.hs` (`e7882b7`) yields an exact integer count $N_{\text{head}} = 8,727,878,536,878,208,144,190,883,427,864,082,859,392,620,550 \approx 8.7279 \times 10^{45}$ (`COMPUTED`, `C6`), while `Ranking.hs` (`cpr`) omits some en passant pairs (`C6`, Section 3.4) and therefore no longer provides a construction-backed bound.
- Moreover, Tromp's opposing-pawn lemma previously rested only on informal code comments (*"a pawn can pass its original opposite if either captures or latter is captured"*). Strengthening the promotion lower bound (e.g., to track bishop square colours) requires a stronger statement—**Condition P**—because `CountChess.hs` guards depend on `wpx = np - wp - wproms` and `bpx = np - bp - bproms`.

### 2.2 Formal Proof of Condition P (`Theorem 1`, `C19`, `PROVEN`)

**Definition (Opposing-File Potential).** For any board position $x$ and file $f \in \{a,\dots,h\}$, let $S_f(x)$ be the sequence of pawns on $f$ ordered by rank. File $f$ is *opposed* ($I_f(x) = 1$) iff $S_f(x)$ contains two consecutive entries with a Black pawn directly above a White pawn (equivalently, as machine-checked over all $3^6 = 729$ single-file pawn patterns in `experiments/021-c19-independent-review/`, some Black pawn stands strictly above some White pawn on $f$). Let $O(x) = \sum_{f=a}^{h} I_f(x)$, matching Tromp's `mkOpps` (`Chess/Position.hs:117-120`).

**Lemma 1 (Opposing-File Potential Bound, `PROVEN`, `C19`).** *Let $G$ be any legal FIDE game from the standard starting position to position $x$, containing $c$ total captures and $q$ captures whose victim is a pawn (en passant included). Then*
$$O(x) \ge 8 - c - q.$$

*Proof Sketch (`experiments/019-condition-p/proof.md`):*
- Initially $O_0 = 8$ (each file holds Black on rank 7 and White on rank 2).
- Two single-file invariants govern updates to $S_f$:
  - **(R) Removal**: removing one pawn from $S_f$ changes at most $I_f$, lowering $O$ by at most $1$.
  - **(I) Insertion**: inserting one pawn into $S_f$ never lowers $I_f$ (if inserted between a consecutive Black-above-White pair, a White insertion pairs with the Black pawn above it, and a Black insertion pairs with the White pawn below it; otherwise the existing pair remains consecutive).
- Every legal FIDE move falls into one of 8 exhaustive cases, each lowering $O$ by at most $1 + [\text{victim is a pawn}]$ for captures and $0$ for non-captures:
  1. *Non-pawn quiet move or castling*: no pawn moves; $\Delta O = 0$.
  2. *Non-promoting pawn push (single/double)*: pawn stays on its file and crosses only empty squares, preserving $S_f$; $\Delta O = 0$.
  3. *Push-promotion*: a White pawn on rank 7 is strictly topmost on its file (no pawns on rank 8), so it is never the lower member of an opposing pair (nor, being White, the upper member); removing it changes nothing ($\Delta O = 0$; rank-2 Black promotion is symmetric).
  4. *Piece captures piece*: $\Delta O = 0 \le 1$.
  5. *Piece captures pawn*: one removal on one file; decrease $\le 1 \le 2$ by (R).
  6. *Non-promoting pawn captures piece*: removal on $f$ (decrease $\le 1$ by (R)) plus insertion on $f \pm 1$ (decrease $0$ by (I)); total decrease $\le 1$.
  7. *Capture-promotion*: pawn leaves rank 7/2 with $\Delta O = 0$ (as in Case 3), victim on rank 8/1 is not a pawn, no pawn inserted; decrease $0 \le 1$.
  8. *Pawn captures pawn (normal or en passant)*: modifies only files $f$ and $f \pm 1$; since $O = \sum I_f$ with $I_f \in \{0,1\}$, decrease $\le 2 = 1 + 1$.
- Summing over all plies of $G$ gives $O(x) \ge 8 - c - q$. $\square$

**Lemma 2 (Bookkeeping, `PROVEN`).** *If $G$ reaches $x$ with $W, B$ White and Black promotions and $w_p, b_p$ surviving pawns, then $q_w = 8 - w_p - W$, $q_b = 8 - b_p - B$, $q = q_w + q_b$, and $c = 32 - \text{men}(x)$.* *(Capturing a previously promoted piece increments $c$ while leaving $W, B, q, w_p, b_p$ unchanged.)* $\square$

**Theorem 1 (Condition P, `PROVEN`, `C19`).** *For every legal position $x \in \mathcal{L}$ and every legal game $G$ reaching $x$ with true promotion counts $W, B$, all three conditions of `CountChess.hs` (`e7882b7`) hold:*
- *(F) Army feasibility*: $w_p + W \le 8$ and $b_p + B \le 8$ (since $q_w, q_b \ge 0$).
- *(O) Opposing-pair lower bound*: $O(x) \ge \mathrm{minopp}(W, B) := \max\bigl(0,\; (w_p + W) + (b_p + B) - 8 - c\bigr)$ (substituting Lemma 2 into Lemma 1, with $O(x) \ge 0$).
- *(G) Unopposed-pawn guards*: $\mathrm{maxuwp}(W, B) := q_b + c - W \ge 0$ and $\mathrm{maxubp}(W, B) := q_w + c - B \ge 0$ (combining (O) with the pigeonhole bound $O(x) \le \min(w_p, b_p)$).

*Side-to-move involution*: `CountChess.hs` counts White-to-move urpositions and doubles the total (`:159`). Any legal Black-to-move position $x$ is covered via the injective colour-swap + vertical-mirror involution $\mathrm{flip}(x)$ (which maps $D_1$ castling and e.p. structures to White-to-move equivalents, preserves $O$ and $c$, swaps $(w_p, W) \leftrightarrow (b_p, B)$, and swaps light/dark square colours); Lemma 1 is applied to $x$ itself, so legality of $\mathrm{flip}(x)$ is never required. $\square$

**Corollary 1 (Monotonicity Under Valid Promotion Lower Bounds, `PROVEN`, `C19`).** *For any position-computable lower bounds $W'(x) \le W$ and $B'(x) \le B$, conditions (F), (G), and (O) relax monotonically: $w_p + W' \le w_p + W \le 8$, $\mathrm{maxuwp}(W', B') \ge \mathrm{maxuwp}(W, B) \ge 0$, and $\mathrm{minopp}(W', B') \le \mathrm{minopp}(W, B) \le O(x)$. Both Tromp's bound $\max(q-1,0) + \max(r_{\text{unfixed}} - (2-k_r),0) + \max(b-2,0) + \max(n-2,0)$ (where castling-fixed rooks are original under $D_1$, so the rook term equals $\max(r_{\text{total}}-2,0)$) and the bishop-colour refinement replacing $\max(b-2,0)$ by $\max(\ell_b - 1,0) + \max(d_b - 1,0)$ (one original light and one original dark bishop per side; bishops never change square colour) are valid.* $\square$

### 2.3 Exact Bishop-Square-Colour Enumeration (`Theorem 2`, `C16 + C19`)
- **Counting Method (`experiments/015-bishop-colour-count/count_bc.py`, exact integer arithmetic, `COMPUTED`)**:
  - Replaces $\max(b-2,0)$ by $\max(\ell_b - 1,0) + \max(d_b - 1,0)$ everywhere in `CountChess.hs` (`armies`, `maxuwp`/`maxubp`, `minopp`).
  - Tracks square colours with file index $f \in \{0,\dots,7\}$ (`a..h`) and rank $r \in \{1,\dots,8\}$ (`a1` dark, `h1` light; light iff $f + r$ is even, `count_bc.py:11`): per-file opposing-pair options record light-square counts for the two pawns and sandwiched squares; DP over 4 even + 4 odd files (3+3 with e.p.) enumerates opposing-pair structures; free pawns split by colour via binomials; non-pawn pieces place light bishops on light free squares ($F_L$), dark bishops on dark free squares ($F_D$), and remaining pieces anywhere, giving $\frac{(F_L)_{\mathrm{LB}}\,(F_D)_{\mathrm{DB}}\,(F - \mathrm{LB} - \mathrm{DB})_{\text{other}}}{\prod (\text{piece counts})!}$.
  - Castling configurations fix square colours (`e1/a1/h8` dark, `h1/a8/e8` light); the 14 e.p. placements partition into 2 parity classes of 7. WTM count is doubled by `flip` symmetry (which swaps light and dark squares).

**Theorem 2 (Exact Upper Bounds, `PROVEN` bounds + `COMPUTED` integers, `C16`, `C19`).**

| Construction / Rule | En Passant Tables | Exact Integer Count (`COMPUTED`) | Scientific / $\log_2$ | Ratio to `CountChess` (`e7882b7`) | Proven Upper Bound on $L$? |
|---|---|---:|---:|---:|---|
| Tromp (`Ranking.hs` / `cpr`) | `cpr` (omits 7 pairs) | `8,726,713,169,886,222,032,347,729,969,256,422,370,854,716,254` | $8.726713 \times 10^{45}$ | $0.999866$ | **No (by construction)** — omits $\Delta U$ (`C6`; still $\approx 18.09\times L$, `ESTIMATED`) |
| Tromp (`CountChess.hs` `e7882b7`) | `head` (complete) | `8,727,878,536,878,208,144,190,883,427,864,082,859,392,620,550` | $8.727879 \times 10^{45}$ | $1.000000$ | **Yes (`PROVEN`, `C19`)** |
| Tromp web page (undocumented) | — | `7,728,772,977,965,919,677,164,873,487,685,453,137,329,736,522` | $7.728773 \times 10^{45}$ | $0.885527$ | Self-declared unverifiable (`notes/literature.md`) |
| Bishop-colour (`cpr` tables) | `cpr` (omits 7 pairs) | `5,276,902,434,815,015,936,517,158,933,313,844,442,639,267,630` | $5.276902 \times 10^{45}$ | $0.604603$ ($0.604684$ of `cpr`) | **No** — 64 legal positions fall outside it (`C16`, V-H) |
| **Bishop-colour (`e7882b7` tables)** | **`head` (complete)** | **`5,277,601,197,936,340,248,908,216,947,114,238,374,379,880,006`** | **$5.277601 \times 10^{45}$ ($2^{151.887}$)** | **$0.604683$ ($-39.53\%$)** | **Yes (`PROVEN`, `C16 + C19`)** ($\approx 10.94\times L$, `ESTIMATED`) |

*(Note: The 64 legal positions outside the `cpr`-table bishop-colour space are 63 in the C6 slice plus `2NR2q1/2Qnnr1n/1B3k2/pPBB1b2/Q1Q5/Kp2rRN1/nP1N3P/1br5 w - a6`, `C16`. All ratio/logarithm checks logged in `experiments/032-writeup-checks/check_writeup_numbers_output.txt`.)*

### 2.4 Independent Verification & Cross-Model Audit of `C16` + `C19`
- **Arithmetic & Enumeration (`VERIFIED` by V-H, `experiments/007-spotchecks/H-session3/`)**:
  - Vandermonde self-check in `count_bc.py` reproduces both Tromp totals digit-for-digit (`COMPUTED`).
  - Independent exact recount by **V-H** using a different decomposition (per-file generating functions, all 14 e.p. placements, Black to move computed directly) matches all four totals digit-for-digit, all $16 \times 2$ WTM cases, and Tromp's 18 published case values (`COMPUTED`).
  - Monte Carlo cross-checks via independent multiplicity code paths: $5.269658 \times 10^{45}$ ($95\%$ CI $[5.261271, 5.278045] \times 10^{45}$, Tromp 1M sample) and V-H's fresh 1M uniform ranks $5.274840 \times 10^{45}$ ($95\%$ CI $[5.266457, 5.283223] \times 10^{45}$, $0.48\;\text{SE}$ from exact `N_BC_cpr`; `ESTIMATED`).
  - Zero exclusions across all `113,466` proven-legal positions (Tromp `112,754`, 1k pilot `50`, 10k pilot `573`, $\Delta U$ `89`), both under bishop-colour lower bounds and under actual proof-game promotion counts (`COMPUTED`).
- **Proof Audit & Counterexample Searches (`VERIFIED` by V-I, `experiments/007-spotchecks/I-session4/`, + Session-5 Cross-Model Review, `experiments/021-c19-independent-review/`)**:
  - **V-I** audited `proof.md` (minor clarifications applied: line citations, `flip` step, original-rook castling justification, army ranges, `max(0,·)`), machine-checked Lemma 1 over all two-file pawn patterns, verified the `e7882b7` e.p. tables complete (and `Ranking.hs` failing 182 times), verified `count = Σ_x m'(x)`, and ran counterexample searches over $100,000$ capture/promotion-biased games, $20,000$ e.p.-biased games ($74.3\text{M}$ all-legal moves), all 5-ply games ($5.07\text{M}$), depth-4 trees ($12.4\text{M}$), and Tromp's corpus ($19.4\text{M}$ plies; lead also checked all $113,466$ proof games = $19.5\text{M}$ plies / $1.0\text{M}$ promotions): **0 violations** (`COMPUTED`).
  - **Session-5 Cross-Model Review** (Gemini, `experiments/021-c19-independent-review/`, verdict `SOUND`; qualified per Session 6 `024` §1(d) as a step-by-step prose check plus fresh clean-room search by the Session-5 lead, not a separate subagent): exhaustively verified all $729$ single-file patterns, all $6,561$ joint e.p. patterns $\times 2$ parities, all $1,195,447$ surviving army summaries (`max_total_pcs = 28 <= 28`), and $10,600$ adversarial games ($1,258,721$ plies, $2,724,354$ all-legal-move checks, $19,168$ promotions, $15,852$ captured promoted pieces, $4,466$ strict $D_1$ e.p. positions, $352,586$ full coverage + `flip` checks): **0 violations** (`COMPUTED`). *Limitation explicitly retained*: the "covers" equivalence with `CountChess.hs:59-87` rests on code reading + V-I's identity check, not a mechanized formal proof of the Haskell binary.

### 2.5 Why Shrinking the Space Barely Helps Sampling (`C15`, `C17`, plus `C1`–`C5` summary)
- **Marginal illegality-cause shares in Tromp's 1M sample (`C15`, `COMPUTED`/`ESTIMATED`, $\pm 0.001$ at 95%, `VERIFIED` by V-H for `adjK`, `ntmChk`, `#checkers`, `tm3`, and `budColour` [$39.33\%$]; the remaining six rules' shares were not independently recomputed)**: side not to move in check **$73.94\%$** ($57.26\%$ local pawn/knight/adjacent checker; $16.68\%$ distant sliders only), bishop-colour budgets **$39.33\%$** ($39.68\%$ with trapped original bishops), triple+ check **$12.32\%$**, adjacent kings **$10.25\%$**, 1-ply no last move $5.91\%$, pawn-file capture budget $3.33\%$, Tromp illegal double checks $2.81\%$, corner bishop (`C1`) $0.84\%$, illegal e.p. $0.54\%$. Only **$8.26\%$** survives all cheap rules ($5.60\%$ legal + $2.66\%$ hard illegal rejected only by `texel`, of which $2.06\%$ is `"No proof kernel"`).
- **Variance-vs-CPU tradeoff (`C17`, `PROVEN` algebra + `ESTIMATED` model, arithmetic `VERIFIED` by V-H)**: Relative variance per raw draw in Tromp's space is $17.05$ ($1.02 \times 10^8$ draws match Österlund's CI; $9.16 \times 10^8$ give a $3\times$ narrower sampling CI). Exact exclusion of a sound rule changes variance per raw draw by $(1-f)\,\mathrm{Var}(w \mid S')/\mathrm{Var}(w)$: **$0.962$** for bishop colours, $0.834$ for side-not-to-move in check, $0.349$ for all static rules combined. With a microsecond sampler ($0.01\;\text{ms}$/draw) and Stage 1 at $\sim 20.9\;\text{ms}$ on the $8.26\%$ survivors, exact bishop-colour sampling saves only **$5\%$** CPU (and exact check-free sampling only $18\%$), whereas replacing a $2.2\text{--}6.3\;\text{ms}$ unranker with a microsecond sampler cuts CPU $2.2\text{--}4.6\times$. Thus exact enumeration pays off primarily for **rigorous upper bounds**, whereas **sampler + Stage-1 throughput** drives Level-2 estimation.
- **Brief note on auxiliary legality & pawn-structure lemmas (`C1`–`C5`, `PROVEN` + `VERIFIED`)**: Corner bishop blocked by unmoved home pawn (`C1`: `(bBh8, bPg7)` and 3 symmetries; $O(1)$ test catching $2.36\%$ of `Legality.hs`-surviving illegals with $0/112,754$ false rejections); constructive refutations showing all 8 White pawns on rank 7 and all 8 Black pawns on rank 2 are simultaneously reachable (`C2`, 159-ply game), 7 pawns per colour in `a..d` is the exact simultaneous maximum (`C4`, 132-ply game + impossibility proof for 8/colour), and 6 White pawns on one file is reachable (`C5`, 67-ply game); and the sharp capture-parametrized crossing/inversion bounds $W_{>r} + B_{\le r} \le 8 + c_p$, $k_{\text{inv}} \le c_p$ (`C3`, subsumed by Tromp's `minopp` once weakened to total captures $c$).

---

## Section 3: Soundness Audit of Existing Estimators (`C6`, `C7`, `C9`–`C12` + Upstream Confirmation)

### 3.1 Two Constructive Stage-1 Soundness Bugs in `texelutil proofgame -f` (`C9`, `C10`)
Österlund's two-stage estimator (`external/texel/doc/numlegal.md`, `estimator.tex`) filters $6.05 \times 10^7$ `rndfen` positions through Stage 1 (`texelutil -j 16 proofgame -f`), discarding $54,507,525$ `illegal:` verdicts and subsampling $10^5$ of the $6,030,640$ `unknown:` candidates for Stage 2. Unbiasedness requires that Stage 1 **never** mark a legal position `illegal:`. We prove via verified constructive games that `texelutil` at `b1883f8` violates this assumption in two independent ways (`VERIFIED` by V-E, `experiments/008-texel-false-rejections/`):

1. **Bug 1 (`C9` — Missing en passant predecessor, `PROVEN` + `COMPUTED`)**:
   - *Mechanism*: `ProofGame::computeLastMoves` (`lib/texelutillib/pg/proofgame.cpp:149,180`) calls `RevMoveGen::genMoves(..., includeAllEpSquares = false)`. The reconstructed predecessor before the last move therefore omits any en passant square unless the last move itself was an e.p. capture. When the preceding move was a forced double pawn push leaving a legal e.p. capture, `texelutil` tests the wrong predecessor, proves it illegal recursively, and rejects the only candidate last move.
   - *Constructive Witness (`PROVEN`, 61 plies, replayed in `python-chess 1.11.2`)*:
     `1. e4 f5 2. e5 Nf6 3. Nc3 Nd5 4. Nxd5 Nc6 5. Ne3 Nb8 6. Nxf5 Nc6 7. Nd4 Nb8 8. f4 Nc6 9. f5 Nb8 10. f6 Nc6 11. g4 Nb8 12. g5 Nc6 13. g6 Nb8 14. Ne6 Nc6 15. Nxd8 Nb8 16. Ne6 Nc6 17. Nxf8 Nb8 18. Ne6 Nc6 19. Nc5 Nb8 20. Na4 Nc6 21. Nb6 Nb8 22. Nxc8 Nc6 23. Nb6 Nb8 24. Nd5 Nc6 25. Nf4 Nb8 26. Ne6 Na6 27. Ke2 Nb8 28. Kd3 Na6 29. Kc4 Nc5 30. Kxc5 d5 31. f7+`
     $\to$ `r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -`.
     Unmodified Stage 1 outputs: `illegal: No possible last move, all moves rejected`.
2. **Bug 2 (`C10` — Unforced irreversible last move assumed, `PROVEN` + `COMPUTED`)**:
   - *Mechanism*: Stage 1 (`proofgamefilter.cpp:279`) calls `ProofGame` with `useNonForcedIrreversible = true`. When $\ge 2$ irreversible last moves survive and no quiet last move is valid, `computeLastMoves` (`proofgame.cpp:257-263`) assumes the first generated move (captured-piece order `Q, R, B, N, P`). Introduced in code at commit `389fb67` (2022-01-20; renamed `useNonForcedIrreversible` in `d7ac766`, 2022-01-27), and described in `doc/proofgame.md` (since its initial commit `bfa470d`, 2022-04-02) only as an A* search heuristic—never as a soundness assumption for Stage-1 `illegal:` verdicts—in Stage 1 a wrong guess turns into a false `illegal:` verdict.
   - *Constructive Witness (`PROVEN`, 79 plies ending `40. exf7#` capturing a knight, replayed in `python-chess 1.11.2`)*:
     `1. e3 f5 ... 39. Ng8 Nf7 40. exf7#` (full 79-ply SAN in `experiments/008-texel-false-rejections/README.md`)
     $\to$ `r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -`.
     `texelutil` assumes `e6xf7` captured a **queen** and outputs: `illegal: No proof kernel forced: wxLB`.

- **Controlled Switch Isolation (`COMPUTED`, `D4`, `texel_session2b_v3.patch`)**: Environment switches `TEXEL_PATCH_EP` (`includeAllEpSquares = true`) and `TEXEL_PATCH_NFI` (`useNonForcedIrreversible = false`), both off by default, reproduce original `b1883f8` with neither set and independently flip exactly the corresponding witness from `illegal:` to `unknown:`.

| Binary / Env Switches | `C9` EP Witness (`61` plies) | `C10` NFI Witness (`79` plies) |
|---|---|---|
| Unmodified `b1883f8` / patched (no switch) | `illegal: No possible last move, all moves rejected` | `illegal: No proof kernel forced: wxLB` |
| `TEXEL_PATCH_EP=1` only | **`unknown:`** | `illegal: No proof kernel forced: wxLB` |
| `TEXEL_PATCH_NFI=1` only | `illegal: No possible last move, all moves rejected` | **`unknown:`** |
| Both `TEXEL_PATCH_EP=1` + `TEXEL_PATCH_NFI=1` | **`unknown:`** | **`unknown:`** |

### 3.2 Third Stage-1 Caveat: Tied Promotion Counts in `ProofKernel` (`C12`)
`ProofKernel::PawnColumn::computeGoalData` (`proofkernel.cpp:376-389`) stores `nProm = -1` for a *tied* file state where no single offset of the goal pawns simultaneously maximizes both White's and Black's available promotions (`192` of `260,100` table entries, independently enumerated by V-G). Two sites read `nProm`: `isGoal` (`:512`, rejecting any tied file) and `genMoves` (`:737`, skipping "pawn takes piece promoted on this file" while tied).
- **Theorem 3 (`C12(a)`, `PROVEN`, `VERIFIED` by V-G)**: *In Stage 1, rejecting tied files in `isGoal` (`proofkernel.cpp:512`) is provably exact.*
  - *Proof Sketch*: (1) Any file offset $o$ that is *complete* (every surplus pawn promotes: all pawns below the window Black, all above White) uniquely dominates every other offset (another matching offset $o' < o$ with more White promotions forces the White run from the top into window $o$, contradicting matching colour patterns; $o' > o$ symmetric). Thus no tied file is complete. (2) At every Stage-1 goal leaf (`remainingMoves = 0`, with negative counts rejected by `goalPossible()` after `initSearch1`), remaining material equals goal material, forcing $\text{promotions needed} \ge \text{surplus pawns} = \sum_f \text{surplus}_f \ge \sum_f \text{available}_f$, so every file must be complete. Hence no exact multi-offset test can ever accept a tied file at a Stage-1 leaf. $\square$ *(Caveat noted by V-G: covers Stage 1, not the `findAll()` debug path which skips `goalPossible()`.)*
- **Computational Corroboration & Move Generation (`C12(b)`, `COMPUTED`, `VERIFIED` by V-G)**: An over-generous `max` switch (`TEXEL_PATCH_PROM`) released `222` of Tromp's `77,670` texel-illegal positions (which would have implied a $+9.4 \times 10^{41} = 0.19\%$ worst-case uncertainty), solely because `max` allowed a tied file to promote for both colours simultaneously: the exact multi-offset goal test (`TEXEL_PATCH_PROM_EXACT`) accepted **`0 / 462,970`** tied goal tests (vs `45,404` for `max`) and released `0 / 222`. Running Stage 1 with all four fixes active (`_EP`, `_NFI`, `_PROM_EXACT`, `_PROM_GEN`) still rejects `77,670 / 77,670` Tromp texel-illegal positions (byte-identical to C9/C10-only), plus all `234` $\Delta U$, `29` 1k-pilot, and `268` 10k-pilot texel rejections. *(Untested caveat: `:737` also skips `243,728` "no matching offset" `nProm = -1` entries.)*

### 3.3 Zero-Event Bias Bound on Österlund's Estimate (`C11`) & Upstream Confirmation
- **Zero-event empirical audit (`COMPUTED`, `VERIFIED` by V-E & V-G)**:
  - Unmodified Stage 1 (`b1883f8`) rejects **`0 / 112,754`** Tromp proven-legal positions (`112,754 unknown:`).
  - Patched Stage 1 (all four switches `EP`, `NFI`, `PROM_EXACT`, `PROM_GEN`) releases **`0 / 77,670`** Stage-1 rejections from Tromp's 2M sample (the remaining `23` of `77,693` are Tromp's hand-proved illegals, which unmodified Stage 1 also leaves `unknown:`), and `0` rejections across our $10,000$-draw $\Delta U$ (`234`), 1k-pilot (`29`), and 10k-pilot (`268`) corpora.
- **Joint $95\%$ Bias Bound (`C11`, `ESTIMATED`, `VERIFIED` by V-E)**: From zero events in $2,000,000$ uniform draws from $U_{\text{cpr}}$ ($\alpha = 0.025 \implies \le 1.61 \times 10^{40}$) and $10,000$ uniform draws from $\Delta U$ ($\alpha = 0.025 \implies \le 4.30 \times 10^{38}$), the set $R$ of legal positions lost to `C9`, `C10`, and `C12(b)` satisfies:
  $$|R| \le 1.65 \times 10^{40} \quad \text{(joint } 95\% \text{ confidence; point estimate } 0\text{)},$$
  corresponding to **$\le 0.0034\%$** of Österlund's $4.823692 \times 10^{44}$ and **$\le 4.3\%$** ($4.27\%$) of his $95\%$ CI half-width ($3.869557 \times 10^{41}$). Thus Österlund's benchmark stands as published up to this bound (under stated assumptions; see Section 6).
- **Upstream Confirmation (`COMPUTED` from GitHub API, `experiments/028-side-research/upstream_github_20261206.txt`)**:
  - Issue `peterosterlund2/texel#10` (*"proofgame -f stage 1 can reject legal positions (missing e.p. predecessor; assumed unforced capture)"*, `https://github.com/peterosterlund2/texel/issues/10`, state `open`) was filed by `camerononggg` on `2026-12-04T13:27:35Z`.
  - On `2026-12-05T13:10:27Z` (comment ID `7438524486`, `author_association: OWNER`), Peter Österlund (`peterosterlund2`) replied verbatim:
    > *"Thanks, this is much appreciated.*
    >
    > *I can confirm that these are bugs and that the 2M sample is unaffected. I will also check my `rndfen` sample before pushing the fixes."*
  - As of `2026-12-06T06:16:37Z`, `peterosterlund2/texel` `master` remains at `b1883f8ddf` (`2026-09-19T22:26:54Z` / `2026-09-26T08:07:01Z`, *"Document estimation of number of legal chess positions"*); upstream fixes have not yet been pushed.

### 3.4 Quantifying Tromp's `Ranking.hs` En Passant Omission Bias (`C6`, `C7`)
- **Upstream Context & Mechanism (`PROVEN` + `COMPUTED`, `C6`, `VERIFIED` by V-C, V-D, V-A)**:
  - Issues `#927` and `#928` (`MichaelSpece`, 2026-08-11, open) and PR `#929` (`iQodeIT`, 2026-08-12/13, open/unmerged) previously reported that `cpr` (`Ranking.hs`) omits some legal e.p. positions and over-reports multiplicities; Tromp congratulated the reporter on winning the `$256` bounty on `#927` (payment not visible), ruled `#928` the same root cause, and updated only `CountChess.hs` in commit `e7882b7` (2026-09-29), raising $N$ by $\Delta N = 1,165,366,991,986,111,843,153,458,607,660,488,537,904,296$ ($+0.013354\%$), while `Ranking.hs`, `README.md`, and `estimate.pl` remained at $N_{\text{cpr}}$.
  - Exact cause (`PROVEN`): For WTM with capturing pawn on rank 5 of $w_f$ and pushed pawn on rank 5 of $b_f$ (BTM symmetric), `Ranking.hs` (`epRCase`, `:363-367`) enumerates only pairs using the fixed e.p. pawns—`(7,5),(6,5)` on $w_f$ and `(5,4),(5,3),(5,2)` on $b_f$—omitting 4 non-e.p. pairs on $w_f$ (`(7,6),(4,3),(3,2),(4,2)`) and 3 on $b_f$ (`(4,3),(3,2),(4,2)`). Both unrankability ($m_{\text{cpr}} = 0$) and wrong multiplicity ($0 < m_{\text{cpr}} < m_{\text{full}}$) occur iff `minOpp` selections require an omitted pair (possible for $\mathrm{minOpp} \in \{1,\dots,7\}$, never $8$). Independent 10-ply legal witness: `1. d4 e5 2. Nf3 Nc6 3. Ng1 e4 4. Nf3 Ne5 5. dxe5 d5` $\to$ `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6` ($m_{\text{full}} = 1$, $m_{\text{cpr}} = 0$; crashes `cpr rank` in `unplaceOpp`).
- **Exact Unbiased Bias Decomposition & Quantification (`PROVEN` formula + `COMPUTED`/`ESTIMATED`, `C7`, `VERIFIED` by V-A)**:
  - Tromp's estimator draws $X \sim \mathrm{Unif}(U_{\text{cpr}})$ and weights by $N_{\text{cpr}} / m_{\text{full}}$, giving $\mathbb{E}[Y_{\text{Tromp}}] = L - B$ where
    $$B = \sum_{x \in \mathcal{L}} \frac{m_{\text{full}}(x) - m_{\text{cpr}}(x)}{m_{\text{full}}(x)} = \underbrace{\sum_{x \in \mathcal{L},\, m_{\text{cpr}}=0} 1}_{B_{\text{omit}}} + \underbrace{\sum_{x \in \mathcal{L},\, 0 < m_{\text{cpr}} < m_{\text{full}}} \frac{m_{\text{full}}-m_{\text{cpr}}}{m_{\text{full}}}}_{B_{\text{mult}}} = \Delta N \cdot \mathbb{E}_{Z \sim \mathrm{Unif}(\Delta U)}\!\left[\frac{\mathbf{1}_{P(Z)\in\mathcal{L}}}{m_{\text{full}}(P(Z))}\right].$$
  - Direct uniform sampling of $10,000$ draws from $\Delta U$ (seed `tromp-ep-delta-slice-10k-v1`): `9,677` statically illegal, `323` sent to `texelutil` $\to$ **`89` legal** (`57` with $m_{\text{cpr}}=0$, `32` with $0 < m_{\text{cpr}} < m_{\text{full}}$; `89/89` proof games replayed in `python-chess`), `234` illegal (all `234` still rejected under C9/C10/C12 patches), `0` unknown (`COMPUTED`).
  - **Measured Bias (`ESTIMATED`)**: $B_{\text{omit}} = 6.64 \times 10^{39}$ ($\text{SE}\;8.8 \times 10^{38}$), $B_{\text{mult}} = 1.53 \times 10^{39}$ ($\text{SE}\;2.8 \times 10^{38}$), total **$B = 8.18 \times 10^{39}$ ($\text{SE}\;9.2 \times 10^{38}$)**, i.e., **$+0.0017\%$** of $L$ ($0.30\%$ of Tromp's 2M half-width). Naive rescaling by $N_{\text{head}}/N_{\text{cpr}}$ would overstate the bias $\sim 8\times$ because $\Delta U$ has a $\sim 7.9\times$ lower weighted legal rate.
  - **Corrected Tromp Estimates (`ESTIMATED`, `C7`)**: 1M#1: $4.790900 \times 10^{44} \pm 3.877 \times 10^{42}$; 1M#2: $4.853122 \times 10^{44} \pm 3.900 \times 10^{42}$; **Combined 2M: $4.822011 \times 10^{44}$, $95\%$ CI $[4.794514 \times 10^{44}, 4.849508 \times 10^{44}]$** (published $4.82193 \times 10^{44} \pm 2.74973 \times 10^{42}$). This quantitatively validates Tromp's remark on `#927` and provides the exact $B_{\text{omit}}$ correction for unbiased $m_{\text{cpr}}$-weighted sampling in $U_{\text{cpr}}$.

---

## Section 4: Independent Two-Phase Estimation Pipeline, Sound Stage-2 Protocol, and $10^7$-Draw Pilot (`C8`, `C13`, `C14`, `C18`, `C21`–`C23`, `C25`, `C26`)

### 4.1 Native Exact Candidate Generator (`cprgen`, `C14`, `C18`)
- **Reference Baseline (`C14`, `COMPUTED`, `VERIFIED` by V-H)**: Native GHC 9.8.4 builds of Tromp's `cpr` and `legal` (`e7882b7`) reproduce his golden files byte-for-byte (`sortedRnd{100,1k,10k,100k}` unrank/rank/legal and both `100kLegal` and `1mLegal` rank$\to$unrank round trips: $1,000,000/1,000,000$ lines, SHA-256 equal).
- **Native Generator `cprgen` (`C18`, `COMPUTED`, `VERIFIED` by V-J)**: Single-file C++17 exact reimplementation of `Ranking.hs` using overflow-checked 192-bit (3×64-bit) arithmetic and $\approx 34 \times 10^6$ prefix-sum entries (built in $1.6\;\text{s}$, $\sim 0.8\text{--}1\;\text{GB}$ RAM), coupled with `xoshiro256**` seeded by `splitmix64` (independent $2^{128}$-step `jump()` per chunk, matrix-power `PROVEN` by V-J) and exact 153-bit rejection sampling (acceptance $0.764$), plus our 9 first-match sound cheap pre-filters (`ntmChk`, `adjK`, `budTrapped` [subsuming `budColour`], `tm3`, `trompDbl`, `retro1`, `pawnCap`, `cornerB`, `epBad`), outputting both $m_{\text{full}}$ and $m_{\text{cpr}}$.
- **Equivalence & Speed (`COMPUTED`)**: Matches Tromp's golden unranks on `1,111,100` lines (`100..1m`), matches native `cpr.exe unrank` on `2,212` pilot ranks (V-J), matches the 17-column feature table `feat1m.tsv.gz` on all $10^6$ rows (SHA-256 `6b0d42cb...`) and on `54,366` fresh draws (`0` disagreements, V-J). Single-thread speed: **$9.3\;\mu\text{s}$/draw** ($\sim 107,000$ draws/s/thread: $8.6\;\mu\text{s}$ sample+unrank, $0.65\;\mu\text{s}$ rules; $583,000$ draws/s on 12 threads; $250\text{--}700\times$ faster than the Node port), making generation $\approx 0.5\%$ of total pipeline CPU. *(Small empirical observation, `CONJECTURED` cause: survivor share is $0.083313$ in our 4M draws, $0.083525$ in V-H's 1M, and $0.0831706$ in the $10^7$ pilot vs $0.082606$ in Tromp's 1M sample, $\approx 2.7\;\text{SE}$ low—chance or `random-1.1` non-uniformity; does not affect our estimates.)*

### 4.2 Unbiased Two-Phase Horvitz–Thompson Estimator & Partial Identification (`C21`, `C25`)
Given $n$ uniform draws from $U_{\text{cpr}}$ (size $N = N_{\text{cpr}}$), let $C$ be the candidates surviving the cheap rules and C9/C10-patched Stage 1 (`TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`), and let $S_2 \subseteq C$ be an independent $\mathrm{Bernoulli}(\pi)$ Stage-2 subsample (deterministic SHA-256 hash). Let $y_i = \mathbf{1}_{i \in \mathcal{L}}$ and $m_i = m_{\text{cpr}}(i)$.
- **Point Estimator (`PROVEN` unbiased by V-J)**:
  $$\hat{T} = \sum_{i \in C} \frac{1}{m_i} - \frac{1}{\pi} \sum_{i \in S_2,\, y_i = 0} \frac{1}{m_i}, \qquad \hat{L} = \frac{N}{n}\hat{T} + \hat{B}_{\text{omit}},$$
  where $\hat{B}_{\text{omit}} = 6.64 \times 10^{39}$ ($\text{SE} = 8.8 \times 10^{38}$, `C7`).
- **Variance Estimator (`PROVEN` by V-J; simulated 95% CI coverage $0.945\text{--}0.96$)**:
  $$\widehat{\mathrm{Var}}(\hat{L}) = \underbrace{\frac{N^2}{n}\,\widehat{\mathrm{Var}}(z)}_{\text{Phase 1}} + \underbrace{\left(\frac{N}{n}\right)^2 \frac{1-\pi}{\pi^2} \sum_{i \in S_2,\, y_i=0} \frac{1}{m_i^2}}_{\text{Phase 2}} + \mathrm{SE}(\hat{B}_{\text{omit}})^2,$$
  where $z = y/m$ on candidates and $0$ on rejected draws, and Phase-1 variance is estimated from observed data via $\hat{Q} = \sum_{i \in C} \frac{1}{m_i^2} - \frac{1}{\pi}\sum_{i \in S_2,\, y_i=0} \frac{1}{m_i^2}$ and $\widehat{\mathrm{Var}}(z) = \frac{n}{n-1}\!\left(\frac{\hat{Q}}{n} - \left(\frac{\hat{T}}{n}\right)^2\right)$ (`experiments/018-big-run/estimate.py:49-62`).
- **Conservative Partial Identification for Unknowns**: Unresolved Stage-2 positions are **never dropped**. Counting all unknowns as illegal produces $(\hat{L}_{\text{low}}, \mathrm{SE}_{\text{low}})$ and counting them as legal produces $(\hat{L}_{\text{high}}, \mathrm{SE}_{\text{high}})$; the reported $95\%$ interval is $[\hat{L}_{\text{low}} - 1.959964\,\mathrm{SE}_{\text{low}},\; \hat{L}_{\text{high}} + 1.959964\,\mathrm{SE}_{\text{high}}]$.

### 4.3 Diagnosis of the Stage-2 `TEXEL_PATCH_NFI` Artifact & Settled $10^7$-Draw Pilot (`C21`, `C22`, `C23`)
- **Initial $10^7$-Draw Pilot (`C21`, `VERIFIED` by V-J)**: Pre-registered (`pilot.json`, `seed = 20261204`), $10^7$ draws yielded `831,706` rule survivors ($8.317\%$), `267,680` Stage-1 `illegal:`, and `564,026` candidates ($5.640\%$). The $\pi = 0.005$ Stage-2 sample (`2,851` positions) produced `2,827` legal (all replayed in `python-chess`), `0` illegal, and **`24` unresolved (`0.842%`)** after 6 retry seeds, giving a conservative interval $[4.763805 \times 10^{44}, 4.835884 \times 10^{44}]$ ($1.50\%$ wide; relative variance per draw $16.92$, matching `C17`'s predicted $17.05$). As `C22` established, leaving $0.82\%$ of weight unresolved would cap any larger run at $\approx 0.88\%$ width ($5.5\times$ wider than Österlund) regardless of $n$.
- **Root Cause (`C23`, `COMPUTED`, `VERIFIED` by V-K1)**: All `23/24` positions failing with `"No possible last move, all moves rejected"` were in check with **only capture reverse moves** (0 quiet reverse moves). Setting `TEXEL_PATCH_NFI=1` during Stage 1 *and* Stage 2 (and forwarding Stage 1's `extKernel`) prevented `computeLastMoves` from unmaking one capture before calling `ProofKernel`; `extKernel` and `path:` therefore consumed all `caps = 32 - men` captures (`rem_caps = 0`), causing `computeProofGame` to fail deterministically on every retry seed.
- **Automatic Settlement of `23/24` (`C23`, `COMPUTED`, `VERIFIED` by V-K1)**: Running Stage 2 (`texelutil -j 1 proofgame -f -o`) from **bare FENs** with `TEXEL_PATCH_EP=1` and **`TEXEL_PATCH_NFI` unset** (default seed, $300\;\text{s}$ cap) proved all **`23/23`** capture-only-last-move unknowns legal automatically (median $11.7\;\text{s}$, max $228.2\;\text{s}$, 0 retries; all 23 proof games independently replayed in `python-chess 1.11.2`).
- **Illegality Proof of Position `#13` (`C23`, `PROVEN`, `VERIFIED` by V-K1 & Session-6 Audit `024`)**:
  - *Position*: `4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -` ($m_{\text{cpr}} = m_{\text{full}} = 3$).
  - *Proof Sketch (`experiments/022-pilot-unknowns/pos13_illegality_proof.md`)*:
    1. *Accounting*: White has 15 men ($c_B = 1$, $W \ge 3$, $q_w \le 1$); Black has 13 men ($c_W = 3$, two light-squared bishops `bg8`, `bh3` forcing $B \ge 2$, $q_b \le 1$).
    2. *`bh3` entry inequality*: White's `Pg2` is unmoved on every ply $0\dots T$, so `bh3` could only enter `h3` via `g4` before `pg4` settles on `g4`, yielding $t_B < t_{g4}$ (and `h3` stays occupied from $t_B$ onward).
    3. *Local opposing-file potential*: Summing Lemma 1's per-file bound over a file subset $S$ gives $\Delta_S(m) \le [\text{capturer pawn on } S] + [\text{victim pawn on } S]$ per capture. Because $O_{\{b,c,d,e\}}(T) = 0$ (requiring drop 4), $O_{\{b,c,d\}}(T) = 0$ (drop 3), and $O_{\{b,c,d,h\}}(T) = 0$ (drop 4, with `h` disconnected from `{b,c,d}`), exhaustive case analysis (Cases A, B1–B4, C1–C2) forces the unique `g`/`h` pawn history (*): `g7 -> g4` (0 caps), `h2 -> g5` (1 cap `h -> g`), and `h7` descending `h3 -> h2` to promote on rank 1.
    4. *Temporal cycle*: `h7` must vacate `h3` before $t_B$ ($t_{h3\to h2} < t_B$); `h2` must vacate file `h` before `h7` reaches `h2` ($t_{h2} < t_{h3\to h2}$); `g7` must already stand on `g4` before `h2` captures onto `(g, r)` with $r \le 5$ ($t_{g4} < t_{h2}$). Chaining yields $t_{g4} < t_{h2} < t_{h3\to h2} < t_B < t_{g4}$, contradiction. $\square$
  - *Exhaustive Corroboration & Positive Controls (`COMPUTED`)*: `prove_pos13_exact.py` enumerates all feasible pawn-file histories (`42/42` without `bh3` satisfy (*), `0/42` survive with `bh3`); V-K1's clean-room chronological DFS (`7,831,887` nodes, `40,553` sequences) finds `40,553/40,553` feasible without `bh3` and **`0/40,553`** with `bh3`. Moving `bh3` to any of three other light squares (`e2`, `f1`, `d1`) produces `texel`-proven legal games (`150`, `142`, `154` plies, replayed in `024`), each realizing Configuration (*).
- **Stage-2 Unresolved Rate Reduction & Settled Estimate (`C23`, `ESTIMATED`, `VERIFIED` by V-K1)**: Unresolved rate drops **$24\times$**, from $24/2,851 = 0.842\%$ to **$1/2,851 = 0.035\%$** (consistent with Österlund's $17/100,000 = 0.017\%$, exact Poisson $p = 0.38$).

#### Table: Progressive Independent Estimates in Tromp's Space (`C8`, `C13`, `C21`, `C23`, `C25`) vs Benchmarks (`ESTIMATED`)

| Run / Benchmark | Draws $n$ | Candidates / Stage 2 | Legal / Ill. / Unk. (S2) | Point Estimate $L$ ($\times 10^{44}$) | $95\%$ CI / Interval ($\times 10^{44}$) | Full Width / Half-Width | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| Österlund (`numlegal.md`) | $2.746 \times 10^{15}$ | $6.03 \times 10^6$ / $10^5$ | $99,983 / 17 / 0$ | $4.823692$ | $[4.819822,\; 4.827561]$ | $0.1604\%$ ($\pm 0.0802\%$) | Benchmark (`LOCAL`) |
| Tromp 2M (C7 corrected) | $2 \times 10^6$ | $190,447$ / all | $112,754 / 77,693 / 0$ | $4.822011$ | $[4.794514,\; 4.849508]$ | $1.140\%$ ($\pm 0.570\%$) | `VERIFIED` (V-A) |
| Our 1k pilot (`C8`) | $10^3$ | $79$ / all | $50 / 29 / 0$ | $4.319723$ | $[3.149044,\; 5.490402]$ | $\pm 27.1\%$ | `VERIFIED` (V-B) |
| Our 10k pilot (`C13`, S3) | $10^4$ | $842$ / all | $573 / 268 / 1$ | $[4.888414,\; 4.897141]$ | $[4.497266,\; 5.288620]$ | $16.2\%$ (low $\pm 8.0\%$) | `VERIFIED` (V-F, V-H) |
| Our $10^7$ pilot (`C21`, initial) | $10^7$ | $564,026$ / $2,851$ | $2,827 / 0 / 24$ | $[4.784024,\; 4.823586]$ | $[4.763805,\; 4.835884]$ | $1.50\%$ | `VERIFIED` (V-J) |
| Our $10^7$ pilot (`C23`, auto-only) | $10^7$ | $564,026$ / $2,851$ | $2,850 / 0 / 1$ | $[4.823004,\; 4.823586]$ | $[4.810653,\; 4.835884]$ | $0.523\%$ | `VERIFIED` (V-K1) |
| **Our $10^7$ pilot (`C23`, settled)** | **$10^7$** | **$564,026$ / $2,851$** | **$2,850 / 1 / 0$** | **$4.823004$** | **$[4.810653,\; 4.835355]$** | **$0.512\%$ ($\pm 0.256\%$)** | **`VERIFIED` (V-K1)** |
| Session-6 dry run (`C25`/`C26`) | $10^6$ | $56,678$ / $276$ | $276 / 0 / 0$ | $4.845306$ | $[4.806337,\; 4.884276]$ | $\pm 0.80\%$ | `VERIFIED` (V-M) |

*(Column 3 reports static-rule survivors sent directly to full proof search [`190,447`, `79`, `842`] for single-phase runs vs Stage-1 `unknown:` candidates [`6.03 × 10^6`, `564,026`, `56,678`] for two-phase runs. In the settled $10^7$ pilot: $\mathrm{SE} = 6.3016 \times 10^{41}$ [Phase 1 $6.275 \times 10^{41}$, Phase 2 $5.803 \times 10^{40}$]; Tromp convention $m_{\text{full}} + B$ gives $4.822992 \times 10^{44}$, $[4.810641, 4.835342] \times 10^{44}$, agreeing to 5 digits. Point estimate differs from Österlund by $-0.0143\% = -0.11\;\text{SE}$.)*

### 4.4 Sound Stage-2 Protocol ("Never Trust Stage-2 `illegal:`", `C25`)
Running Stage 2 from bare FENs with `TEXEL_PATCH_NFI` unset re-invokes `computeExtProofKernel` (`proofgamefilter.cpp:262-332`) with `useNonForcedIrreversible = true`, re-exposing Stage 2 to C10-type false `illegal:` verdicts (verified directly on the C10 witness in `experiments/025-stage2-fix/`). The Session-6 pipeline (`experiments/018-big-run/`, `VERIFIED` by V-M) eliminates any possible Stage-2 downward bias by construction:
1. **Split environments & bare FENs**: Stage 1 runs with `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`; Stage 2, retries (seeds 1–6), and fallback receive bare 6-field FENs with `TEXEL_PATCH_EP=1` only (config guard refuses any config setting `TEXEL_PATCH_NFI` in Stage 2).
2. **Never trust Stage-2 `illegal:`**: Enforced in three independent places (`s2_task` rewrites any Stage-2 `illegal:` to `unknown: info: untrusted-stage2-illegal ...` and asserts zero `illegal` lines; `main` asserts again; `estimate.py` refuses any Stage-2 `illegal` status and treats it as `unknown`). Thus Stage 2 can prove a candidate legal or leave it unknown (widening the interval conservatively), but can **never** bias the estimate downward.
3. **Strict proof replay with null-move rejection**: A candidate counts as legal iff its proof game replays from the standard starting position in `python-chess` to the exact 4-field $D_1$ FEN (`fen(en_passant='legal')`) with explicit rejection of null-move tokens (`--`, `Z0`, `0000`, `@@@@`; hole caught by V-M, confirmed absent from all `3,213` prior proofs, patched and re-tested).
4. **Phase 4b one-ply predecessor fallback (`retro.py`)**: For any position unresolved after retries, generates deterministic 1-ply predecessors (including un-castling, unused e.p. squares, and lost castling rights; completeness tested on `62,542` random-game transitions across `7,621,276` returned predecessors with `0` misses, `024`), running Stage 2 for $300\;\text{s}$ on up to `48` predecessors. Proves the C10 witness automatically (predecessor 4 of 5, `exf7` capturing a knight, replayed OK).
5. **Verification suite (`COMPUTED`, `VERIFIED` by V-M)**: Targeted path test (5 NFI-artifact pilot positions, `#13`, C10 witness, C9 witness, fabricated `illegal` estimator test), fallback resume test, smoke test, double-kill crash test (`35` compared pipeline outputs in `crash_test.py`; `231/231` files verified byte-identical by V-M across Phase 1 and Phase 3 kills), runner lock test, fault-injection fallback test (`0` bad proofs accepted), and a $10^6$-draw dry run (`seed = 20261206`, $\pi = 0.005$: `83,435` survivors, `56,678` candidates, **`276/276` Stage-2 legal & replayed, `0` unresolved**, Stage 1 `32.0 ms`/survivor, Stage 2 `18.4 s`/position; in V-M's separate check, `texel`'s stage-2 first step with `TEXEL_PATCH_NFI` unset emitted `0` `illegal:` verdicts across all `2,850` known-legal pilot positions and all `56,678` dry-run candidates).

### 4.5 `[PENDING / PLACEHOLDER]` Pre-Registered $9 \times 10^8$-Draw Independent Run (`C26`)

> **[PLACEHOLDER — EXPERIMENT CURRENTLY RUNNING]**
> The pre-registered $9 \times 10^8$-draw estimation run (`experiments/018-big-run/big_run.json` v2, started 2026-12-05) is in progress on a 6-core / 12-thread i5-12400F workstation. **No observed counts, estimates, or intervals from `big9e8` are available or cited here.** This subsection records only the pre-registered design and pre-run `ESTIMATED` projections (`C26`, arithmetic `VERIFIED` by V-M).

- **Pre-registered Parameters (`big_run.json` v2)**: $n = 9 \times 10^8$ draws (`900` chunks $\times 10^6$ draws, `seed = 20261205`), `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1` in Stage 1 (`s1_batch = 200`, `40`-min cap), $\pi = 0.001$ (`s2_seed = 2`, expected $E[n_{S_2}] \approx 50,762$), `TEXEL_PATCH_EP=1` bare-FEN Stage 2 (`s2_batch = 4`, `2`-h cap), `retry_seeds = [1..6]` (`1`-h cap), Phase 4b fallback (`fb_max_preds = 48`, `fb_timeout = 300 s`).
- **Pre-Run Projections (`ESTIMATED`, `C26`, `experiments/025-stage2-fix/projection_s6_output.txt`)**:
  - *Runtime* (12 threads, idle PC): Stage 1 $\approx 2.3\text{--}2.9$ days (`32--40 ms`/survivor), Stage 2 $\approx 0.9\text{--}1.6$ days (`18.4--33.3 s`/position; $2.0$ days at pilot overall $40.1\;\text{s}$), retries/fallback hours (worst case $\sim 20\;\text{h}$ for 18 unresolved): **total $\approx 3.5\text{--}5$ days**.
  - *Precision*: Phase-1 sampling alone $\pm 0.0269\%$ ($2.98\times$ narrower than Österlund's $\pm 0.0802\%$). Under an unresolved rate of $0.017\%\text{--}0.035\%$ (Österlund; our pilot; pooled pilot + dry run $1/3,127 = 0.032\%$, giving $\sim 9\text{--}18$ hard positions): automatic-only full width $0.073\%\text{--}0.093\%$ (**$1.7\text{--}2.2\times$ narrower** than Österlund); once those $\sim 9\text{--}18$ positions are settled by independently verified proofs, **$\pm 0.029\%\text{--}0.032\%$ ($2.55\text{--}2.75\times$ narrower)**. At the pooled $95\%$ upper Poisson rate ($0.15\%$, $\sim 77$ hard positions): automatic width $0.22\%$ ($1.4\times$ wider than Österlund), $1.85\times$ narrower once settled.
- **Post-Run Completion Slot (`[TO BE FILLED AFTER VERIFICATION]`)**:
  1. Final observed counts ($n$, rule survivors, Stage-1 `illegal:` / candidates, Stage-2 sample size, automatic `legal:` / `unknown:`).
  2. Independent verification log (full `python-chess` null-move-free replay of all Stage-2 proofs; exact-fraction recomputation from raw chunk files).
  3. Per-position archive of subagent-verified illegality/legality proofs settling the residual Stage-2 unknowns.
  4. Final settled point estimate $\hat{L}_{9\times 10^8}$, $95\%$ CI, consistency test ($z$-score) against Österlund's $4.823692 \times 10^{44}$, and inverse-variance combined estimate (if warranted after consistency check).

---

## Section 5: First Exact Count of $D_1$-Reachable 3-Man Chess Positions (`C20`, `C24`)

### 5.1 Static Tablebase Counts vs True Reachability (`C20`)
- Prior published exact counts of $D_1$-reachable positions exist only for ply-bounded horizons ($n \le 11$, Labelle / OEIS A083276) and the trivial 2-man case $D_1(2) = 7,224$ ($3,612$ non-adjacent king placements $\times 2$ sides to move, all reachable; `PROVEN`, `notes/tablebase-counts.md` §3.0).
- All published few-man tablebase enumerations count **static legality** only and differ from $D_1$ in symmetry reduction, castling, en passant, and reachability (`C20`, `notes/tablebase-counts.md`):
  - **Kryukov NULP / OEIS A318266**: static legality only (*"prohibitively expensive"* to test reachability), up to 16-fold symmetry reduction, includes static K+R-at-home castling *even with opponent to move* (`211` 3-man classes = `422` full positions, `228` of which are unreachable), and counts pseudo-legal e.p. even when the capture is illegal (`368,079` 3-man classes = `367,868` no-C/E + `211` C).
  - **Syzygy `regular-stats.txt`**: static legality, 8-fold/2-fold symmetry, excludes castling and e.p., old generator treats like pieces as ordered (un-reduced 3-man total via Burnside's lemma matches our $3,891,168$ static no-castling count exactly).
  - **Nalimov / Lomonosov**: index sizes with diagonal duplicates / approximate totals (`>500` trillion); no castling, no reachability.
  - **Lippold (1996; *ICCA J.* 1997)**: closest prior work, giving partial reachability ("correct") vs static ("complete") bounds on selected 3–4 man endgames, but omits castling, does not tabulate `KBK`/`KNK`, and uses a model that adds artificial capture (`+3,612` KQK/KRK, `+2,676` KPK) and rank-8 promotion (`+27,960` KPK) states.
- No published exact count of $D_1$-reachable positions existed for any $k \ge 3$ men (`C20`).

### 5.2 Exact Partition Theorem (`Theorem 4`, `C24`, `PROVEN` + `COMPUTED`)

**Theorem 4 (`C24`, `PROVEN` + `COMPUTED`, `VERIFIED` by V-K2).** *Under definition $D_1$, en passant is impossible with 3 men (requiring $\ge 2$ pawns and $2$ kings), and the statically legal 3-man universe $S_3$ of size $3,891,590$ ($3,891,168$ without castling rights + $422$ with one castling right) partitions exactly into:*
$$D_1(3) = 3,888,250 \text{ reachable positions} \quad \text{and} \quad 3,340 \text{ unreachable positions } (0.0858\% \text{ of } S_3),$$
*comprising $3,888,056$ no-castling and $194$ castling-right reachable positions ($1,763,670$ non-king piece's owner to move [`otm`] and $2,124,580$ opponent to move [`opp`]). Together with $D_1(2) = 7,224$, the exact count of $D_1$-reachable positions with at most 3 men is **$3,895,474$**.*

#### Complete Partition Table of $S_3$ (`COMPUTED` & `PROVEN`, `experiments/023-exact-3man-count/README.md`)

| Material Class | Castling | Static (`otm` / `opp`) | Static Total | 1-Ply Unreach (`otm` / `opp`) | 2-Ply Unreach (`otm` / `opp`) | **Exact $D_1(3)$ (`otm` / `opp`)** | **Reachable Total** |
|---|---|---:|---:|---:|---:|---:|---:|
| `KQ (W) vs K` | `-` | 144,508 / 223,944 | 368,452 | 0 / 0 | 0 / 0 | 144,508 / 223,944 | 368,452 |
| `KQ (B) vs K` | `-` | 144,508 / 223,944 | 368,452 | 0 / 0 | 0 / 0 | 144,508 / 223,944 | 368,452 |
| `KR (W) vs K` | `-` | 175,168 / 223,944 | 399,112 | 0 / 6 | 0 / 0 | 175,168 / 223,938 | 399,106 |
| `KR (B) vs K` | `-` | 175,168 / 223,944 | 399,112 | 0 / 6 | 0 / 0 | 175,168 / 223,938 | 399,106 |
| `KB (W) vs K` | `-` | 193,284 / 223,944 | 417,228 | 16 / 724 | 6 / 0 | 193,262 / 223,220 | 416,482 |
| `KB (B) vs K` | `-` | 193,284 / 223,944 | 417,228 | 16 / 724 | 6 / 0 | 193,262 / 223,220 | 416,482 |
| `KN (W) vs K` | `-` | 205,496 / 223,944 | 429,440 | 16 / 0 | 0 / 0 | 205,480 / 223,944 | 429,424 |
| `KN (B) vs K` | `-` | 205,496 / 223,944 | 429,440 | 16 / 0 | 0 / 0 | 205,480 / 223,944 | 429,424 |
| `KP (W) vs K` | `-` | 163,328 / 168,024 | 331,352 | 8 / 780 | 0 / 0 | 163,320 / 167,244 | 330,564 |
| `KP (B) vs K` | `-` | 163,328 / 168,024 | 331,352 | 8 / 780 | 0 / 0 | 163,320 / 167,244 | 330,564 |
| **Subtotal no-castling** | `-` | 1,763,568 / 2,127,600 | **3,891,168** | 80 / 3,020 (**3,100**) | 12 / 0 (**12**) | 1,763,476 / 2,124,580 | **3,888,056** |
| `KR (W) vs K` | `K` or `Q` | 97 / 114 | 211 | 0 / 114 | 0 / 0 | 97 / 0 | 97 |
| `KR (B) vs K` | `k` or `q` | 97 / 114 | 211 | 0 / 114 | 0 / 0 | 97 / 0 | 97 |
| **Grand Total ($S_3$)** | **all** | **1,763,762 / 2,127,828** | **3,891,590** | **80 / 3,248 (3,328)** | **12 / 0 (12)** | **1,763,670 / 2,124,580** | **3,888,250** |

### 5.3 Complete Taxonomy of All 3,340 Unreachable 3-Man Positions (`PROVEN` + `COMPUTED`, `C24`)
Our exhaustive analysis tightened Session 4's preliminary bound ($D_1(3) \le 3,888,594$, `C20`) by discovering **$344$ previously missed unreachable 3-man positions** (classes 4, 7, and 8 below):

| # | Unreachability Class | Depth | Count | New vs `C20`? | Representative FEN & Mechanism |
|---|---|---|---:|---|---|
| 1 | Castling-right, opponent to move | 1-ply | `228` (`114 × 2`) | No | Rook-owner just moved, yet king & rook never moved and no third piece exists. |
| 2 | Home-rank pawn check (rank 2/7) | 1-ply | `1,552` (`776 × 2`) | No | `8/8/8/8/8/k7/1P6/K7 b - -`: unmoved pawn cannot have moved or be discovered. |
| 3 | Corner bishop check (`a1,h1` W; `a8,h8` B) | 1-ply | `1,196` (`598 × 2`) | No | `8/8/8/8/8/8/6k1/K6B b - -`: non-promotion corner bishop checking along long diagonal with no legal king discovery. |
| 4 | **Edge-blocked bishop check** | 1-ply | **`252` (`126 × 2`)** | **NEW** | `8/8/8/8/8/1k6/B7/1K6 b - -`: bishop on non-promotion edge square (`18 × 7` per colour) giving check while own king blocks the other diagonal neighbor with no discovery. |
| 5 | Corner rook check (`a1,h1` W; `a8,h8` B) | 1-ply | `12` (`6 × 2`) | No | `8/8/8/8/8/k7/8/RK6 b - -` (Lippold Fig. 5): own king blocks one edge, checked king blocks the other. |
| 6 | Owner-king corner retro-stalemate | 1-ply | `8` (`4 × 2`) | No | `8/8/8/8/8/8/P7/K1k5 b - -` (Lippold Fig. 1): own king trapped in corner by unmoved `a2`/`h2` pawn and opponent king. |
| 7 | **Opponent-king corner retro-stalemate** | 1-ply | **`80`** (`32 KBK + 32 KNK + 16 KPK`) | **NEW** | `8/8/8/8/8/8/B7/k1K5 w - -`: opponent's bare king just moved into corner, yet all 3 adjacent squares are occupied by non-checking `B`/`N`/`P` or adjacent to owner's king. |
| 8 | **Two-ply KBK deadlock** (`otm`) | **2-ply** | **`12` (`6 × 2`)** | **NEW** | `8/8/8/8/8/8/2K5/kB6 w - -`: bare opponent king in corner has 5 statically legal 1-ply predecessors (1 quiet + 4 captures of `Q/R/B/N`), all 5 having a blocked adjacent non-promotion edge bishop check with 0 second-ply predecessors. |
| | **Total Unreachable in $S_3$** | **1–2 ply** | **`3,340`** | **`344` new** | $3,888,594 - 344 = 3,888,250$. |

### 5.4 Constructive & Exhaustive Certification Architecture (`C24`, `VERIFIED` by V-K2)
Every single position in $S_3$ receives an explicit certificate (`experiments/023-exact-3man-count/`):
1. **Reachability side (`3,888,250`)**:
   - *4-man castling BFS* (`solve3.cpp`): from `4` replayed 4-man proof-game seeds (60–93 plies), keeps king/rook fixed and tracks legal `opp_K x own_Q` captures $\to$ certifies all `194/194` `otm` castling positions (`49` kingside + `48` queenside per colour) plus `188` castling landings into no-castling $S_3$.
   - *3-man quiet/quiet-promotion forward BFS*: from `26` canonical no-castling proof-game seeds (`16` `KPK` home-rank + `10` piece seeds for `Q, R, N`, light `B`, dark `B` per colour) plus castling landings $\to$ certifies `3,887,812` no-castling positions.
   - *GAP constructive proof games* (`build_proofs.py`): explicit FIDE proof games constructed and replayed for all `244` remaining reachable positions (`228` direct 4-man captures + `16` 1-ply-after-capture `KPK`: `80 KRK` capture checks, `4 KBK` king-capture shields, `4 KBK` capture-promotions, `140 KPK` pawn-capture checks, `16 KPK` post-capture). Total archived proof games: **`274`** (`4 + 26 + 244`; `22,014` plies, 0 errors).
2. **Unreachability side (`3,340`)**: Exhaustive 1-ply retro check (all quiet, capture, promotion, capture-promotion, e.p., and castling predecessors) certifies `228` castling + `3,100` no-castling 1-ply unreachables (0 overlap with BFS); brute-force 2-ply enumeration certifies all `12` `KBK` GAP positions (`12 × 5 = 60` 1-ply predecessors, all `60/60` having `0` 2nd-ply predecessors across all 3-, 4-, and 5-man boards).
3. **Independent Clean-Room Verification (`VERIFIED` by V-K2, `experiments/007-spotchecks/L-session5-exact3/`)**: Without reading or copying `solve3.cpp`/`build_proofs.py`, V-K2 replayed `274/274` proof games (`22,014` plies), built a clean-room C++ enumerator + BFS reproducing `3,891,590`, `3,888,056`, `194`, `3,888,250`, and `3,895,474` exactly, directly constructed and replayed all `194/194` castling proof games and verified `0` predecessors on all `228` opp-to-move castling states in `python-chess`, ran a zero-filter brute-force `python-chess` retro audit on all `3,112` unreached no-castling positions (`3,100` 1-ply + `12` 2-ply = `60` boards `Y`, all `0` 2nd-ply predecessors), and passed adversarial checks (`20,000` random states / `195,416` transitions, `50,000` static checks, `54,224` 3-man e.p. checks, `100/100` table cells: zero discrepancies). Independently corroborated in Session 6 (`024` §1(c)) across 4 of 10 no-castling cells (`KB(W)`, `KN(B)`, `KP(W)`, `KR(W)`: `1,577,132` positions = $41\%$ of no-castling $S_3$, exact match).

---

## Section 6: Caveats, Threats to Validity, and Epistemic Ledger

### 6.1 Explicit Assumptions & Residual Limitations
Every remaining trust boundary or limitation is documented explicitly:
1. **Stage-1 soundness beyond `C9`/`C10`/`C12`**: All Stage-1 `illegal:` verdicts from `texelutil proofgame -f` (e.g., `267,680` in the $10^7$ pilot) remain trusted without independent illegality proofs. Our `C11`/`C12` bias bound ($\le 1.65 \times 10^{40}$ at $95\%$) bounds *only* false rejections caused by `C9`, `C10`, and the move-generation side of `C12(b)`; an undiscovered Stage-1 bug shared by Tromp's 2022 `texel` and `b1883f8` would escape our release test. In addition, `proofkernel.cpp:737` skips files with `nProm = -1` for "no matching offset" (`243,728` entries), which no patch switch tested, and Theorem 3 (`C12(a)`) covers Stage 1 (`goalPossible()`), not the `findAll()` debug path.
2. **Österlund's exact Stage-1 build**: `external/texel/doc/numlegal.md` cites no build commit SHA. Applying `C11` to Österlund's $4.823692 \times 10^{44}$ assumes his Stage-1 build produces the same verdicts as `b1883f8` (commit history shows both `C9`/`C10` flags date to 2021–2022, Stage 2 used $\ge \text{ac79de5}$ for `texelutil sample`, and the only later `pg/` change `89dc7da` added a node cap making Stage 1 *less* eager to reject; `experiments/012-texel-issue-report/upstream_check.md`). Österlund noted on `texel#10` that he will also check his `rndfen` sample directly.
3. **Cheap pre-filter soundness**: `Legality.hs`, `classifier.mjs`, and `cprgen.cpp` pre-filters are empirically tested with `0` false rejections on all `113,466`+ proven-legal positions (`112,754` Tromp + pilots + $\Delta U$), and core rules (king adjacency, NTM check, triple check, bishop-colour budgets, `C1`) are mathematically straightforward or proved, but the full combined C++ pre-filter implementation has no mechanized formal proof.
4. **Residual Stage-2 unknowns & `C9`-type positions**: Under `C25`, Stage-2 failures cannot bias the estimate, only widen the partial-identification interval. Legal `C9`-type positions (true last move a double push with a usable e.p. capture) remain unresolved even under fallback (verified on the `C9` witness). Phase 4b caps fallback at `48` predecessors in square order (efficiency limitation noted by V-M: missed true predecessor in `26/60` random-game cases, though `texel`'s stage-2 first step with NFI unset emitted `0` `illegal:` verdicts on `2,850` known-legal pilot positions and `56,678` dry-run candidates).
5. **Code-to-proof bridge for `C19`**: The mathematical proof of Condition P (`O >= 8 - c - q`) is verified by V-I and cross-model reviewed; the "covers" correspondence with `CountChess.hs` lines 59–87 rests on code reading plus V-I's exhaustive identity check `count = Σ_x m'(x)` and computational tests, not a mechanized theorem-prover verification of the Haskell binary.
6. **Unresolved 10k-pilot position (`C13`) & pending big run (`C26`)**: One position from the superseded 10k pilot (`1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`) remains unknown; all $9 \times 10^8$-draw numbers in Section 4.5 are pre-run `ESTIMATED` projections pending completion of `big9e8`.

### 6.2 Master Epistemic & Verification Ledger (`CLAIMS.md` `C1`–`C26`)

| Claim | Short Description | Paper § | Epistemic Label | Verification | Primary Artifact |
|---|---|---|---|---|---|
| `C1` | Corner bishop behind unmoved home pawn | §2.5 | `PROVEN` + `COMPUTED` | `7596e8d3`, V-D | `experiments/003-hypotheses-verification/` |
| `C2`–`C5` | Pawn-crossing, 4-file half, single-file bounds & refutations | §2.5 | `PROVEN` + `COMPUTED` | `7596e8d3`, V-D | `experiments/003-hypotheses-verification/` |
| `C6` | `Ranking.hs` (`cpr`) omits 7 e.p. pairs vs `CountChess.hs` (`e7882b7`) | §2.1, §3.4 | `PROVEN` + `COMPUTED` | `7596e8d3`, V-A, V-C, V-D | `experiments/004-tromp-ep-bug/` |
| `C7` | Unbiased quantification of `C6` bias ($B = 8.18 \times 10^{39}$, $+0.0017\%$) | §3.4 | `PROVEN` + `COMPUTED` + `ESTIMATED` | V-A | `experiments/004-tromp-ep-bug/` |
| `C8` | First 1,000-draw pilot ($4.32 \times 10^{44}$) | §4.3 | `COMPUTED` + `ESTIMATED` | V-B | `experiments/002-pilot-pipeline/` |
| `C9`, `C10` | Two `texelutil` Stage-1 false-rejection bugs (EP pred; unforced cap) | §3.1 | `PROVEN` + `COMPUTED` | V-E; upstream `texel#10` | `experiments/008-texel-false-rejections/`, `028-side-research/` |
| `C11` | Joint $95\%$ bias bound on Österlund ($\le 1.65 \times 10^{40}$, $\le 0.0034\%$) | §3.3 | `COMPUTED` + `ESTIMATED` | V-E, V-G | `experiments/008-texel-false-rejections/` |
| `C12` | Tied promotion counts harmless in `isGoal`; $0$ releases in `genMoves` | §3.2 | `PROVEN` (a) + `COMPUTED`/`ESTIMATED` (b) | V-G | `experiments/008-texel-false-rejections/` |
| `C13` | 10,000-draw pilot ($4.888 \times 10^{44}$, 1 unknown) | §4.3 | `COMPUTED` + `ESTIMATED` | V-F, V-H | `experiments/009-pilot-10k/`, `010-loose-ends/` |
| `C14` | Native GHC `cpr`/`legal` golden reproduction (`100..1m`) | §4.1 | `COMPUTED` | V-H | `experiments/010-loose-ends/golden/` |
| `C15` | Marginal illegality-cause shares on Tromp's 1M sample | §2.5 | `COMPUTED` + `ESTIMATED` | V-H (`adjK`, `ntmChk`, `#checkers`, `tm3`, `budColour`) | `experiments/013-illegality-causes/` |
| `C16` | Exact bishop-colour count ($5.277601 \times 10^{45}$, $-39.53\%$) | §2.3 | `COMPUTED` + `PROVEN` (via `C19`) | V-H | `experiments/015-bishop-colour-count/` |
| `C17` | Exact rule exclusion vs sampler speed (CPU/variance model) | §2.5 | `ESTIMATED` (`PROVEN` algebra) | V-H (arithmetic) | `experiments/013-illegality-causes/`, `014-stage1-cost/` |
| `C18` | Native `cprgen` exact unranker ($9.3\;\mu\text{s}$/draw/thread) | §4.1 | `COMPUTED` (obs. `CONJECTURED`) | V-J | `experiments/016-native-generator/` |
| `C19` | Condition P proved ($O \ge 8 - c - q \implies$ `C16` & `e7882b7` bounds) | §2.2 | `PROVEN` + `COMPUTED` | V-I; S5 cross-model review (`021`) | `experiments/019-condition-p/`, `021-c19-independent-review/` |
| `C20` | Literature gap for exact $D_1(k)$ ($k \ge 3$); static 3-man counts | §5.1 | Lit. + `COMPUTED` + `PROVEN` | V-K2 (static + 2,768) | `notes/tablebase-counts.md`, `experiments/020-exact-count-design/` |
| `C21` | Initial $10^7$-draw pilot ($[4.7638, 4.8359] \times 10^{44}$, 24 unknowns) | §4.3 | `COMPUTED` + `ESTIMATED` | V-J | `experiments/017-pilot-1e7/` |
| `C22` | Stage-2 unknown bottleneck analysis for $9 \times 10^8$ draws | §4.3 | `ESTIMATED` | V-J (algebra) | `experiments/017-pilot-1e7/` |
| `C23` | All 24 pilot unknowns settled (23 NFI legal, `#13` proved illegal); settled $L = 4.823004 \times 10^{44}$ | §4.3 | `PROVEN` + `COMPUTED` + `ESTIMATED` | V-K1; S6 audit (`024`) | `experiments/022-pilot-unknowns/` |
| `C24` | Exact 3-man reachable count $D_1(3) = 3,888,250$ ($3,895,474$ for $\le 3$) | §5.2–5.4 | `PROVEN` + `COMPUTED` | V-K2; S6 4-cell check (`024`) | `experiments/023-exact-3man-count/` |
| `C25` | Sound Stage-2 protocol ("never trust Stage-2 `illegal:`", fallback, null-move fix) | §4.4 | `COMPUTED` + code reading | V-M | `experiments/024-session6-review/`, `025-stage2-fix/` |
| `C26` | Pre-registered $9 \times 10^8$-draw big-run projection (`π = 0.001`) | §4.5 | `ESTIMATED` (**PENDING RUN**) | V-M (arithmetic), V-J (model) | `experiments/018-big-run/big_run.json`, `025-stage2-fix/` |

---

## Section 7: Conclusion, Open Problems, Reproducibility & References

### 7.1 Summary & Open Problems
- Synthesizes how formal combinatorial proof (`C16`, `C19`), software soundness auditing (`C6`, `C7`, `C9`–`C12`), high-throughput statistically conservative estimation (`C18`, `C21`, `C23`, `C25`), and exact certificate-backed endgame enumeration (`C20`, `C24`) reinforce one another under a single unified definition $D_1$.
- Concrete next problems:
  1. Completion, independent verification, and unknown settlement of the pre-registered $9 \times 10^8$-draw run (`C26`).
  2. Exact count $D_1(4)$ ($\sim 10^9$ static positions, `ESTIMATED` in `notes/tablebase-counts.md`), introducing castling interactions, strictly legal vs reachable en passant in `KPvKP`, double checks, and isolated illegality (`C1`).
  3. Tighter proven upper bounds (e.g., incorporating non-adjacent kings or countable local-check exclusions atop bishop square colours).
  4. Independent Monte Carlo estimation of the no-promotion subset by ranking/sampling Gourion's pawn-class space (proposed in Gourion 2022/2025).

### 7.2 Reproducibility Appendix (Artifact Inventory)
- **Pinned Upstream References (`DECISIONS.md` D2–D4)**: `tromp/ChessPositionRanking` at `e7882b74f43fe403150902fa5170d9e1a7886c3b` (`external/ChessPositionRanking`, unmodified); `peterosterlund2/texel` at `b1883f8ddf28802871a5ae0b1e930982bac40d37` (`external/texel`, unmodified); switchable out-of-tree patch `experiments/008-texel-false-rejections/texel_session2b_v3.patch`.
- **Toolchain & Hardware**: Windows 11 (x86-64, i5-12400F 6C/12T, 31.8 GB RAM); WinLibs GCC 16.2.0, CMake 4.4.4, Ninja 1.13.2; GHC 9.8.4 / Cabal 3.10.2.0 (`random-1.3.1`); CPython 3.12.16 with `python-chess 1.11.2`; Node.js v26.12.1.
- **Saved Verification Logs**: Independent subagent verification reports `experiments/007-spotchecks/{A..M}*/`, cross-model review `experiments/021-c19-independent-review/`, upstream API record `experiments/028-side-research/upstream_github_20261206.txt`, and writeup arithmetic consistency check `experiments/032-writeup-checks/check_writeup_numbers_output.txt`.

### 7.3 References (with Verified Read Provenance)
1. C. E. Shannon (1950), *Programming a Computer for Playing Chess*, Philosophical Magazine Ser. 7, 41(314). (`FULL` via `notes/literature-counting.md`)
2. L. V. Allis (1994), *Searching for Solutions in Games and Artificial Intelligence*, PhD thesis, University of Maastricht (§6.2, §6.3.9). (`FULL` chess section via `notes/literature-counting.md`)
3. S. Chinchalkar (1996), *An Upper Bound for the Number of Reachable Positions*, ICCA Journal 19(3):181–183. (`SECONDARY`; code via Entriken repo `SUMMARY`)
4. D. Lippold (1996/1997), *Legality of Positions of Simple Chess Endgames* (Univ. Kaiserslautern, 1996) / *The Legitimacy of Positions in Endgame Databases*, ICCA Journal 20(1):20–28 (1997). (`FULL` 1996 PDF via `notes/tablebase-counts.md`; 1997 `ABSTRACT`)
5. E. V. Nalimov, G. M. Haworth, E. A. Heinz (2000), *Space-Efficient Indexing of Chess Endgame Tables*, ICGA Journal 23(3):148–162. (`FULL` via `notes/tablebase-counts.md`)
6. E. Bleicher, G. M. Haworth (2010), *6-Man Chess and Zugzwangs*, LNCS 6048. (`PARTIAL` statistics section via `notes/tablebase-counts.md`)
7. S. Steinerberger (2015), *On the Number of Positions in Chess Without Promotion*, Int. J. Game Theory 44(3):761–767. (`ABSTRACT` via `notes/literature-counting.md`)
8. F. Labelle (to 2017) & OEIS A083276 (to 2022), *Statistics on Chess Positions* / *Number of distinct chess positions after $n$ plies*. (`SUMMARY` via `notes/literature-counting.md`)
9. J. Brunner, E. D. Demaine et al. (2020), *Complexity of Retrograde and Helpmate Chess Problems: Even Cooperative Chess is Hard*, arXiv:2010.09271. (`SECONDARY`/L2 via `notes/literature.md`)
10. D. Gourion (2022; arXiv v2 2025), *An Upper Bound for the Number of Chess Diagrams Without Promotion*, ICGA Journal 44(2); arXiv:2112.09386v2. (`FULL` v2 via `notes/literature-counting.md`, L3 re-checked)
11. K. Kryukov (2013–2025) & OEIS A318266, *Number of Unique Legal Positions (NULP)*. (`FULL` + per-endgame files via `notes/tablebase-counts.md`)
12. R. de Man (Syzygy `regular-stats.txt`, 2019; Talkchess 2026-05), *Syzygy Endgame Tablebase Statistics*. (`FULL` via `notes/tablebase-counts.md`)
13. J. Tromp (2021–2026), *ChessPositionRanking* (`https://github.com/tromp/ChessPositionRanking`, commit `e7882b74f4`, issues `#927`–`#929`) and `https://tromp.github.io/chess/chess.html`. (`LOCAL` repo + `API` `upstream_github_20261206.txt` + web `SUMMARY` L3 re-checked)
14. P. Österlund (2026), *Texel* (`https://github.com/peterosterlund2/texel`, commit `b1883f8ddf`: `doc/numlegal.md`, `doc/proofgame.md`, `doc/estimator.tex`; issue `#10`, comment ID `7438524486`, 2026-12-05). (`numlegal.md` `LOCAL` full; `proofgame.md` & `estimator.tex` `LOCAL` via `012/upstream_check.md`; `#10` `API` `upstream_github_20261206.txt`)
15. T. Ishii, T. Tanaka (2024/2026), Minishogi / Shogi state-space estimation, arXiv:2409.00129v2, arXiv:2604.06189v1. (`SUMMARY` via `notes/literature-counting.md`)
