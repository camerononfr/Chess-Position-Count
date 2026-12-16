# Formal Soundness Proof: Exact 5-Zone Local-Check and Bonferroni-2 Distant-Ray Upper Bounds on Legal Chess Positions

**Experiment:** `experiments/033-local-bonf2-bound/`  
**Scope:** Rigorous mathematical proofs of soundness, exactness, and arithmetic safety for:
1. **Task 1 (§2.1–§2.2):** Exact bishop-colour + adjacent-king (`adjk`) and 5-zone local non-mover check (`local`) upper bounds across all 32 `(wc, bc, ep)` subcases (18 aggregated Tromp WTM cases) doubled by `flip`.
2. **Task 2 (§2.3):** Exact order-2 Bonferroni distant-ray slider check exclusion (`bonf2`) over the 8 compass rays radiating from the non-mover's king $s_k$, both on the dominant no-castling/no-EP slice (`case 000`) and across castling/EP slices.

Every claim carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`). Exact computed integer totals are filled in and reconciled with the saved raw logs in `README.md`.

---

## 1. Definitions, Coordinates, and C19 Linkage (`PROVEN`)

### 1.1 State Space (`DECISIONS.md` D1)
Let $L$ denote the set of all **D1-legal chess positions**: 4-tuples $x = (\text{board}, \text{stm}, \text{castle}, \text{ep})$ reachable from the standard starting position by a finite sequence of legal FIDE chess moves, where:
- $\text{board} : \{0,\dots,7\} \times \{1,\dots,8\} \to \{\cdot, K, Q, R, B, N, P, k, q, r, b, n, p\}$ (file $f \in \{0..7\}$ for `a..h`, rank $r \in \{1..8\}$; square $s = (f, r)$ is **light** iff $f + r$ is even, so `a1` is dark, `h1` is light, `e1` is dark, `e8` is light);
- $\text{stm} \in \{w, b\}$ is the side to move;
- $\text{castle} = (\text{wc}, \text{bc}) \in \{-, K, Q, KQ\} \times \{-, k, q, kq\}$ records **historical** castling rights (whenever a castling right is present, the corresponding king on `e1`/`e8` and rook(s) on `h1`/`a1`/`h8`/`a8` have never moved or been captured, hence occupy those squares);
- $\text{ep}$ is either `-` (`fixp = 0`) or a target square on rank 6 (for WTM) / rank 3 (for BTM) (`fixp = 1`), present only if the immediately preceding move was an enemy double pawn push across that square AND at least one **strictly legal** en passant capture exists.

Partition $L = L_{\text{WTM}} \sqcup L_{\text{BTM}}$ by side to move.

### 1.2 The Colour-Swap Vertical-Flip Bijection (`flip`)
Define $\text{flip}(x)$ on 4-field FENs by:
1. Vertical board reflection plus piece colour swap: $\text{board}'(f, 9 - r) = \text{swapCase}(\text{board}(f, r))$ for all $(f, r) \in \{0..7\} \times \{1..8\}$;
2. Side to move swap: $w \leftrightarrow b$;
3. Castling rights swap: $(K, Q) \leftrightarrow (k, q)$;
4. En passant target reflection: `-` $\mapsto$ `-`, and $(f, r) \mapsto (f, 9 - r)$ (rank 3 $\leftrightarrow$ rank 6).

**Lemma 1.1 (`flip` involution and injective embedding of $L_{\text{BTM}}$, `PROVEN`).**  
$\text{flip}$ is an involution ($\text{flip}^2 = \text{id}$, hence injective on 4-field FENs) that reverses square colours ($\text{light}(f, 9-r) \iff \neg\text{light}(f, r)$), preserves opposing pawn pairs and king-attack geometry, and maps $L_{\text{BTM}}$ injectively into the set of WTM 4-field FENs that satisfy C19's conditions (F), (G), (O) (with bishop-colour promotion lower bounds) together with all non-mover-king legality constraints (no adjacent kings, no local check, and no distant slider check on Black's king).  
*(Note: Because White moves first in chess, $|L_{\text{WTM}}|$ and $|L_{\text{BTM}}|$ are not equal and $\text{flip}(L_{\text{BTM}}) \ne L_{\text{WTM}}$; our upper-bound argument never assumes $|L_{\text{WTM}}| = |L_{\text{BTM}}|$ and uses only injectivity of $\text{flip}$, matching `experiments/019-condition-p/proof.md`.)*

*Proof.*
- For any legal **WTM** position $x \in L_{\text{WTM}}$ (reached by a legal game $G$ from $x_0$), every constraint below holds on $x$ itself, so $x$ is covered in our WTM urposition set $\mathcal{U}^{\text{WTM}}$ (with multiplicity $\ge 1$ and Bonferroni-2 weight $\ge 1$). Hence $|L_{\text{WTM}}| \le B_{\text{WTM}}$.
- For any legal **BTM** position $y \in L_{\text{BTM}}$ (reached by a legal game $G$ from $x_0$):
  1. C19 Lemma 1 + Lemma 2 apply directly to $y$ itself along $G$: letting $(W, B)$ be the true promotion counts of $G$, $y$ satisfies (F), (G), (O) and the castling/EP structure of D1, with $O(y) \ge (wp + W) + (bp + B) - 8 - c$.
  2. Under FIDE rules, because $y$ is legal with **Black to move**, White just moved (since $x_0$ is WTM, ply $t \ge 1$), so **White's king** (the king of the side NOT to move in $y$) is neither adjacent to Black's king nor attacked by any Black pawn, knight, adjacent slider, or distant slider.
  3. Apply $\text{flip}$ to $y$ to obtain a WTM 4-field FEN $x = \text{flip}(y)$:
     - $\text{flip}$ is **injective** on 4-field FENs ($\text{flip}^2 = \text{id}$).
     - $\text{flip}$ preserves total captures $c$, preserves opposing pairs $O$ (a White pawn at $(f, r_1)$ below a Black pawn at $(f, r_2)$ with $r_1 < r_2$ maps to a White pawn at $(f, 9 - r_2)$ below a Black pawn at $(f, 9 - r_1)$ with $9 - r_2 < 9 - r_1$, preserving opposing pairs and their sandwich squares), swaps $(wp, W)$ with $(bp, B)$, swaps $(K, Q)$ with $(k, q)$, maps Black's rank-4/rank-3 EP structure to White's rank-5/rank-6 EP structure, swaps light and dark bishops ($lb \leftrightarrow db$), and leaves $\max(lb-1, 0) + \max(db-1, 0)$ invariant.
     - Therefore $x = \text{flip}(y)$ satisfies (F), (G), (O) with bishop-colour promotion lower bounds (by C19 Corollary) AND has **Black's king** (the image of White's king in $y$) non-adjacent to White's king and unattacked by every White unit (both locally and along all 8 distant compass rays).
  4. Therefore $\text{flip}(L_{\text{BTM}}) \subseteq \{x \text{ WTM} : m_{\text{local,head}}(x) \ge 1 \text{ and } K_{\text{far}}(x) = 0\}$, and since $\text{flip}$ is injective,
     $$|L_{\text{BTM}}| = |\text{flip}(L_{\text{BTM}})| \le B_{\text{WTM}}.$$
- Summing the two independent bounds gives:
  $$|L| = |L_{\text{WTM}}| + |L_{\text{BTM}}| \le B_{\text{WTM}} + B_{\text{WTM}} = 2\,B_{\text{WTM}}. \qquad \square$$

### 1.3 Tromp's Bishop-Colour Urposition Space $\mathcal{U}_{\text{BC}}^{\text{WTM}}$ (C16 + C19)
Let $\mathcal{U}_{\text{BC}}^{\text{WTM}}$ (with `head` e7882b7 EP tables) be the finite set of WTM urpositions $u = (x, \text{epPair}, \mathcal{O})$ defined as follows:
1. Choose a castling/EP case $(\text{wc}, \text{bc}, \text{fixp}) \in \{-, K, Q, KQ\} \times \{-, k, q, kq\} \times \{0, 1\}$. If $\text{fixp} = 1$, also choose an ordered adjacent pair of files $(w_f, b_f) \in \{0..7\}^2$ with $|w_f - b_f| = 1$ (14 choices).
   - Fixed castling squares: $\text{fixwk} = \mathbf{1}_{\text{wc} \ne -}$, $\text{fixwr} \in \{0, 1, 2\}$ (White `K` on `e1` if $\text{fixwk}=1$, `R` on `h1` if $K \in \text{wc}$, `R` on `a1` if $Q \in \text{wc}$); $\text{fixbk} = \mathbf{1}_{\text{bc} \ne -}$, $\text{fixbr} \in \{0, 1, 2\}$ (Black `k` on `e8` if $\text{fixbk}=1$, `r` on `h8` if $k \in \text{bc}$, `r` on `a8` if $q \in \text{bc}$).
   - Fixed EP squares (when $\text{fixp} = 1$): White pawn `P` on $(w_f, 5)$, Black pawn `p` on $(b_f, 5)$, and **fixed empty** squares $(b_f, 6)$ and $(b_f, 7)$.
2. Choose White and Black unfixed armies with counts $(wp, q_W, r_W, lb_W, db_W, n_W)$ and $(bp, q_B, r_B, lb_B, db_B, n_B)$ (plus unfixed kings $k_W = 1 - \text{fixwk}$, $k_B = 1 - \text{fixbk}$), setting $np = 8 - \text{fixp}$, bishop-colour promotion lower bounds:
   $$W' = \max(q_W - 1, 0) + \max(r_W - (2 - \text{fixwr}), 0) + \max(lb_W - 1, 0) + \max(db_W - 1, 0) + \max(n_W - 2, 0),$$
   $$B' = \max(q_B - 1, 0) + \max(r_B - (2 - \text{fixbr}), 0) + \max(lb_B - 1, 0) + \max(db_B - 1, 0) + \max(n_B - 2, 0),$$
   subject to:
   - (F) $wp + W' \le np$ and $bp + B' \le np$;
   - (G) $\text{maxuwp} = (np - bp - B') + c - W' \ge 0$ and $\text{maxubp} = (np - wp - W') + c - B' \ge 0$, where $c = 32 - \text{totalMen}$;
   - Let $\text{minopp} = \max(0, \text{fixp} + wp - \text{maxuwp}) = \max(0, (wp + \text{fixp} + W') + (bp + \text{fixp} + B') - 8 - c)$.
3. Choose $\text{minopp}$ distinct files and one opposing pair $(i < j)$ on each (for $\text{fixp}=1$, using `CountChess.hs` e7882b7 complete pair tables `epWxBw` on $w_f$ and `epWxBb` on $b_f$): the squares strictly between $i$ and $j$ on a chosen file are **sandwich squares** (forbidden to pawns, allowed to pieces). Place the remaining unfixed White and Black pawns on distinct non-fixed, non-sandwich pawn squares (ranks $2..7$).
4. Place all unfixed light bishops on distinct non-fixed, non-pawn light squares, all unfixed dark bishops on distinct non-fixed, non-pawn dark squares, and all remaining unfixed non-bishop pieces on distinct remaining non-fixed, non-pawn squares.

By **C19** (`experiments/019-condition-p/proof.md`, independently verified by V-I and cross-model audited in `experiments/021`), every position $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ has multiplicity
$$m_{\text{BC,head}}(x) = |\{u \in \mathcal{U}_{\text{BC}}^{\text{WTM}} : \pi(u) = x\}| \ge 1,$$
where $\pi(u)$ is the underlying 4-field FEN of urposition $u$.

---

## 2. Exact Partition by Black King Square $s_k$ and 8-File Pawn DP Bijection (`PROVEN`)

### 2.1 Factoring Out $s_k$
Every urposition $u \in \mathcal{U}_{\text{BC}}^{\text{WTM}}$ places Black's unique king on a unique square $s_k(u) \in \{0..63\}$:
- If $\text{bc} \ne -$ ($\text{fixbk} = 1$), then $s_k(u) = e8$ is already fixed and Black has $k_B = 0$ unfixed kings.
- If $\text{bc} = -$ ($\text{fixbk} = 0$), then $s_k(u)$ is one of the $64 - (\text{fixwk} + \text{fixwr} + 4\,\text{fixp})$ squares outside the fixed castling/EP squares; no pawn and no other piece may occupy $s_k(u)$.

Let `fixed_mask` be the union of `{s_k}`, fixed castling squares, and fixed EP squares (both the two EP pawns and the two fixed-empty EP squares `(bf, 6), (bf, 7)`). Because castling squares lie on ranks 1 and 8, EP fixed squares lie on ranks 5–7, and $s_k$ avoids all other fixed squares (or coincides with fixed `e8` when $\text{fixbk} = 1$), the cardinality of `fixed_mask` is always
$$n_{\text{fixed}} = 1 + \text{fixwk} + \text{fixwr} + \text{fixbr} + 4\,\text{fixp}.$$
Removing $s_k$ from the free piece pool reduces the unfixed Black king count from $k_B = 1$ to $0$ (when $\text{fixbk} = 0$) while leaving the total Black man count $\text{fixbk} + \text{bpcs} = 1 + (q_B + r_B + lb_B + db_B + n_B)$, total captures $c$, $W'$, $B'$, $\text{maxuwp}$, $\text{maxubp}$, and $\text{minopp}$ **identical**. Because $s_k$ is distinguishable (there is exactly 1 Black king, $1! = 1$), partitioning $\mathcal{U}_{\text{BC}}^{\text{WTM}}$ by $s_k(u)$ is a **1-to-1 bijection**:
$$|\mathcal{U}_{\text{BC}}^{\text{WTM}}| = \sum_{(\text{wc},\text{bc},\text{fixp})} \sum_{(w_f, b_f)} \sum_{s_k \text{ valid}} |\mathcal{U}_{\text{BC}}^{\text{WTM}}(\text{wc}, \text{bc}, \text{fixp}, w_f, b_f, s_k)|.$$

### 2.2 Exactness of the 8-File Per-File Pawn DP (Including Sandwiches vs `fixed_mask`)
Let `fixed_mask` $\subseteq \{0..63\}$ be any set of squares unavailable to unfixed pawns and unfixed pieces, and let `no_wpawn_mask` $\subseteq \{0..63\}$ be any set of squares where unfixed White pawns are forbidden (while Black pawns remain allowed).

**Lemma 2.1 (Per-file pawn convolution bijection, `PROVEN`).**  
Convolving across the 8 files $f = 0, \dots, 7$ the per-file assignments that choose:
- either no opposing pair ($\Delta\text{opp} = 0$) or one valid opposing pair ($\Delta\text{opp} = 1$, using the normal 15 pairs $(i < j)$ on non-EP files, `epWxBw` on $w_f$, and `epWxBb` on $b_f$), requiring forced White pair-pawns to avoid `fixed_mask` $\cup$ `no_wpawn_mask` and forced Black pair-pawns to avoid `fixed_mask`, while **allowing sandwich squares to overlap `fixed_mask`**, and
- for every remaining rank $r \in \{2..7\} \setminus (\text{pair} \cup \text{sandwich} \cup \text{fixed\_mask})$, an independent choice from $\{\text{empty}, B\}$ (if in `no_wpawn_mask`) or $\{\text{empty}, W, B\}$ (otherwise),

counts **in exact 1-to-1 bijection** every Tromp pawn-and-opposing-pair configuration $(wp, bp, \text{opp}, p_1, p_2, p_3, p_4)$ compatible with `fixed_mask` and `no_wpawn_mask`.

*Proof.*
1. A Tromp opposing-pair selection picks $\text{opp}$ distinct files and one pair per chosen file; this is identical to choosing $\Delta\text{opp}_f \in \{0, 1\}$ on each file $f$ subject to $\sum_f \Delta\text{opp}_f = \text{opp}$.
2. In Tromp's `mkOpps` / `CountChess.hs`, a sandwich square between a selected opposing pair requires only that **no pawn** occupies that square; pieces (including $s_k$ and distant checking sliders) and fixed-empty squares satisfy "no pawn" automatically! (Fixed EP pawns `(wf, 5)` and `(bf, 5)` ARE pawns, and no entry in `epWxBw` or `epWxBb` ever places rank 5 inside a sandwich.)
3. Given the chosen pairs and sandwiches across all 8 files, let $A_f \subseteq \{2..7\}$ be the set of remaining unblocked pawn squares on file $f$. Choosing $fw$ additional White pawns (avoiding `no_wpawn_mask`) and $fb$ disjoint additional Black pawns from $\bigsqcup_{f=0}^7 A_f$ is in exact bijection with choosing disjoint subsets $W_f, B_f \subseteq A_f$ on each file $f$ with $\sum_f |W_f| = fw$ and $\sum_f |B_f| = fb$.
4. Tracking $(p_1, p_2, p_3, p_4)$ (unfixed pawns landing in disjoint zones $Z_1, Z_2, Z_3, Z_4$) is purely additive across files. $\square$

*(Computational verification: With `no_wpawn_mask = 0` and all unblocked squares mapped to $Z_4$ (light) / $Z_5$ (dark), `--mode bc` reproduces `count_bc.py` digit-for-digit on all 32 subcases and both grand totals for `head` and `cpr`.)*

---

## 3. Task 1: Soundness and Exactness of `adjK` and Local 5-Zone Exclusions (§2.1–§2.2, `PROVEN`)

### 3.1 Necessity of Non-Adjacency and Local Check-Freedom
Let $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ with Black king on $s_k = (f_k, r_k)$. By FIDE rules (and §1.2), Black's king is not in check by any White unit, and the two kings are not adjacent. In particular, all of the following **blocker-independent local conditions** hold in $x$:
1. **No adjacent kings (`adjK`):** White's king `K` does not occupy $A_{\text{orth}}(s_k) \cup A_{\text{diag}}(s_k)$.
2. **No White pawn check:** No White pawn `P` occupies $A_{\text{diag}}^{\text{south}}(s_k) = \{(f_k - 1, r_k - 1), (f_k + 1, r_k - 1)\} \cap (\{0..7\} \times \{2..7\})$.
3. **No White knight check:** No White knight `N` occupies $A_{\text{knight}}(s_k) = \{(f, r) : \{|f - f_k|, |r - r_k|\} = \{1, 2\}\}$.
4. **No adjacent White slider check:** No White `Q` or `R` occupies $A_{\text{orth}}(s_k) = \{(f, r) : |f - f_k| + |r - r_k| = 1\}$; no White `Q` or `B` occupies $A_{\text{diag}}(s_k) = \{(f, r) : |f - f_k| = |r - r_k| = 1\}$.

### 3.2 Fixed White Piece Interactions Across All 32 Castling/EP Subcases
For any case $(\text{wc}, \text{bc}, \text{fixp})$ (and $(w_f, b_f)$ if $\text{fixp} = 1$), the fixed White pieces present on the board are:
- Fixed White King `K` on `e1 = (4, 1)` iff $\text{wc} \in \{K, Q, KQ\}$: violates (1) whenever $\max(|f_k - 4|, |r_k - 1|) \le 1$, so $s_k \in \{d1, e1, f1, d2, e2, f2\}$ is excluded in both `adjk` and `local`.
- Fixed White Rook `R` on `h1 = (7, 1)` iff $\text{wc} \in \{K, KQ\}$: violates (4) iff $|f_k - 7| + |r_k - 1| = 1$, so $s_k \in \{g1, h2\}$ is excluded in `local` (`g2` is diagonal, not attacked by a rook; `a1..f1` and `h3..h8` are distant $d \ge 2$, excluded in Task 2).
- Fixed White Rook `R` on `a1 = (0, 1)` iff $\text{wc} \in \{Q, KQ\}$: violates (4) iff $|f_k - 0| + |r_k - 1| = 1$, so $s_k \in \{b1, a2\}$ is excluded in `local`.
- Fixed White EP pawn `P` on $(w_f, 5)$ iff $\text{fixp} = 1$: violates (2) iff $r_k = 6$ and $|f_k - w_f| = 1$ (note $(b_f, 6)$ is already in `fixed_mask`; $(2w_f - b_f, 6)$, when in $0..7$, is excluded in `local`).
- Fixed Black pieces (`r` on `a8`/`h8`, `p` on `(bf, 5)`) and fixed empty EP squares (`(bf, 6), (bf, 7)`) never attack Black's king $s_k$; they only belong to `fixed_mask`, automatically deducting from the free zone sizes $z_1^{(0)},\dots,z_5^{(0)}$ wherever they intersect $Z_1,\dots,Z_5$.

### 3.3 The 5-Zone Partition and Exact Placement Formula (`formula_place`)
Fix $s_k = (f_k, r_k)$ with square colour $c = \text{light}(s_k)$ and opposite colour $\bar{c} = 1 - c$. After placing all fixed squares (`fixed_mask`) and all $wp + bp$ unfixed pawns, partition the remaining $F = 64 - n_{\text{fixed}} - wp - bp$ free squares into 5 pairwise-disjoint zones:
1. $Z_1 = A_{\text{orth}}(s_k) \cap \text{Free}$ (size $z_1 \le 4$, **all colour $\bar{c}$**, since $|\Delta f| + |\Delta r| = 1$ flips $f + r \pmod 2$): forbids White $\{K, Q, R\}$.
2. $Z_2 = A_{\text{diag}}(s_k) \cap \text{Free}$ (size $z_2 \le 4$, **all colour $c$**, since $|\Delta f| = |\Delta r| = 1$ preserves $f + r \pmod 2$): forbids White $\{K, Q, B_c\}$.
3. $Z_3 = A_{\text{knight}}(s_k) \cap \text{Free}$ (size $z_3 \le 8$, **all colour $\bar{c}$**, since $\{|\Delta f|, |\Delta r|\} = \{1, 2\}$ flips $f + r \pmod 2$): forbids White $\{N\}$.
4. $Z_4 = (\text{Free} \setminus (Z_1 \cup Z_2 \cup Z_3))_{\text{colour } c}$ (size $z_4$): unrestricted for colour-$c$ bishops and all non-bishops.
5. $Z_5 = (\text{Free} \setminus (Z_1 \cup Z_2 \cup Z_3))_{\text{colour } \bar{c}}$ (size $z_5$): unrestricted for colour-$\bar{c}$ bishops and all non-bishops.

Note that $Z_1, Z_2, Z_3$ are pairwise disjoint (their $(|\Delta f|, |\Delta r|)$ multisets are $\{0,1\}$, $\{1,1\}$, $\{1,2\}$), so $z_1 + z_2 + z_3 + z_4 + z_5 = F$, $z_2 + z_4 \le 32$, and $z_1 + z_3 + z_5 \le 32$.

**Theorem 3.1 (Exact 5-Zone Placement Count, `PROVEN`).**  
For any unfixed piece counts $(k_W, q_W, r_W, b_{W,c}, b_{W,\bar{c}}, n_W)$ (White) and $(q_B, r_B, b_{B,c}, b_{B,\bar{c}}, n_B)$ (Black, with $k_B = 0$), let $B_{\text{opp}} = b_{W,\bar{c}} + b_{B,\bar{c}}$, $B_{\text{tot}} = b_{W,c} + b_{B,c} + B_{\text{opp}}$, and $O_B = q_B + r_B + n_B$. The exact number of valid placements of these pieces into $Z_1 \sqcup Z_2 \sqcup Z_3 \sqcup Z_4 \sqcup Z_5$ obeying all local exclusion rules and bishop square-colour constraints is:
$$\begin{aligned}
\Phi(z_1,\dots,z_5) =\;& \binom{z_4}{b_{W,c}} \binom{B_{\text{opp}}}{b_{W,\bar{c}}} \binom{k_W+q_W}{k_W} \binom{M_{\text{rem}}}{O_B}\frac{O_B!}{q_B!\,r_B!\,n_B!} \\
&\times \sum_{d_2=0}^{\min(z_2, b_{B,c})} \binom{z_2}{d_2}\binom{z_4 - b_{W,c}}{b_{B,c} - d_2} \sum_{d_1=0}^{\min(z_1, B_{\text{opp}})} \sum_{d_3=0}^{\min(z_3, B_{\text{opp}}-d_1)} \binom{z_1}{d_1}\binom{z_3}{d_3}\binom{z_5}{B_{\text{opp}} - d_1 - d_3} \\
&\times \sum_{t_3=0}^{\min(m_3, k_W+q_W)} \binom{m_3}{t_3}\binom{U}{k_W+q_W-t_3} \sum_{r_3=0}^{\min(m_3-t_3, r_W)} \binom{m_3-t_3}{r_3}\binom{m_2 + U_1}{r_W - r_3} \binom{M_N}{n_W},
\end{aligned}$$
where $m_1 = z_1 - d_1$, $m_2 = z_2 - d_2$, $m_3 = z_3 - d_3$, $U = F - B_{\text{tot}} - m_1 - m_2 - m_3$, $U_1 = U - (k_W + q_W - t_3)$, $M_N = F - B_{\text{tot}} - (k_W + q_W + r_W) - (m_3 - t_3 - r_3)$, and $M_{\text{rem}} = F - B_{\text{tot}} - (k_W + q_W + r_W + n_W)$.

*Proof.* Every valid placement is constructed uniquely in 8 sequential steps:
1. **$B_c$ (White colour-$c$ bishops):** Allowed only in $Z_4$ (forbidden from $Z_2$ by adjacent diagonal check, and $Z_1, Z_3, Z_5$ have colour $\bar{c}$): $\binom{z_4}{b_{W,c}}$ choices, leaving $z_4 - b_{W,c}$ squares in $Z_4$.
2. **$b_{B,c}$ (Black colour-$c$ bishops):** Allowed in $Z_2 \cup (Z_4 \setminus B_c)$. Choosing $d_2$ of them in $Z_2$ and $b_{B,c} - d_2$ in $Z_4 \setminus B_c$ gives $\binom{z_2}{d_2}\binom{z_4 - b_{W,c}}{b_{B,c} - d_2}$, leaving $m_2 = z_2 - d_2$ squares in $Z_2$ and $z_4' = z_4 - b_{W,c} - b_{B,c} + d_2$ squares in $Z_4$.
3. **$B_{\text{opp}}$ (both sides' colour-$\bar{c}$ bishops):** Neither White nor Black colour-$\bar{c}$ bishops can check $s_k$ (colour $c$), so BOTH are freely allowed across all colour-$\bar{c}$ zones $Z_1 \cup Z_3 \cup Z_5$. Choosing a subset of size $B_{\text{opp}}$ with $d_1$ in $Z_1$, $d_3$ in $Z_3$, and $B_{\text{opp}} - d_1 - d_3$ in $Z_5$, then assigning $b_{W,\bar{c}}$ of those $B_{\text{opp}}$ squares to White gives $\binom{B_{\text{opp}}}{b_{W,\bar{c}}}\binom{z_1}{d_1}\binom{z_3}{d_3}\binom{z_5}{B_{\text{opp}} - d_1 - d_3}$, leaving $m_1 = z_1 - d_1$ in $Z_1$, $m_3 = z_3 - d_3$ in $Z_3$, and $z_5' = z_5 - B_{\text{opp}} + d_1 + d_3$ in $Z_5$.
4. **Decoupling of $Z_4'$ and $Z_5'$:** All bishops are now placed; every remaining piece is colour-blind, so $Z_4' \cup Z_5'$ merges into a single unrestricted pool of exact size:
   $$U = z_4' + z_5' = (z_4 - b_{W,c} - b_{B,c} + d_2) + (z_5 - B_{\text{opp}} + d_1 + d_3) = F - B_{\text{tot}} - m_1 - m_2 - m_3.$$
5. **$K + Q$ (White unfixed king and queens):** Both are allowed on the identical set $Z_3' \cup U$ (forbidden from $Z_1$ and $Z_2$). Choosing $t_3$ of them in $Z_3'$ and $k_W + q_W - t_3$ in $U$, then choosing which $k_W$ of the $k_W + q_W$ squares receives `K`, gives $\binom{k_W+q_W}{k_W}\binom{m_3}{t_3}\binom{U}{k_W+q_W-t_3}$, leaving $m_3' = m_3 - t_3$ in $Z_3$ and $U_1 = U - (k_W + q_W - t_3)$ in $U$.
6. **$R$ (White unfixed rooks):** Allowed on $Z_3'' \cup Z_2' \cup U_1$ (forbidden only from $Z_1$). Notice $Z_2' \cup U_1$ is unrestricted for both $R$ and $N$, so choosing $r_3$ rooks in $Z_3''$ and $r_W - r_3$ in $Z_2' \cup U_1$ gives $\binom{m_3'}{r_3}\binom{m_2 + U_1}{r_W - r_3}$, leaving $m_3'' = m_3' - r_3$ in $Z_3$ and $(m_2 + U_1) - (r_W - r_3)$ in $Z_2' \cup U_1$.
7. **$N$ (White knights):** Allowed on $Z_1' \cup (Z_2' \cup U_1)_{\text{rem}}$ (forbidden only from $Z_3$), whose exact cardinality is
   $$M_N = m_1 + m_2 + U_1 - (r_W - r_3) = F - B_{\text{tot}} - (k_W + q_W + r_W) - m_3'',$$
   giving $\binom{M_N}{n_W}$ choices.
8. **$q_B, r_B, n_B$ (Black unfixed non-bishops):** Allowed on ALL remaining unoccupied squares, of exact cardinality $M_{\text{rem}} = F - B_{\text{tot}} - (k_W + q_W + r_W + n_W)$ (independent of all intermediate split indices $d_1, d_2, d_3, t_3, r_3$!), giving $\binom{M_{\text{rem}}}{O_B}\frac{O_B!}{q_B!\,r_B!\,n_B!}$ choices. $\square$

### 3.4 Exact Algebraic Identities Used in Fast Contraction (`bounds_counter.cpp`)
1. **Light/dark symmetry of $V$:** Because $W'$ and $B'$ are symmetric in $(lb, db)$, replacing $(lb, db)$ by $(b_c, b_{\bar{c}})$ (king-colour vs opposite-colour) yields the exact same army table whether $s_k$ is light or dark, with asymmetric castling/EP square colours reflected solely in $(z_1^{(0)}, \dots, z_5^{(0)})$.
2. **Elimination of $t_3$ from $m_2 + U_1$:** Since $m_3' = m_3 - t_3$,
   $$m_2 + U_1 = m_2 + (F - B_{\text{tot}} - m_1 - m_2 - m_3) - (k_W + q_W - t_3) = (F - B_{\text{tot}}) - m_1 - m_3' - (k_W + q_W),$$
   allowing exact sequential contraction $n_W \to T_1 \to T_{1b} \to T_2 \to T_3 \to H(m_1, m_2, m_3)$. Note that any term with $U < k_W + q_W - t_3$ (i.e., $U_1 < 0$) is multiplied by $\binom{U}{k_W+q_W-t_3} = 0$ in $T_3 \to H$ and contributes identically zero.
3. **Decoupling $(b_{W,c}, b_{B,c})$ from $z_4$:** Setting $k_4 = b_{W,c} + b_{B,c} - d_2$ (with $0 \le d_2 \le b_{B,c}$), the identity
   $$\binom{z_4}{b_{W,c}}\binom{z_4 - b_{W,c}}{b_{B,c} - d_2} = \binom{z_4}{k_4}\binom{k_4}{b_{W,c}}$$
   holds for **all** $z_4 \ge 0$ (both sides vanish identically when $z_4 < k_4$), enabling exact contraction $H \to H_2 \to A_1 \to A_2 \to V(z_1, z_2, z_3, z_4)$.
4. **Vandermonde closed form for `--mode adjk` ($k_W = 1$):** Letting $F_c = z_2 + z_4$, $F_{\bar{c}} = z_1 + z_5$, $B_c = b_{W,c} + b_{B,c}$, and $B_{\bar{c}} = b_{W,\bar{c}} + b_{B,\bar{c}}$, the identity $\binom{z}{d}(z - d) = z\binom{z-1}{d}$ and Vandermonde's convolution yield:
   $$\sum_{d_c, d_o} \binom{z_2}{d_c}\binom{z_4}{B_c - d_c}\binom{z_1}{d_o}\binom{z_5}{B_{\bar{c}} - d_o}\big(F - B_{\text{tot}} - (z_1 - d_o) - (z_2 - d_c)\big) = (F - B_{\text{tot}})\binom{F_c}{B_c}\binom{F_{\bar{c}}}{B_{\bar{c}}} - z_2\binom{F_c-1}{B_c}\binom{F_{\bar{c}}}{B_{\bar{c}}} - z_1\binom{F_c}{B_c}\binom{F_{\bar{c}}-1}{B_{\bar{c}}},$$
   which holds identically including boundary cases $z_1 = 0$, $z_2 = 0$, $F_c = 0$, or $F_{\bar{c}} = 0$ (with $\binom{-1}{k} = 0$).

### 3.5 Soundness of Task 1 Bounds
Let $\mathcal{U}_{\text{local}}^{\text{WTM}} \subseteq \mathcal{U}_{\text{adjk}}^{\text{WTM}} \subseteq \mathcal{U}_{\text{BC}}^{\text{WTM}}$ denote the subsets of urpositions satisfying the `adjk` and `local` conditions above. Every position $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ satisfies all local conditions, so **none** of its urpositions in $\mathcal{U}_{\text{BC}}^{\text{WTM}}$ is removed:
$$m_{\text{local,head}}(x) = m_{\text{adjk,head}}(x) = m_{\text{BC,head}}(x) \ge 1.$$
By §1.2,
$$|L| = |L_{\text{WTM}}| + |L_{\text{BTM}}| \le 2\,|\mathcal{U}_{\text{local}}^{\text{WTM}}| \le 2\,|\mathcal{U}_{\text{adjk}}^{\text{WTM}}| \le 2\,|\mathcal{U}_{\text{BC}}^{\text{WTM}}|. \qquad \square$$

---

## 4. Task 2: Soundness and Exactness of Bonferroni-2 Distant-Ray Exclusion (§2.3, `PROVEN`)

### 4.1 Definition of the 8 Distant-Ray Check Events $E_1, \dots, E_8$
Let $U = \mathcal{U}_{\text{local}}^{\text{WTM}}$ (or any union of castling/EP slices $U_C \subseteq U$, such as `case 000` or all 16 `noEP` subcases). Let the 8 compass unit king-step vectors be:
$$\vec{v}_1 = (1,0),\; \vec{v}_2 = (-1,0),\; \vec{v}_3 = (0,1),\; \vec{v}_4 = (0,-1) \quad (\text{orthogonal}),$$
$$\vec{v}_5 = (1,1),\; \vec{v}_6 = (1,-1),\; \vec{v}_7 = (-1,1),\; \vec{v}_8 = (-1,-1) \quad (\text{diagonal}).$$
For any urposition $u \in U$ with Black king square $s_k = s_k(u)$ and any $r \in \{1,\dots,8\}$, let $L_r(s_k) = \max\{d \ge 0 : s_k + d\vec{v}_r \in \text{Board}\}$, and define the event $E_r \subseteq U$:
$$u \in E_r \iff \exists\, d \in \{2,\dots,L_r(s_k)\} \text{ such that } s_k + \vec{v}_r,\dots,s_k + (d-1)\vec{v}_r \text{ are ALL empty in } u, \text{ and } s_k + d\vec{v}_r \text{ holds } \begin{cases} \text{White } Q \text{ or } R & (r \le 4), \\ \text{White } Q \text{ or } B & (r \ge 5). \end{cases}$$
Note that since $u \in U$ already has no adjacent slider check at $d = 1$, $u \in E_r$ holds **if and only if** Black's king $s_k(u)$ receives a distant ($d \ge 2$) slider check along ray $r$.

### 4.2 Disjoint `(d, type)` Decomposition and Pairwise Ray Disjointness
**Lemma 4.1 (Disjoint decomposition of $E_r$, `PROVEN`).**  
For each $r \in \{1,\dots,8\}$:
1. If $u \in E_r$, the distance $d \ge 2$ of the first occupied square along ray $r$ is **unique**, and the piece on $s_k + d\vec{v}_r$ has a **unique** type $T \in \{Q, R\}$ (if $r \le 4$) or $T \in \{Q, B_c\}$ (if $r \ge 5$, where any bishop on a diagonal from $s_k$ necessarily has square colour $c(s_k)$). On castling slices where $s_k + d\vec{v}_r$ is a fixed White castling rook (`a1`/`h1`) with $r \le 4$, the unique type is `fixed_R` (and the ray terminates at that fixed piece); if a ray hits any other fixed piece (`e1`, `a8`, `h8`, `(wf, 5)`, `(bf, 5)`, or `a1`/`h1` diagonally), no event with distance $\ge d$ can occur on ray $r$; if a ray passes through a fixed-empty EP square `(bf, 6)` or `(bf, 7)`, that square is automatically empty and cannot host a checker.
2. Hence $E_r = \bigsqcup_{(d, T)} E_{r, d}^{(T)}$ is a **pairwise disjoint union**, and $|E_r| = \sum_{(d, T)} |E_{r, d}^{(T)}|$.

**Lemma 4.2 (Pairwise disjointness of distinct rays, `PROVEN`).**  
For any $s_k$ and any $1 \le r < s \le 8$, the open rays $R_r(s_k) = \{s_k + d_1\vec{v}_r : 1 \le d_1 \le L_r\}$ and $R_s(s_k) = \{s_k + d_2\vec{v}_s : 1 \le d_2 \le L_s\}$ are **disjoint** ($R_r(s_k) \cap R_s(s_k) = \emptyset$), and neither ray intersects $Z_3(s_k)$ (the knight-jump zone).

*Proof.* Suppose $s_k + d_1\vec{v}_r = s_k + d_2\vec{v}_s$ for $d_1, d_2 \ge 1$. Taking the Chebyshev ($\ell_\infty$) norm gives $d_1 = \|d_1\vec{v}_r\|_\infty = \|d_2\vec{v}_s\|_\infty = d_2$ (since $\|\vec{v}_r\|_\infty = \|\vec{v}_s\|_\infty = 1$), whence $\vec{v}_r = \vec{v}_s$ and $r = s$, contradiction. Furthermore, every square in $R_r(s_k)$ satisfies either $\min(|\Delta f|, |\Delta r|) = 0$ (orthogonal) or $|\Delta f| = |\Delta r|$ (diagonal), whereas every square in $Z_3(s_k)$ satisfies $\{|\Delta f|, |\Delta r|\} = \{1, 2\}$, so $R_r(s_k) \cap Z_3(s_k) = \emptyset$. $\square$

By Lemmas 4.1 and 4.2, for every $1 \le r < s \le 8$,
$$E_r \cap E_s = \bigsqcup_{(d_1, T_1)} \bigsqcup_{(d_2, T_2)} \Big(E_{r, d_1}^{(T_1)} \cap E_{s, d_2}^{(T_2)}\Big),$$
where the $d_1 + d_2$ squares along the two rays (distances $1..d_1$ on ray $r$ and $1..d_2$ on ray $s$) are all pairwise distinct and distinct from $s_k$.

### 4.3 Exact Counting of Single-Ray and Two-Ray Events (Indistinguishable Sliders & Budgets)
**Theorem 4.3 (Exact Fixed-Checker Reduction to 5-Zone DP, `PROVEN`).**  
Fix a case $(\text{wc}, \text{bc}, \text{fixp}, w_f, b_f)$, a valid $s_k$, and either one valid ray event $(r, d_1, T_1)$ or a pair of valid ray events $(r, d_1, T_1)$ and $(s, d_2, T_2)$ ($r < s$). Let `extra_mask` be the union of all squares at distances $1..d_1$ on ray $r$ (and $1..d_2$ on ray $s$ for a pair), and let $(dq, dr, db_c)$ be the counts of unfixed White $Q$, $R$, and $B_c$ among the 1 (resp. 2) distant checkers (note `fixed_R` contributes $(0, 0, 0)$). Then the exact cardinality $|E_{r,d_1}^{(T_1)}|$ (resp. $|E_{r,d_1}^{(T_1)} \cap E_{s,d_2}^{(T_2)}|$) equals the 5-zone DP evaluated with:
1. `fixed_mask'` = `fixed_mask` $\cup$ `extra_mask` (so every intermediate empty square and checker square is unavailable to unfixed pawns and unfixed pieces, while **remaining eligible as a pawn-pair sandwich square**);
2. White armies restricted to $q_{\text{tot}} \ge dq$, $r_{\text{tot}} \ge dr$, $b_{c,\text{tot}} \ge db_c$, computing $W'$, `wpcs_tot`, $c$, `maxuwp`, `maxubp`, and `minopp` from the **FULL** army counts $(q_{\text{tot}}, r_{\text{tot}}, b_{c,\text{tot}}, b_{\bar{c},\text{tot}}, n_{\text{tot}})$;
3. Unfixed White piece counts passed into $\Phi$ decremented to $(q_W, r_W, b_{W,c}) = (q_{\text{tot}} - dq, r_{\text{tot}} - dr, b_{c,\text{tot}} - db_c)$, with **NO extra factorial multiplier** (even for identical pairs `Q+Q`, `R+R`, `B_c+B_c`).

*Proof.*
1. **Local-zone compatibility of the checker square(s):** Every checker square sits at distance $d_i \ge 2$ from $s_k$, so it lies outside $Z_1(s_k) \cup Z_2(s_k) \cup Z_3(s_k)$ (Lemma 4.2) — i.e., in $Z_4(s_k) \cup Z_5(s_k)$, which are unrestricted for White $Q$ and $R$; and when $T_i = B_c$, the ray is diagonal, so the checker square has colour $c(s_k)$ and lies in $Z_4(s_k)$, where White $B_c$ is allowed. Hence placing the fixed checker(s) on their target square(s) never violates any local exclusion of $U$.
2. **Pawn and sandwich exactness:** Intermediate squares must be empty (hence hold no pawns) and checker squares hold White sliders (hence hold no pawns). Neither forbids a pawn-pair sandwich from crossing those squares, since sandwiches require only the absence of pawns. Thus restricting unfixed pawns by `fixed_mask'` (while allowing sandwiches to overlap `fixed_mask'`) is exact by Lemma 2.1.
3. **Budget invariance:** Fixing 1 or 2 White sliders onto specific squares does not change the White army's total material $(q_{\text{tot}}, r_{\text{tot}}, b_{c,\text{tot}}, b_{\bar{c},\text{tot}}, n_{\text{tot}})$, so $W'$, $B'$, $c$, `maxuwp`, `maxubp`, and `minopp` are identically unchanged.
4. **Indistinguishable-piece placement bijection (identical AND distinct sliders):**
   - Given a fixed board placement of pawns and all other piece types, placing $q_{\text{tot}}$ **indistinguishable** White queens on a set $A$ of available squares subject to the requirement that $dq$ specific distinct squares $S \subseteq A$ ($|S| = dq \in \{0, 1, 2\}$) must hold White queens is in **exact 1-to-1 bijection** with choosing a subset of size $q_{\text{tot}} - dq$ from $A \setminus S$ for the remaining $q_W = q_{\text{tot}} - dq$ queens: $\binom{|A| - dq}{q_{\text{tot}} - dq}$ ways. In particular, for identical sliders (`Q+Q` with $dq = 2$ on $u_1 \neq u_2$), there is **no** $2!$ factor because swapping two identical White queens produces the same board state. The identical argument holds for `R+R` ($dr = 2$) and `B_c+B_c` ($db_c = 2$).
   - Conversely, for **distinct** slider types on an unordered pair of distinct rays $r < s$ with checker squares $u_1 \neq u_2$ (e.g., orthogonal ray $r$ and orthogonal ray $s$), the event $\{u_1 = Q, u_2 = R\}$ and the event $\{u_1 = R, u_2 = Q\}$ are **disjoint** subsets of $E_r \cap E_s$, each counted by $(dq, dr, db_c) = (1, 1, 0)$ (so they contribute $2 \times$ the $(1, 1, 0)$ count when aggregated in `run_bonf2_case`, matching the explicit sum over $(T_1, T_2)$).
   - Because all squares in `extra_mask` are removed from $Z_1, Z_2, Z_4, Z_5$ before invoking $\Phi$, the remaining $(q_W, r_W, b_{W,c}, b_{W,\bar{c}}, n_W, k_W)$ and Black pieces are placed into $(z_1', z_2', z_3', z_4', z_5')$ by Theorem 3.1 in exact 1-to-1 bijection. $\square$

### 4.4 Multiset Bonferroni-2 Inequality (Main Upper-Bound Theorem)
**Theorem 4.4 (Multiset Bonferroni-2 Upper Bound, `PROVEN`).**  
Let $U = \mathcal{U}_{\text{local}}^{\text{WTM}}$ (with `head` e7882b7 tables), and let $U_C \subseteq U$ be any union of castling/EP slices (e.g., `case 000`, all 16 `noEP` subcases, or all 32 subcases). Define:
$$S_1(C) = \sum_{r=1}^8 |E_r \cap U_C|, \qquad S_2(C) = \sum_{1 \le r < s \le 8} |E_r \cap E_s \cap U_C|.$$
Then:
$$|L| = |L_{\text{WTM}}| + |L_{\text{BTM}}| \le 2\Big(|U| - S_1(C) + S_2(C)\Big).$$

*Proof.* For every urposition $u \in U$, let $K_{\text{far}}(u) = \sum_{r=1}^8 \mathbf{1}_{u \in E_r} \in \{0, 1, \dots, 8\}$ be the number of distant checking rays on $s_k(u)$. Notice that $K_{\text{far}}(u) = K_{\text{far}}(\pi(u))$ depends **only** on the underlying board position $x = \pi(u)$, NOT on the opposing-pair choice $\mathcal{O}$ or EP-file choice.

By linearity of summation:
$$|U_C| - S_1(C) + S_2(C) = \sum_{u \in U_C} \left(1 - K_{\text{far}}(u) + \binom{K_{\text{far}}(u)}{2}\right) = \sum_{u \in U_C} f(K_{\text{far}}(u)),$$
where for every integer $k \ge 0$,
$$f(k) = 1 - k + \frac{k(k-1)}{2} = \frac{(k-1)(k-2)}{2}.$$
Observe that:
- $f(0) = 1$;
- $f(1) = 0$ and $f(2) = 0$;
- $f(k) = \frac{(k-1)(k-2)}{2} > 0$ for every integer $k \ge 3$ ($f(3)=1, f(4)=3, f(5)=6, f(6)=10, f(7)=15, f(8)=21$).

Therefore **$f(k) \ge \mathbf{1}_{k=0} \ge 0$ holds pointwise for ALL $k \ge 0$!**

Grouping $U = U_C \sqcup (U \setminus U_C)$ by the underlying 4-field position $x = \pi(u)$ (noting that membership in $U_C$ depends only on $x$'s castling/EP fields):
$$\begin{aligned}
|U| - S_1(C) + S_2(C) &= \sum_{x \in C} m_{\text{local,head}}(x)\, f(K_{\text{far}}(x)) \;+\; \sum_{x \notin C} m_{\text{local,head}}(x) \\
&\ge \sum_{\substack{x \in C \\ K_{\text{far}}(x) = 0}} m_{\text{local,head}}(x) \;+\; \sum_{\substack{x \notin C \\ K_{\text{far}}(x) = 0}} m_{\text{local,head}}(x) \\
&= \sum_{x : K_{\text{far}}(x) = 0} m_{\text{local,head}}(x).
\end{aligned}$$
Crucially, because $f(k) \ge 0$ for every $k \ge 0$ (even $k \ge 3$) and $m_{\text{local,head}}(x) \ge 0$, **no illegal position ever contributes a negative weight**, regardless of its multiplicity $m_{\text{local,head}}(x)$! Meanwhile, every position $x \in L_{\text{WTM}}$ (and every $x \in \text{flip}(L_{\text{BTM}})$) has $K_{\text{far}}(x) = 0$ (Black's king is not in distant check) and $m_{\text{local,head}}(x) = m_{\text{BC,head}}(x) \ge 1$ (by C19 + §3.5). Therefore:
$$|L_{\text{WTM}}| \le \sum_{x \in L_{\text{WTM}}} m_{\text{local,head}}(x) \le |U| - S_1(C) + S_2(C),$$
and identically $|L_{\text{BTM}}| = |\text{flip}(L_{\text{BTM}})| \le |U| - S_1(C) + S_2(C)$. Adding the two bounds yields
$$|L| = |L_{\text{WTM}}| + |L_{\text{BTM}}| \le 2\Big(|U| - S_1(C) + S_2(C)\Big). \qquad \square$$

*Instantiation for the Combined Proven Bound:* Our exact combined bound instantiates Theorem 4.4 with $U_C = \text{case 000}$ (`wc = -`, `bc = -`, `fixp = 0`), where `fixed_mask = {s_k}` contains no fixed castling or EP squares at all (eliminating all fixed-piece ray-termination edge cases in Lemma 4.1) while already capturing `98.87%` of $|U|$. The remaining 17 castling/EP slices (`1.13%` of $|U|$) contribute their exact Task 1 `local` counts; per the 1M Monte Carlo diagnostic (`mc_and_legal_audit_output.txt`), extending Bonferroni-2 to those 17 slices would lower the bound by only $\approx 0.69\%$ further (`ESTIMATED`: `1.2404e45` vs `1.2490e45` on `cpr`).

### 4.5 Exactness of Left-Right Reflection Symmetry on `case 000`
On `case 000` ($\text{wc} = -$, $\text{bc} = -$, $\text{fixp} = 0$), the left-right reflection $\sigma(f, r) = (7 - f, r)$:
- swaps light and dark squares ($\text{light}(7 - f, r) \iff \neg\text{light}(f, r)$), leaving $\max(lb-1, 0) + \max(db-1, 0)$ invariant;
- preserves rank order on every file (hence preserves opposing pairs `mkOpps` and `minopp`);
- maps $A_{\text{orth}}(s_k)$, $A_{\text{diag}}(s_k)$, $A_{\text{knight}}(s_k)$, $A_{\text{diag}}^{\text{south}}(s_k)$, and the 8 compass rays from $s_k$ bijectively onto the corresponding zones and rays from $\sigma(s_k)$.

Therefore, for every $(f, r) \in \{0..3\} \times \{1..8\}$, $|U(f, r)| = |U(7-f, r)|$, $S_1(f, r) = S_1(7-f, r)$, and $S_2(f, r) = S_2(7-f, r)$ identically. (In Task 1, all 64 squares are computed independently and equality is asserted on all 32 mirror pairs; in Task 2, `--lr-sym` computes the 32 squares $f \in \{0..3\}$ and mirrors $f \in \{4..7\}$, with spot-checks verifying exact equality on mirror pairs directly.)

---

## 5. Exact Arithmetic and Overflow Safety Certificate (`PROVEN` + `COMPUTED`)

Unlike `count_bc.py` (which scales weights by $(15!)^2 \approx 1.71 \times 10^{24}$), `bounds_counter.cpp` expresses **every** intermediate quantity as an **exact unscaled non-negative integer** with zero divisions:
1. **Binomials & Factorials (`uint64_t`):** $\max_{0 \le k \le n \le 64} \binom{n}{k} = \binom{64}{32} \approx 1.83 \times 10^{18} < 2^{61} < 2^{64}$; $\max_{0 \le n \le 20} n! = 20! \approx 2.43 \times 10^{18} < 2^{62} < 2^{64}$.
2. **8-File Pawn DP (`uint64_t`):** Every DP state count is bounded above by the total number of Tromp pawn-and-pair configurations for a fixed $(wp, bp, \text{opp})$, which is at most $\max_{\text{opp} \in \{0..8\}} \binom{8}{\text{opp}} 15^{\text{opp}} \binom{48 - 2\text{opp}}{8-\text{opp}, 8-\text{opp}} = 122{,}773{,}081{,}626{,}795{,}600 \approx 1.23 \times 10^{17} < 2^{57} < 2^{64}$ (even summed across all $(wp, bp, \text{opp})$, the total is $508{,}086{,}987{,}324{,}117{,}942 \approx 5.08 \times 10^{17} < 2^{59} < 2^{64}$, giving $> 36\times$ headroom).
3. **Black Collapsed Weights `beta` (`__uint128_t`):** Because $q_B + r_B + n_B \le 1 + 2 + 2 + B' \le 13$ (initial $1Q + 2R + 2N$ plus at most $8$ promotions), the sum of trinomials $O_B!/(q_B! r_B! n_B!)$ times $\binom{R_B}{O_B}$ is bounded by $3^{13} \binom{64}{13} = 20{,}944{,}396{,}152{,}081{,}404{,}352 \approx 2.095 \times 10^{19} < 2^{65} \ll 2^{128} \approx 3.40 \times 10^{38}$ (over $1.6 \times 10^{19}\times$ headroom).
4. **All 5-Zone Contractions & Grand Totals (`u256`):** Because every quantity in `T1, T1b, T2, T3, H, H2, A1, A2, V` is a partial sum of non-negative exact placement counts (or $S_1 \le 8|U|$, $S_2 \le 28|U|$), every value in the entire computation is strictly bounded by $28 \times 5.28 \times 10^{45} < 1.5 \times 10^{47} < 2^{157} \ll 2^{256} \approx 1.158 \times 10^{77}$ (nearly **100 bits** of headroom).
5. **Runtime Non-Removable Assertions:** Every addition, subtraction, and multiplication on `uint64_t`, `__uint128_t`, and `u256` checks carry/borrow via `HARD_CHECK(...)` (never compiled out by `-O3` / `NDEBUG`), aborting immediately on any overflow or underflow.

---

## 6. Verification Evidence Summary

All computations below were executed locally with full raw logs saved under `experiments/033-local-bonf2-bound/` (see `README.md` for exact commands, environment, and SHA-256 hashes):

- **Main Proven Upper Bounds (`PROVEN` by Theorems 3.1, 4.3, 4.4 + C19; values `COMPUTED`):**
  - **C16 Baseline (`--mode bc`, `head`, `out_bc_head.txt`):** `5277601197936340248908216947114238374379880006` (`5.277601e45`), matching `experiments/015-bishop-colour-count/count_output_colour_head.txt` digit-for-digit across all 32 subcases, all 18 cases, and grand total. (`cpr`, `out_bc_cpr.txt`: `5276902434815015936517158933313844442639267630`, exact match across all 32 subcases / 18 cases.)
  - **Task 1 Milestone (`--mode adjk`, `head`, `out_adjk_head.txt`):** `4735430525600860361070962444772954321814133520` (`4.735431e45`, `-10.27%` vs C16). (`cpr`, `out_adjk_cpr.txt`: `4734803279496699838487390515357006068209063700`.) Includes 43-digit cross-path symmetry `(-, k, noEP) == (K, -, noEP) == 1891316894838892733875081195416503610096156`.
  - **Task 1 Main (`--mode local`, `head`, `out_local_head.txt`):** `2030499442804832780088023891810912606375283274` (`2.030499e45`, `-61.53%` vs C16, `4.298×` below Tromp `head`). (`cpr`, `out_local_cpr.txt`: `2030206093365164933341088805820901679608775234`.)
  - **Task 2 Combined Proven Upper Bound (Theorem 4.4 with $U_C = \text{case 000}$ + exact Task 1 `local` on the 17 castling/EP slices; `out_bonf2_case000.txt` + `combine_output.txt`):**
    - `case 000` WTM exact integers (identical for `head` and `cpr`, since `fixp = 0`):
      - $|U_{000}| = 1003792959117499497433743979742317072459418008$ (matches `local` on all 64 squares)
      - $S_1(000) = 477885115284459879722079122721915610678258776$
      - $S_2(000) = 89471481578631121766213881649561829163665872$
      - $B_2(000) = |U_{000}| - S_1(000) + S_2(000) = 615379325411670739477878738669963290944825104$
    - Remaining 17 castling/EP slices WTM (`local`, `head`): `11456762284916892610267966163139230728223629` (`cpr`: `11310087565082969236800423168133767344969609`).
    - **Combined Proven Upper Bound (`head`, $2 \times \text{WTM}$):** **`1253672175393175264176293409666205043346097466`** (`1.253672e45`) — **`6.9619×` below Tromp `head`** (`-85.64%`), **`4.2097×` below C16+C19** (`-76.25%`), and **`~2.599×` above Österlund's legal estimate** (`4.823692e44`).
    - **Combined `cpr` Space (for MC & control variates):** `1253378825953507417429358323676194116579589426` (`1.253379e45`).
- **Brute-Force Placement & Factored Pipeline Cross-Check (`COMPUTED`, `verify_unit_output.txt`):**
  - `16/16` exhaustive small-board brute-force tests PASS across all 1-ray and 2-ray fixed-checker combinations (`Q`, `R`, `B_c`, identical `Q+Q`, `R+R`, `B_c+B_c`, insufficient count `-> 0`, distinct `Q+R`, `Q+B_c`, `R+B_c`, `k_W = 0/1`, fixed castling rook `0`-decrement).
  - `36/36` exact 30-digit matches between C++ factored `TableV5` (`--dump-v`) and unfactored pure-Python `formula_place` across 12 distinct `(fixwr, fixbr, fixp, dq, dr, dbc, n_fixed)` configurations.
- **Direct Mirror Symmetry Spot-Check (`COMPUTED`, `out_bonf2_mirror_check.txt`):** Direct `--single-sq` evaluation of `h1` and `e4` without L-R mirroring matches `a1` and `d4` to all 44 digits on `U, S1, S2, B2`.
- **Monte Carlo Validation on `sortedRnd1mFENs` (`COMPUTED`, `mc_and_legal_audit_output.txt`):** Across all `1,000,000` draws (`0` `head` mismatches vs `num1`, exact `16` C6 slice diffs, `0` zeros), all 8 exact `cpr` quantities agree within `[-1.73, +0.83]` SE (`N_bc_cpr` $z=-1.73$, `N_adjk_cpr` $z=-1.63$, `N_local_cpr` $z=-1.18$, `N_local_000` $z=-1.32$, `S1_000` $z=+0.41$, `S2_000` $z=+0.83$, `B2_000` $z=-1.59$, `N_bonf2_000_comb` $z=-1.42$).
- **Zero-False-Exclusion Audit (`COMPUTED`, `mc_and_legal_audit_output.txt`):** `0 / 116,173` failures across all 5 D1 proven-legal corpora (`56,011` `Texel.out.94903`, `56,743` `Texel.out.95544`, `2,827` `pilot1e7/results/s2_results.txt`, `23` `022/pass1_summary.txt`, `569` `009/texel_final_out.txt`) and `0 / 100,000` on `sortedRnd100kLegalFENs` (`0 / 216,173` total across `BC_head`, `adjK`, `localNTM`, `K_far`).
- **Independent Clean-Room Verification (`@verifier-bounds`, V-P):**
  - **Task 1 (`bc`, `adjk`, `local`):** **PASS** (board `#34`), matching `506/506` exact integers digit-for-digit across all 6 modes×variants, 192 subcases, 108 aggregated cases, and 128 `case 000` per-$s_k$ values (`0` discrepancies).
  - **Task 2 (`bonf2`) & Formal Proof Audit:** Pending V-P Batch 2 completion.
