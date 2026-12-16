# Formal Proof: Exact D1 Count of 32-Man "Pawns-at-Home" Chess Positions

**Epistemic summary:**
- Structural characterization, parity invariant, check-leaf theorem, exact 51-state 1-ply retro-block classification, closed-form generating formulas, and full graph-connectivity sufficiency proof: **`PROVEN`**.
- Exact integer totals, sub-tables (WTM/BTM, 16 castling masks, 3 check states, 81 rook states), BFS depth distribution (max depth 29), 50,000-state `python-chess` move-gen verification (0 mismatches), and finite-lemma computer checks: **`COMPUTED`**.

---

## 1. Problem Statement & Main Theorem

Let $\mathcal{U}$ be the set of chess positions under project definition **D1** (`DECISIONS.md`: 4-field FEN = piece placement + side to move + historical castling rights + strictly legal en passant square) that contain **all 32 men** and have **all 16 pawns on their starting home squares** (`a2..h2` for White, `a7..h7` for Black). Let $S_0$ be the standard starting position:
$$S_0 = \texttt{rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -}.$$

**Main Theorem (`PROVEN` + `COMPUTED`).** Let $\mathcal{R} \subseteq \mathcal{U}$ be the set of all positions in $\mathcal{U}$ reachable from $S_0$ by a finite sequence of legal FIDE chess moves. Then:
1. A position $P \in \mathcal{U}$ belongs to $\mathcal{R}$ **if and only if** it satisfies all five conditions below:
   - **(i) Frozen core & EP:** The 8 pieces `Bc1, Qd1, Ke1, Bf1, bc8, qd8, ke8, bf8` occupy their home squares, and the en passant square is `-`.
   - **(ii) Rook-castling states ($3^4 = 81$):** Each of the 4 rooks lies in its 2-square home corridor (`wRa1 ∈ {a1,b1}`, `wRh1 ∈ {h1,g1}`, `bRa8 ∈ {a8,b8}`, `bRh8 ∈ {h8,g8}`) in one of 3 valid states: `0` (corner, castling right intact), `1` (inner square, castling right lost), or `2` (corner, castling right lost).
   - **(iii) Exact bipartite parity:** With square colour $\text{col}(f, r) = (f + r) \bmod 2$ (`a1` $= 0$ dark, `h1` $= 1$ light), the colour sums of mobile pieces $\Phi_W = (\text{col}(wR_a) + \text{col}(wR_h) + \text{col}(wN_1) + \text{col}(wN_2)) \bmod 2$ and $\Phi_B = (\text{col}(bR_a) + \text{col}(bR_h) + \text{col}(bN_1) + \text{col}(bN_2)) \bmod 2$ satisfy
     $$\Phi_W \oplus \Phi_B = \text{stm}(P) \in \{0\text{ (WTM)},\; 1\text{ (BTM)}\}.$$
   - **(iv) Check validity:** Neither king is in check when not to move (no `wN ∈ {d6, f6}` on WTM; no `bN ∈ {d3, f3}` on BTM), and no king is in double check (not both `d6, f6` occupied by `wN`; not both `d3, f3` occupied by `bN`).
   - **(v) 1-ply retro-existence:** $P \notin \mathcal{B}_{51}$, where $\mathcal{B}_{51}$ is the exact set of **51** non-check positions (`24` WTM + `27` BTM) belonging to the 20 non-empty 1-ply retro-blocked knight-and-rook trap templates in Section 5.
2. The exact cardinality of $\mathcal{R}$ is:
   $$|\mathcal{R}| = 25{,}452{,}225 - 51 = \mathbf{25{,}452{,}174},$$
   partitioned as:
   - **WTM:** `12,727,457` (`11,356,289` non-check + `1,371,168` White in check)
   - **BTM:** `12,724,717` (`11,353,549` non-check + `1,371,168` Black in check)
   - **By check status:** `22,709,838` non-check, `1,371,168` White in check, `1,371,168` Black in check.
3. Both **Way 1** (pure closed-form combinatorics in `formula_count.py`) and **Way 2** (exhaustive full-board FIDE forward BFS from $S_0$ in `bfs_pawns32.cpp`, max depth `29`) agree to the exact integer across the grand total and every single sub-table cell (`81 × 4 = 324` rook-state reachable cells + `324` candidate cells + `16 × 4 = 64` castling-mask cells; `0` discrepancies).

---

## 2. Subspace Closure and Rigid Board Geometry

### Lemma 1 (Subspace Closure — `PROVEN`)
*Every legal FIDE game from $S_0$ to any position $P \in \mathcal{U}$ remains inside $\mathcal{U}$ at every ply, makes 0 captures, 0 pawn moves, and 0 promotions, and has en passant square `-` at every ply.*

**Proof.**
1. Every legal move either preserves the total piece count (quiet moves, castling, promotions) or reduces it by 1 (captures). Because $S_0$ and $P$ both have 32 men, every intermediate ply has 32 men, so 0 captures occur.
2. Promotions strictly decrease the total number of pawns, and at $S_0$ each side has 8 pawns; since $P$ has 8 White pawns on rank 2 and 8 Black pawns on rank 7, 0 promotions occur and all 16 pawns in $P$ are the original 16 pawns.
3. Every White pawn move strictly increases its rank (so no White pawn can ever move onto rank 2), and every Black pawn move strictly decreases its rank (so no Black pawn can ever move onto rank 7). Therefore none of the 16 pawns ever moved at any ply.
4. En passant requires an immediately preceding double pawn push; with 0 pawn moves, the en passant field is `-` at every ply. $\square$

**Corollary.** A position $P \in \mathcal{U}$ is D1-reachable in full FIDE chess **if and only if** $P$ is reachable from $S_0$ in the directed graph $G_{\text{home}}$ whose edges are legal FIDE non-capturing, non-pawn moves.

### Lemma 2 (Frozen Pieces, 81 Rook-Castling States, and 36 Vacant Squares — `PROVEN`)
*At every state reachable from $S_0$ in $G_{\text{home}}$:*
1. *The 8 pieces `Bc1, Qd1, Ke1, Bf1, bc8, qd8, ke8, bf8` occupy their starting squares and never move; neither king can ever castle.*
2. *The 4 rooks are confined to their respective 2-square home corridors: `wRa1 ∈ {a1, b1}`, `wRh1 ∈ {h1, g1}`, `bRa8 ∈ {a8, b8}`, `bRh8 ∈ {h8, g8}`. Under D1 historical castling rights, each rook has exactly 3 possible rook-castling states (`0`: corner with right intact; `1`: inner square with right lost; `2`: corner with right lost), yielding $3^4 = 81$ rook-castling states $R = (r_0, r_1, r_2, r_3) \in \{0, 1, 2\}^4$.*
3. *For fixed $R$, the 2 indistinguishable White knights and 2 indistinguishable Black knights occupy 4 distinct squares of the 36-square vacant set*
   $$V(R) = \{a3\text{..}h6\} \cup \{e_0(r_0), e_1(r_1), e_2(r_2), e_3(r_3)\},$$
   *where $e_0 = \text{a1}$ if $r_0=1$ else $\text{b1}$; $e_1 = \text{h1}$ if $r_1=1$ else $\text{g1}$; $e_2 = \text{a8}$ if $r_2=1$ else $\text{b8}$; $e_3 = \text{h8}$ if $r_3=1$ else $\text{g8}$.*

**Proof.** By induction on ply $t \ge 0$. The base case $t = 0$ ($S_0$) holds directly. Suppose (1)–(3) hold at ply $t$. Because all 16 pawns occupy `a2..h2` and `a7..h7` (Lemma 1):
- `wBc1` has only diagonal neighbours `b2, d2` (both occupied by White pawns) and cannot move; symmetrically `wBf1` (`e2, g2`), `bBc8` (`b7, d7`), `bBf8` (`e7, g7`).
- `wQd1` is surrounded on all 5 adjacent squares by `c1, c2, d2, e2, e1` (all occupied by White pieces); symmetrically `bQd8`.
- `wKe1` is surrounded on all 5 adjacent squares by `d1, d2, e2, f2, f1` (all occupied by White pieces), so it has no normal king moves; kingside castling is blocked by `wBf1` and queenside castling by `wBc1, wQd1`. Symmetrically `bKe8` cannot move or castle.
- `wRa1` on `a1` is blocked orthogonally by `wPa2`, and on `b1` by `wPb2` and `wBc1`; hence `wRa1` can only step between `a1` and `b1`. Because `wKe1` never moves and no capture occurs, D1 castling right `Q` holds iff `wRa1` has never left `a1`. Thus `wRa1` on `b1` always has `Q = 0` (`r_0 = 1`), while `wRa1` on `a1` has `Q = 1` (`r_0 = 0`, unmoved) or `Q = 0` (`r_0 = 2`, moved and returned). Symmetrically for `wRh1` (`r_1`, right `K`), `bRa8` (`r_2`, right `q`), and `bRh8` (`r_3`, right `k`).
- The remaining $64 - 16 - 8 - 4 = 36$ squares are $V(R)$, which hold the 4 knights. $\square$

The total raw 36-square state space is therefore
$$N_{\text{raw}} = 81 \times \binom{36}{2}\binom{34}{2} \times 2 = 81 \times 630 \times 561 \times 2 = 57{,}255{,}660.$$

---

## 3. Exact Bipartite Parity Invariant

### Lemma 3 (Exact Bipartite Parity — `PROVEN`)
*Assign each square $(f, r) \in \{0..7\}^2$ (`a1` $= (0,0)$, `h8` $= (7,7)$) its colour $\text{col}(f, r) = (f + r) \bmod 2$ (`0` = dark, `1` = light). For any state reachable at ply $t \ge 0$ in $G_{\text{home}}$:*
$$\Phi_W \equiv \lceil t/2 \rceil \pmod 2, \qquad \Phi_B \equiv \lfloor t/2 \rfloor \pmod 2, \qquad \Phi_W \oplus \Phi_B = (t \bmod 2) = \text{stm}.$$
*Equivalently, letting $d_i = [r_i = 1] \in \{0, 1\}$, $p_R = (d_0 + d_1 + d_2 + d_3) \bmod 2$, and $k_L$ be the number of knights (out of 4) on light squares:*
$$k_L \equiv \text{stm} \oplus p_R \pmod 2.$$

**Proof.** At $S_0$ ($t = 0$):
- White mobile pieces stand on `a1`(0), `h1`(1), `b1`(1), `g1`(0) $\implies \Phi_W(S_0) = (0+1+1+0) \bmod 2 = 0$.
- Black mobile pieces stand on `a8`(1), `h8`(0), `b8`(0), `g8`(1) $\implies \Phi_B(S_0) = (1+0+0+1) \bmod 2 = 0$.
By Lemma 2, every legal move in $G_{\text{home}}$ is either a 1-square horizontal rook step ($|\Delta f| = 1, \Delta r = 0$) or a knight jump ($\{|\Delta f|, |\Delta r|\} = \{1, 2\}$). In both cases $\Delta f + \Delta r$ is odd, so the moving piece's colour flips by `1` mod 2 while all opponent pieces stay fixed. Thus every White ply flips $\Phi_W$ and fixes $\Phi_B$, and every Black ply flips $\Phi_B$ and fixes $\Phi_W$, proving $\Phi_W \oplus \Phi_B = \text{stm}$.

For the rook colour sum, note that:
$$\text{col}(wR_a) = d_0,\quad \text{col}(wR_h) = 1 - d_1,\quad \text{col}(bR_a) = 1 - d_2,\quad \text{col}(bR_h) = d_3,$$
so the sum of all 4 rook colours mod 2 is $(d_0 + 1 - d_1 + 1 - d_2 + d_3) \bmod 2 = p_R$. Adding the 4 knight colours mod 2 gives $\Phi_W \oplus \Phi_B = (k_L + p_R) \bmod 2$. $\square$

### Exact Colour Split of $V(R)$ and Pre-Check Parity Count
The 32 middle squares `a3..h6` comprise 16 light and 16 dark squares. The 4 extra vacant squares in $V(R)$ have light indicators $\text{col}(e_0) = 1 - d_0$, $\text{col}(e_1) = d_1$, $\text{col}(e_2) = d_2$, $\text{col}(e_3) = 1 - d_3$. Hence $V(R)$ contains
$$L_R = 18 + (d_1 + d_2) - (d_0 + d_3) \text{ light squares}, \qquad D_R = 36 - L_R \text{ dark squares}.$$
Define the parity-restricted binomial sum
$$E(L, D, m, s) := \sum_{\substack{0 \le j \le m \\ j \equiv s \pmod 2}} \binom{L}{j}\binom{D}{m - j}.$$
Choosing any 4-subset of $V(R)$ with $k_L \equiv \text{stm} \oplus p_R \pmod 2$ and assigning 2 of its 4 squares to `wN` and 2 to `bN` ($\binom{4}{2} = 6$ ways) yields the exact pre-check parity count
$$N_{\text{par}}(R, \text{stm}) = 6\,E(L_R, D_R, 4, \text{stm} \oplus p_R).$$
Summing over all 81 rook states reproduces C29 item 4 identically (`COMPUTED`):
- `WTM`: `14,315,382`, `BTM`: `14,312,448`, **Total:** `28,627,830` (exact difference `WTM - BTM = +2,934`, because $L_R \in \{16, 17, 18, 19, 20\}$ breaks the even/odd symmetry differently on even-$p_R$ vs odd-$p_R$ rook states).

---

## 4. Check Structure & Closed-Form Candidate Count

### Lemma 4 (Check Leaves, No Double Checks, and Exact Candidate Formulas — `PROVEN`)
1. *In any state of $G_{\text{home}}$, `bKe8` is in check iff a White knight occupies $C_W = \{d6, f6\}$ (both **dark** squares, $\text{col} = 0$), and `wKe1` is in check iff a Black knight occupies $C_B = \{d3, f3\}$ (both **light** squares, $\text{col} = 1$).*
2. *No reachable position has the non-mover's king in check or either king in double check.*
3. *Every single-check position has **out-degree 0** in $G_{\text{home}}$ (terminal leaf of the 32-man pawns-at-home subgraph).*

**Proof.**
1. By Lemma 2, all pawns, bishops, queens, and kings are permanently fixed behind the pawn barrier, and all 4 rooks are confined behind `a2,b2,g2,h2` / `a7,b7,g7,h7`, so no pawn, slider, or king can attack `e1` or `e8`. The knight-jump squares to `e8` are `{c7, d6, f6, g7}`, of which `c7, g7` hold Black pawns, leaving $C_W = \{d6, f6\}$; symmetrically `wKe1` can only be attacked from $C_B = \{d3, f3\}$.
2. Side not to move cannot be in check by FIDE rules. Double check requires two attacking knights simultaneously (e.g., `wN` on both `d6` and `f6`); because White moves only one piece per turn and no discovered checks exist (all sliders are blocked), one of the two knights would already have been checking `bKe8` on White's turn — impossible.
3. If `wKe1` is in check by a `bN` on `d3` or `f3`, `wKe1` has no king moves (Lemma 2), knight checks cannot be interposition-blocked, and capturing the checking knight reduces the piece count to 31 (exiting $\mathcal{U}$). Symmetrically for `bKe8`. $\square$

### Exact Closed-Form Candidate Counts
Because $C_W \cup C_B \subset \{a3\text{..}h6\} \subseteq V(R)$ for every $R$, partition $V(R)$ into 4 disjoint pools:
- $C_W = \{d6, f6\}$ (size `2`, dark),
- $C_B = \{d3, f3\}$ (size `2`, light),
- $U_L = V_L(R) \setminus C_B$ (size $L_R - 2$, light),
- $U_D = V_D(R) \setminus C_W$ (size $D_R - 2$, dark).

Let $s = \text{stm} \oplus p_R$.

1. **Non-check candidates** (no `wN` in $C_W$, no `bN` in $C_B$): let $w_0 \in \{0,1,2\}$ be the number of `wN` in $C_B$ (light) and $b_0 \in \{0,1,2\}$ be the number of `bN` in $C_W$ (dark). Placing the remaining $m = 4 - w_0 - b_0$ knights ($2 - w_0$ White, $2 - b_0$ Black) into $U_L \cup U_D$ with required light parity $(s + w_0) \bmod 2$ gives:
   $$N_{\text{cand}}^{\text{none}}(R, \text{stm}) = \sum_{w_0=0}^{2}\sum_{b_0=0}^{2} \binom{2}{w_0}\binom{2}{b_0}\binom{4-w_0-b_0}{2-w_0} E\!\left(L_R-2,\, D_R-2,\, 4-w_0-b_0,\, (s+w_0)\bmod 2\right).$$

2. **WTM White-in-check candidates** ($\text{stm}=0$, $s = p_R$): exactly 1 `bN` sits in $C_B$ (`2` choices, contributing `+1` light), the remaining 1 square of $C_B$ holds $w_0 \in \{0,1\}$ White knights, $C_W$ holds $b_0 \in \{0,1\}$ Black knights (the second `bN`), and the remaining $m = 3 - w_0 - b_0$ knights sit in $U_L \cup U_D$:
   $$N_{\text{cand}}^{\text{wchk}}(R) = 2 \sum_{w_0=0}^{1}\sum_{b_0=0}^{1} \binom{1}{w_0}\binom{2}{b_0}\binom{3-w_0-b_0}{2-w_0} E\!\left(L_R-2,\, D_R-2,\, 3-w_0-b_0,\, (p_R + 1 + w_0)\bmod 2\right).$$

3. **BTM Black-in-check candidates** ($\text{stm}=1$, $s = 1 - p_R$): exactly 1 `wN` sits in $C_W$ (`2` choices, contributing `0` light), the remaining 1 square of $C_W$ holds $b_0 \in \{0,1\}$ Black knights, $C_B$ holds $w_0 \in \{0,1\}$ White knights (the second `wN`), and the remaining $m = 3 - w_0 - b_0$ knights sit in $U_L \cup U_D$:
   $$N_{\text{cand}}^{\text{bchk}}(R) = 2 \sum_{w_0=0}^{1}\sum_{b_0=0}^{1} \binom{2}{w_0}\binom{1}{b_0}\binom{3-w_0-b_0}{1-w_0} E\!\left(L_R-2,\, D_R-2,\, 3-w_0-b_0,\, (1 - p_R + w_0)\bmod 2\right).$$

**Exact Check-Count Identity (`PROVEN`).** For every rook state $R \in \{0, 1, 2\}^4$, $N_{\text{cand}}^{\text{wchk}}(R) = N_{\text{cand}}^{\text{bchk}}(R)$ identically! Indeed, letting $\sigma = (p_R + 1) \bmod 2 = (1 - p_R) \bmod 2$, expanding both sums over $(w_0, b_0) \in \{0, 1\}^2$ gives the exact same four coefficients:
$$2\Big[3\,E(L_R-2, D_R-2, 3, \sigma) + 2\,E(L_R-2, D_R-2, 2, 1-\sigma) + 2\,E(L_R-2, D_R-2, 2, \sigma) + 2\,E(L_R-2, D_R-2, 1, 1-\sigma)\Big].$$

### Five-Class Closed-Form Summary Across All 81 Rook States (`COMPUTED` from exact formulas)

Every rook state $R$ falls into one of 5 equivalence classes determined by $(L_R, D_R, p_R)$:

| $(L_R, D_R, p_R)$ | # Rook States | `cand_WTM_none` | `cand_BTM_none` | `wchk` = `bchk` | Sum per $R$ | Class Subtotal |
|---|---:|---:|---:|---:|---:|---:|
| `(18, 18, 0)` | 33 | 140,593 | 139,776 | 16,928 | 314,225 | 10,369,425 |
| `(17, 19, 1)` | 20 | 139,872 | 140,497 | 16,834 | 314,037 | 6,280,740 |
| `(19, 17, 1)` | 20 | 139,872 | 140,497 | 17,022 | 314,413 | 6,288,260 |
| `(16, 20, 0)` | 4 | 140,233 | 140,136 | 16,764 | 313,897 | 1,255,588 |
| `(20, 16, 0)` | 4 | 140,233 | 140,136 | 17,092 | 314,553 | 1,258,212 |
| **Total** | **81** | **11,356,313** | **11,353,576** | **1,371,168** | — | **25,452,225** |

Thus the total candidate space (satisfying conditions (i)–(iv)) has exact size **`25,452,225`**.

---

## 5. Exact Classification of All 51 1-Ply Retro-Blocked Obstructions ($\mathcal{B}_{51}$)

Not every candidate state is reachable: a state $P \neq S_0$ can be reached only if the side that just moved, $X = \text{stm}(P) \oplus 1$, has at least one legal 1-ply predecessor move in $G_{\text{home}}$.

### Lemma 5a (No Check-Leaf Obstructions — `PROVEN`)
*Every single-check candidate state $P$ has at least one legal non-check 1-ply predecessor $P'$ in $G_{\text{home}}$ that is NOT 1-ply retro-blocked.*

**Proof.** Suppose $P$ is BTM with a single `wN` on $c \in C_W = \{d6, f6\}$ (WTM with `bN` on $\{d3, f3\}$ is symmetric). The knight neighbours of $c$ in `a3..h6` are:
- `d6`: `{b5, c4, e4, f5}` (4 squares),
- `f6`: `{d5, e4, g4, h5}` (4 squares),
all disjoint from $C_W$ and from the 8 rank-1/8 rook squares. Only 3 other knights exist on the board, so at least $4 - 3 = 1$ neighbour $v$ is empty. Unmoving the checking `wN` from $c$ to $v$ yields a valid WTM non-check candidate state $P'$ (neither king is in check because the other `wN` is not in $C_W$, and no `bN` is in $C_B$ since `wKe1` was not in check in $P$).

Could $P'$ itself lie in $\mathcal{B}_{51}$ (the 24 WTM retro-blocked states below)? Inspecting the `wN` (blocker) locations in all 10 non-empty WTM patterns of $\mathcal{B}_{51}$, the union of all `wN` squares is `{b3, g3, b6, g6, h3, f4, g5, f5}`. Its intersection with `{d5, e4, g4, h5}` (`f6` origins) is **empty**, and its intersection with `{b5, c4, e4, f5}` (`d6` origins) is solely `{f5}`, which occurs only in template `II.1'` (`bN = {h8, h4}`, `wN = {g6, f5}`). If $P$ has `bN = {h8, h4}` and `wN = {g6, d6}`, then `b5, c4, e4` are all empty, so unmoving `d6 -> b5` yields a non-check WTM predecessor outside $\mathcal{B}_{51}$. Symmetrically, for WTM `w_in_check`, the union of all `bN` squares in the 27 BTM states of $\mathcal{B}_{51}$ is `{b3, g3, b6, g6, h6, f4, g4, f5}`, disjoint from `f3`'s origins `{d4, e5, g5, h4}` and intersecting `d3`'s origins `{b4, c5, e5, f4}` only at `f4` (template `II.1`, `wN = {h1, h5}`, `bN = {g3, f4}`), where `b4, c5, e5` are all empty so `d3 -> b4` avoids $\mathcal{B}_{51}$. $\square$

### Theorem 5 (Complete Classification of 1-Ply Retro-Blocked Non-Check States — `PROVEN`)
*Let $P \neq S_0$ be a non-check candidate state with rook state $R$, side-to-move $Y = \text{stm}(P)$, previous mover $X = Y \oplus 1$, $X$-knights at $\{u_1, u_2\}$, and $Y$-knights at $\{y_1, y_2\}$. For $u \in V(R) \setminus C_X$, define the set of valid knight origins*
$$\text{Orig}_X(u; R) := \big(\text{KnightAdj}(u) \cap V(R)\big) \setminus C_X,$$
*and let $P_{\text{req}}(X; R)$ be the set of partner squares (in $V(R)$) of every $X$-rook whose castling right is lost (`r_i ∈ {1, 2}`). Then $P$ has **zero legal 1-ply predecessors** in $G_{\text{home}}$ if and only if:*
$$\Big(\text{Orig}_X(u_1; R) \cup \text{Orig}_X(u_2; R) \cup P_{\text{req}}(X; R)\Big) \setminus \{u_1, u_2\} \subseteq \{y_1, y_2\}. \tag{$\star$}$$
*The complete solution set of $(\star)$ over all non-check candidate states has cardinality **exactly 51** (`27` BTM with White trapped + `24` WTM with Black trapped), partitioned into 3 geometric families (22 mirror-paired templates, 20 non-empty).*

**Proof.**
A predecessor move by an $X$-rook exists iff that rook has lost its castling right (`r_i ∈ {1, 2}`) and its partner square in $V(R)$ is empty; thus no $X$-rook can unmove iff $P_{\text{req}}(X; R) \subseteq \{u_1, u_2, y_1, y_2\}$. A predecessor move by $X$'s knight at $u_i$ exists iff some valid non-checking origin $v \in \text{Orig}_X(u_i; R)$ is empty (note $v \notin C_X$ is necessary because $Y$'s king could not already be in check before $X$'s move); thus neither $X$-knight can unmove iff $\text{Orig}_X(u_1; R) \cup \text{Orig}_X(u_2; R) \subseteq \{u_1, u_2, y_1, y_2\}$. Combining gives $(\star)$, which immediately forces the cardinality bound
$$\big|\big(\text{Orig}_X(u_1; R) \cup \text{Orig}_X(u_2; R)\big) \setminus \{u_1, u_2\}\big| \le 2.$$

We solve this inequality exhaustively for $X = \text{White}$ (BTM, $C_W = \{d6, f6\}$); $X = \text{Black}$ (WTM, $C_B = \{d3, f3\}$) is the exact vertical mirror `rank r <-> 9 - r` (which flips `e1 <-> e8` and `C_W <-> C_B`, though **not** parity, because $S_0$ is WTM and vertical reflection flips all 8 mobile square colours, preserving $\Phi_W \oplus \Phi_B$!).

For $X = \text{White}$, the exact list of squares $u \in V(R) \setminus C_W$ with $|\text{Orig}_W(u; R)| \le 3$ is:
- **Degree 1 (5 squares):**
  - `a1` $\to \{b3\}$ (requires $r_0 = 1$), `h1` $\to \{g3\}$ (requires $r_1 = 1$),
  - `a8` $\to \{b6\}$ (requires $r_2 = 1$), `h8` $\to \{g6\}$ (requires $r_3 = 1$),
  - **`g8` $\to \{h6\}$** (requires $r_3 \ne 1$; its other knight neighbour `f6` lies in $C_W$!).
- **Degree 2 (up to 8 squares):**
  - Always degree 2: `b1` $\to \{a3, c3\}$, `g1` $\to \{f3, h3\}$, `b8` $\to \{a6, c6\}$, **`h5` $\to \{g3, f4\}$** (loses `f6 ∈ C_W`!).
  - Degree 2 when adjacent rook occupies rank 1/8 inner square: `a3` $\to \{c4, b5\}$ ($r_0=1$), `h3` $\to \{f4, g5\}$ ($r_1=1$), `a6` $\to \{b4, c5\}$ ($r_2=1$), `h6` $\to \{g4, f5\}$ ($r_3=1$).
- **Degree 3 (only eligible if $u_1 \sim u_2$):** `a3, h3, a4, g4, h4, a5, b5, a6, h6`.

Now consider all pairs $\{u_1, u_2\}$:
- **Family I (Two non-adjacent degree-1 squares):** Of the $\binom{5}{2} = 10$ pairs from `{a1, h1, a8, h8, g8}`, `{h8, g8}` cannot coexist because `bRh8` occupies one of them. The remaining **9** pairs all have disjoint singleton origins (so $\{y_1, y_2\}$ is uniquely determined, size 2). None of `{b1, g1}` is ever occupied by a knight, so each White rook $r_0, r_1$ satisfies $r_i = 1$ if its corner is in $\{u_1, u_2\}$ and $r_i = 0$ otherwise. Counting parity-valid $(r_2, r_3)$ gives `4+1+1+4+1+1+4+0+2 = 18` BTM states (`{a8, h8}` yields `0` because $r_0=r_1=0, r_2=r_3=1$ forces WTM parity!). Mirroring for $X = \text{Black}$ gives `5+2+2+2+2+2+2+1+0 = 18` WTM states (`{a1, g1}` yields `0` by parity).
- **Family II (Non-adjacent pair with at least one degree-2 square):** Since no two degree-2 squares share the exact same 2-element origin set, the only possibility is a degree-1 square whose unique origin lies inside a degree-2 square's 2-element origin set. Testing all 5 degree-1 origins `{b3, g3, b6, g6, h6}` against all 8 degree-2 origin sets finds a **unique** match: **`h1` ($\to \{g3\}$) + `h5` ($\to \{g3, f4\}$)**, blocked by `bN` on `{g3, f4}` (`r_0=0, r_1=1`, $d_B$ even $\implies$ **5** BTM states). Mirror for $X = \text{Black}$: **`h8` + `h4`**, blocked by `wN` on `{g6, f5}` (`r_2=0, r_3=1`, $d_W$ odd $\implies$ **4** WTM states). *(Note: the queenside mirror `{a1, a5}` fails because `c6 ∉ C_W`, leaving `a5` with degree 3 = `{b3, c4, c6}`!)*
- **Family III (Adjacent pair $u_1 \sim u_2$):** Both $u_1, u_2$ must have $|\text{Orig}_W| \le 3$ (else removing one neighbour leaves $\ge 3 > 2$). Checking every knight edge among vertices of degree $\le 3$:
  - `g8`–`h6` ($r_3 \ne 1$): $\text{Orig}_W(g8)\setminus\{h6\} = \emptyset$, $\text{Orig}_W(h6)\setminus\{g8\} = \{g4, f5\}$ (size `2`!) $\implies$ **unique solution**, blocked by `bN` on `{g4, f5}` (`r_0=r_1=0`, $r_2, r_3 \in \{0, 2\}$ $\implies$ **4** BTM states, including the unique unreachable `KQkq` state `r1bqkbNr/pppppppp/7N/5n2/6n1/8/PPPPPPPP/R1BQKB1R b KQkq -`!).
  - Every other edge has external union size $\ge 3$: `b1`–`a3` (`{c3,c4,b5}`), `g1`–`h3` (`{f3,f4,g5}`), `b8`–`a6` (`{c6,b4,c5}`), `a3`–`b5` ($\supseteq\{c4,c3,d4\}$), `h6`–`g4` ($\supseteq\{f5,e3,e5\}$), and every corner-to-rank-3/6 edge (`a1`–`b3`, `h1`–`g3`, `a8`–`b6`, `h8`–`g6`) attaches to a degree-4 vertex.
  - Mirror for $X = \text{Black}$: **`g1`–`h3`** blocked by `wN` on `{g5, f4}` (`r_2=r_3=0, r_1 \in \{0,2\}, r_0 = 1$ $\implies$ **2** WTM states).

Summing all three families: $(18 + 5 + 4) = 27$ BTM + $(18 + 4 + 2) = 24$ WTM = **51** states. (Cross-checked both by exhaustive algebraic solution of $(\star)$ in `formula_count.py` and by zero-filter `python-chess` 1-ply retro check on all `51/51` witnesses in `verify_proof_lemmas.py`.) $\square$

### Complete 22-Template Table of $\mathcal{B}_{51}$

| Template | Side Trapped (STM) | Trapped Knights ($X$) | Blockers ($Y$) | Forced Rooks | Free Parity Choices | Count |
|---|---|---|---|---|---|---:|
| `I.1` | W (BTM) | `a1, h1` | `b3, g3` | $r_0=r_1=1$ | $d_B$ odd | 4 |
| `I.2` | W (BTM) | `a1, a8` | `b3, b6` | $r_0=1, r_1=0, r_2=1$ | $r_3=1$ | 1 |
| `I.3` | W (BTM) | `a1, h8` | `b3, g6` | $r_0=1, r_1=0, r_3=1$ | $r_2=1$ | 1 |
| `I.4` | W (BTM) | `a1, g8` | `b3, h6` | $r_0=1, r_1=0, r_3 \in \{0,2\}$ | $r_2 \in \{0,2\}$ | 4 |
| `I.5` | W (BTM) | `h1, a8` | `g3, b6` | $r_0=0, r_1=1, r_2=1$ | $r_3=1$ | 1 |
| `I.6` | W (BTM) | `h1, h8` | `g3, g6` | $r_0=0, r_1=1, r_3=1$ | $r_2=1$ | 1 |
| `I.7` | W (BTM) | `h1, g8` | `g3, h6` | $r_0=0, r_1=1, r_3 \in \{0,2\}$ | $r_2 \in \{0,2\}$ | 4 |
| `I.8` | W (BTM) | `a8, h8` | `b6, g6` | $r_0=r_1=0, r_2=r_3=1$ | parity impossible | 0 |
| `I.9` | W (BTM) | `a8, g8` | `b6, h6` | $r_0=r_1=0, r_2=1, r_3 \in \{0,2\}$ | parity holds | 2 |
| `II.1` | W (BTM) | `h1, h5` | `g3, f4` | $r_0=0, r_1=1$ | $d_B$ even | 5 |
| `III.1` | W (BTM) | `g8, h6` | `g4, f5` | $r_0=r_1=0, r_3 \in \{0,2\}$ | $r_2 \in \{0,2\}$ | 4 |
| `I.1'` | B (WTM) | `a8, h8` | `b6, g6` | $r_2=r_3=1$ | $d_W$ even | 5 |
| `I.2'` | B (WTM) | `a8, a1` | `b6, b3` | $r_2=1, r_3=0, r_0=1$ | $r_1 \in \{0,2\}$ | 2 |
| `I.3'` | B (WTM) | `a8, h1` | `b6, g3` | $r_2=1, r_3=0, r_1=1$ | $r_0 \in \{0,2\}$ | 2 |
| `I.4'` | B (WTM) | `a8, g1` | `b6, h3` | $r_2=1, r_3=0, r_1 \in \{0,2\}$ | $r_0=1$ | 2 |
| `I.5'` | B (WTM) | `h8, a1` | `g6, b3` | $r_2=0, r_3=1, r_0=1$ | $r_1 \in \{0,2\}$ | 2 |
| `I.6'` | B (WTM) | `h8, h1` | `g6, g3` | $r_2=0, r_3=1, r_1=1$ | $r_0 \in \{0,2\}$ | 2 |
| `I.7'` | B (WTM) | `h8, g1` | `g6, h3` | $r_2=0, r_3=1, r_1 \in \{0,2\}$ | $r_0=1$ | 2 |
| `I.8'` | B (WTM) | `a1, h1` | `b3, g3` | $r_2=r_3=0, r_0=r_1=1$ | parity holds | 1 |
| `I.9'` | B (WTM) | `a1, g1` | `b3, h3` | $r_2=r_3=0, r_0=1, r_1 \in \{0,2\}$ | parity impossible | 0 |
| `II.1'` | B (WTM) | `h8, h4` | `g6, f5` | $r_2=0, r_3=1$ | $d_W$ odd | 4 |
| `III.1'` | B (WTM) | `g1, h3` | `g5, f4` | $r_2=r_3=0, r_1 \in \{0,2\}$ | $r_0=1$ | 2 |
| **Total** | — | — | — | — | — | **51** |

*(Remark on asymmetry: why does BTM have 27 unreachables while WTM has 24? Because $S_0$ is WTM, vertical colour-swap reflection preserves $\Phi_W \oplus \Phi_B$; hence any fixed rook pattern that yields BTM parity for White trapped ALSO yields BTM parity for its mirror — requiring a rook-parity shift to become a WTM Black-trapped state. This swaps $d_{\text{opp}}$ even [`5` states] vs odd [`4` states], and `(0,2)x(0,2)` [`4` states] vs `{1}x(0,2)` [`2` states], producing the exact asymmetry `27 - 24 = 3`!)*

---

## 6. Sufficiency Proof: Every Candidate Outside $\mathcal{B}_{51}$ Is Reachable (`PROVEN`)

By Lemma 5a, every single-check candidate state has a legal 1-ply non-check predecessor outside $\mathcal{B}_{51}$. It therefore suffices to prove that **every non-check candidate state $P \notin \mathcal{B}_{51}$ is reachable from $S_0$** — equivalently, that from $P$ there is a finite sequence of legal **reverse** moves in $G_{\text{home}}$ to a canonical hub $H(R^*, \text{stm}^*)$, together with a legal forward sequence from $S_0$ to $H(R^*, \text{stm}^*)$.

### Lemma 6.1 (Constructive Reachability of All 162 Canonical Hubs from $S_0$ — `PROVEN`)
Define the 28-square common safe middle core
$$M_0 := \{a3\text{..}h6\} \setminus \{d3, f3, d6, f6\}.$$
For every rook-castling state $R \in \{0,1,2\}^4$ and $\text{stm} \in \{0,1\}$, define the canonical hub $H(R, \text{stm})$ with rook state $R$, side-to-move $\text{stm}$, Black knights at `{c5, d5}`, and White knights at:
- $K_{\text{even}}$: `{c4, d4}` if $\text{stm} = p_R$ ($k_L = 2 \equiv 0 \pmod 2$),
- $K_{\text{odd}}$: `{c4, f5}` if $\text{stm} \neq p_R$ ($k_L = 3 \equiv 1 \pmod 2$).
*(Note that `d4 <-> f5` is a single legal knight move, and all 5 squares `{c4, d4, f5, c5, d5}` lie in $M_0$.)*

**Construction:**
1. Play the 8-ply legal opening `1. Na3 Na6 2. Nc4 Nc5 3. Nf3 Nf6 4. Nd4 Nd5`, reaching $H((0,0,0,0), \text{WTM})$ with all rank-1/8 rook corridors completely clear of knights.
2. Execute the required rook moves (`r_i` steps per rook: `0`, `1` [`a1b1` etc.], or `2` [`a1b1, b1a1` etc.]), padding Black's move list with an **even** number of safe bounces `c5 <-> a4` (disjoint from `{c4, d4, f5, d5}`) and padding White's move list with `d4 <-> f5` (ending on `d4` if even, `f5` if odd) so that $W_{\text{tot}} = B_{\text{tot}} + \text{stm}$.

Because $\Phi_W \oplus \Phi_B$ tracks exact parity, White automatically finishes on `{c4, d4}` when $\text{stm} = p_R$ and on `{c4, f5}` when $\text{stm} \neq p_R$, reaching all `162/162` canonical hubs in at most 18 plies (independently replayed in `python-chess` in `verify_proof_lemmas.py`: `162/162 PASS`). $\square$

### Lemma 6.2 (2-Indistinguishable-Token Spanning-Tree Lemma — `PROVEN`)
*On any connected graph $H$ with $|V(H)| \ge 2$, two indistinguishable tokens can slide along edges of $H$ (never colliding) from any 2-subset $A = \{a_1, a_2\}$ to any 2-subset $B = \{b_1, b_2\}$.*

**Proof.** Fix a spanning tree $T$ of $H$. Match $A$ to $B$ to minimize $d_T(a_1, b_1) + d_T(a_2, b_2)$, and let $P_1, P_2$ be the unique paths in $T$ from $a_1 \to b_1$ and $a_2 \to b_2$. We cannot have both $a_2 \in P_1$ and $a_1 \in P_2$, for then $d_T(a_1, b_2) + d_T(a_2, b_1) = d_T(a_1, b_1) + d_T(a_2, b_2) - 2 d_T(a_1, a_2) < d_T(a_1, b_1) + d_T(a_2, b_2)$, contradicting minimality. Without loss of generality $a_2 \notin P_1$, so slide $a_1$ along $P_1$ to $b_1$, reaching $\{b_1, a_2\}$. If $b_1 \notin P_2$, slide $a_2$ along $P_2$ to $b_2$ and finish. If $b_1 \in P_2$, split the simple path $P_2$ at $b_1$ into $Q_1: a_2 \leadsto b_1$ and $Q_2: b_1 \leadsto b_2$; slide $b_1$ along $Q_2$ to $b_2$ (avoiding $a_2$), then slide $a_2$ along $Q_1$ to $b_1$ (avoiding $b_2$), arriving at $\{b_2, b_1\} = B$. $\square$

### Lemma 6.3 (Connectivity of All 4-Knight States Inside $M_0$ — `PROVEN`)
*For any fixed rook state $R$, every valid-parity state $P$ with all 4 knights inside $M_0$ can reach $H(R, \text{stm}^*)$ (for some $\text{stm}^* \in \{0,1\}$; in fact preserving $R$) via alternating legal knight moves inside $M_0$ (which are identically reversible!).*

**Proof.** Direct inspection of the 28-vertex bipartite knight graph $K(M_0)$ (independently verified in `verify_proof_lemmas.py`) establishes:
1. $K(M_0)$ is **2-connected** (0 cut-vertices), has $\delta(K(M_0)) = 2$, and has exactly **6 two-vertex cuts**: `{c4, b5}`, `{b4, c5}`, `{f4, g5}`, `{f5, g6}`, `{g3, f4}`, `{g4, f5}` (each isolating a single degree-2 vertex in `{a3, a6, h3, h4, h5, h6}`, and each containing a degree-5 vertex in `{c4, c5, f4, f5}`).
2. Call a pair $Q = \{q_1, q_2\} \subset M_0$ **free** if its external neighbourhood $|(N_{M_0}(q_1) \cup N_{M_0}(q_2)) \setminus \{q_1, q_2\}| \ge 4$. Exactly **8** pairs in $M_0$ are non-free (each of external size 3, disjoint from the 6 cut-pairs): `{a3, b5}`, `{b4, a6}`, `{g3, h5}`, `{h3, g5}`, `{h3, h5}`, `{g4, h6}`, `{h4, g6}`, `{h4, h6}`.
3. **Free-Pair Simulation:** Whenever side $\bar{S}$ occupies a **free** pair $Q$, for any empty square $v \in M_0$, at least $4 - 3 = 1$ external neighbour $y \neq v$ of $Q$ is unoccupied; hence any single-step move $u \to v$ by side $S$ in $M_0 \setminus Q$ can be executed without changing $Q$ (in 1 ply if $S$ to move; in 3 plies $\bar{S}: q \to y$, $S: u \to v$, $\bar{S}: y \to q$ if $\bar{S}$ to move). Combined with Lemma 6.2, whenever $\bar{S}$ sits on a **free non-cut** pair $Q$, side $S$ can move its 2 knights to **any** 2-subset of $M_0 \setminus Q$!
4. Define the disjoint sanctuaries $S_B = \{a4, c3, a5\}$ (`a4 <-> c3`), $S_W = \{h5, g3, h4\}$ (`h5 <-> g3`), $H_B = \{c5, d5, a4\}$ (`c5 <-> a4`), and the 5-square central set $\text{MID}_5 = \{c4, d4, e4, d5, e5\}$ (disjoint from $S_B$). Every one of the $\binom{5}{2} = 10$ pairs in $\text{MID}_5$ is **free and non-cut**, and $M_0 \setminus S_B$, $M_0 \setminus S_W$, $M_0 \setminus H_B$ are all **connected**.
5. **Five-step routing to $H(R, \cdot)$:**
   - *Step 1:* If $B$ is one of the 14 bad pairs (6 cut-pairs or 8 non-free pairs), move $B$ into a free non-cut pair in $\le 2$ Black moves inside $M_0$: exhaustive check over all $14 \times \binom{26}{2} = 4{,}550$ `(bad B, W)` configurations (`verify_proof_lemmas.py`) shows that `4,544/4,550` escape to a free non-cut pair in **1** Black move (including all `6 × 325 = 1,950` cut-pair configurations via their degree-5 vertex in `{c4, c5, f4, f5}`), while the remaining **6** configurations (`{a3,b5}`/`{c3,d4}`, `{g3,h5}`/`{e4,f5}`, `{h3,g5}`/`{e4,e6}`, `{b4,a6}`/`{d5,c6}`, `{g4,h6}`/`{e3,e5}`, `{h4,g6}`/`{f4,e5}`) step on Black's 1st move onto a cut-pair containing a degree-5 vertex and therefore escape to a free non-cut pair on Black's **2nd** move (with White making any legal move in $M_0$ in between, which always exists since every pair in $M_0$ has external neighbourhood $\ge 3 > 2$).
   - *Step 2:* Now $B$ is free and non-cut; since $|\text{MID}_5 \setminus B| \ge 3$, pick any 2-subset $W^* \subset \text{MID}_5 \setminus B$ and slide White to $W^*$ via Free-Pair Simulation + Lemma 6.2.
   - *Step 3:* Now $W = W^*$ is free, non-cut, and disjoint from $S_B$; slide Black to `{a4, a5}` (leaving `c3` empty).
   - *Step 4:* Now $B = \{a4, a5\}$ (free, non-cut, with bounce `a4 <-> c3` inside $S_B$); slide White in $M_0 \setminus S_B$ to `{h5, h4}` (leaving `g3` empty).
   - *Step 5:* Now $W = \{h5, h4\}$ (bounce `h5 <-> g3` inside $S_W$); slide Black in $M_0 \setminus S_W$ to `{c5, d5}` (leaving `a4` empty), and finally slide White in $M_0 \setminus H_B$ (with Black bouncing `c5 <-> a4`) to `{c4, d4}` or `{c4, f5}` matching exact parity — arriving at $H(R, \text{stm}^*)$!
   Because every move in Steps 1–5 is a legal knight move inside $M_0$, reversing the entire sequence reaches $P$ from $H(R, \text{stm}^*)$! $\square$

### Lemma 6.4 (Evacuation of Outer Squares into $M_0$ — `PROVEN`)
*From every non-check candidate state $P \notin \mathcal{B}_{51}$, there exists a finite sequence of legal reverse moves in $G_{\text{home}}$ reaching a state with all 4 knights inside $M_0$ (i.e., outer-knight count $O(P) = 0$).*

**Proof.** Let $O(P) \in \{0, 1, 2, 3, 4\}$ be the number of knights of $P$ lying outside $M_0$ (i.e., on $E(R) \subset \{a1,b1,g1,h1,a8,b8,g8,h8\}$, or `wN ∈ C_B`, or `bN ∈ C_W`). We show by induction on $O(P)$ that whenever $O(P) \ge 1$ and $P \notin \mathcal{B}_{51}$, a short sequence of legal reverse moves strictly reduces $O(P)$ without entering $\mathcal{B}_{51}$:

First note the **Anti-Trap Fact** (`PROVEN`, independently verified on all 349 forward successors of $\mathcal{B}_{51}$ in `verify_proof_lemmas.py`): in every state $Q \in \mathcal{B}_{51}$, both blocker knights of $Y$ have $\ge 2$ empty neighbours in $M_0$; hence after any 1 forward move $Q \to P'$, $P'$ has $\ge 3$ legal 1-ply knight predecessors **outside $\mathcal{B}_{51}$**, and moreover no state with $O = 0$ lies in $\mathcal{B}_{51}$ (since every template of $\mathcal{B}_{51}$ places at least one knight in $E(R)$).

Now check $O(P) \in \{4, 3, 2, 1\}$ with reverse-mover $X = \text{stm}(P) \oplus 1$:
- **$O(P) = 4$:** $M_0$ is completely empty. Every outer square $u \notin M_0$ has $\ge 1$ valid origin in $M_0$, so either of $X$'s knights immediately steps back into $M_0$, reducing $O$ to $3$.
- **$O(P) = 3$:** Exactly 1 knight $m$ sits in $M_0$, so all $\ge 2$ of $m$'s neighbours in $M_0$ are empty. If $m$ belongs to $X$: either $X$'s outer knight is unblocked (step into $M_0 \implies O = 2$), or $m$ itself is its blocker (move $m$ in $M_0$, then after $Y$ moves its outer knight into $M_0$, $O = 2$). If $m$ belongs to $Y$: both $X$-knights sit outside $M_0$; since the 6 degree-1 outer squares have pairwise distinct origins (`b3, g3, b6, g6, h6, h3`) and every other outer square has $\ge 2$ origins in $M_0$, the single knight $m$ can block at most one of $X$'s two outer knights — the other steps immediately into $M_0$ ($O = 2$).
- **$O(P) = 2$:** Exactly 2 knights sit in $M_0$.
  - *Split (1 $X$-knight, 1 $Y$-knight outside):* Each knight in $M_0$ has degree $\ge 2$ in $M_0$, hence $\ge 1$ empty neighbour in $M_0$. If $X$'s outer knight $u$ is unblocked, step into $M_0$ ($O = 1$). Otherwise its blocker(s) lie among the 2 knights in $M_0$; moving $X$'s inner knight off (if it blocks $u$) or to an empty $M_0$-neighbour (passing reverse turn to $Y$, who moves its blocker off $u$'s origin, or steps its own outer knight into $M_0$) unblocks $u$ and reduces $O$ to $1$.
  - *Both $X$-knights outside, both $Y$-knights inside:* If either $X$-knight is unblocked, step into $M_0$ ($O = 1$). If both are blocked by $Y$, then because $P \notin \mathcal{B}_{51}$, an $X$-rook must have a legal reverse move; unmoving that rook passes turn to $Y$, whose two knights in $M_0$ have $\ge 3$ empty neighbours in $M_0$, so $Y$ steps a blocker aside and $X$ steps into $M_0$ ($O = 1$).
  - *Both $Y$-knights outside, both $X$-knights inside:* $X$'s two knights in $M_0$ have $\ge 3$ empty neighbours in $M_0$. Moving an $X$-knight off a blocker of $Y$ (or avoiding an already empty origin of $Y$) lets $Y$ immediately step into $M_0$ ($O = 1$).
- **$O(P) = 1$:** Exactly 1 knight (side $S$, square $u$) lies outside $M_0$, and 3 knights lie in $M_0$. Note that every non-`h6/h3` blocking square (`b3, g3, b6, g6` deg 3; `c3, c6, d4, ...` deg $\ge 4$) has $\ge 1$ empty neighbour in $M_0$ even with 2 other knights in $M_0$, while if `h6` (resp. `h3`) has both `{g4, f5}` (resp. `{g5, f4}`) occupied, those two squares each have $\ge 2$ empty neighbours in $M_0$.
  - If $X = S$: if $u$ is unblocked, step into $M_0$ ($O = 0$). If $u$ is blocked and $S$'s inner knight $w_2 \in M_0$ has an empty move in $M_0$, moving $w_2$ either unblocks $u$ directly (if $w_2$ blocked $u$), frees `h6`/`h3` (if $w_2 \in \{g4,f5\}$/`{g5,f4}`), or passes turn to $\bar{S}$ who moves its blocker off $u$'s origin, after which $u$ steps into $M_0$ ($O = 0$). If both $u$ and $w_2$ are blocked (Templates II/III), then $P \notin \mathcal{B}_{51}$ guarantees an $S$-rook reverse move, passing turn to $\bar{S}$ to move its blocker off and yielding $O = 0$.
  - If $X = \bar{S}$: $\bar{S}$'s two knights in $M_0$ have $\ge 3 - 1 = 2$ empty moves in $M_0$. If $u$ is unblocked, $\bar{S}$ makes an empty move in $M_0$ avoiding an empty origin of $u$, and $S$ steps $u \to M_0$ ($O = 0$). If $u$ is blocked by an $\bar{S}$-knight, $\bar{S}$ moves that blocker aside (or frees `g4`/`f5` first if `h6` is boxed in), unblocking $u$ for $S$ to step into $M_0$ ($O = 0$). If $u$ is blocked only by $S$'s own knight $w_2$, $\bar{S}$ moves in $M_0$ leaving $w_2$ an exit, $S$ moves $w_2$ aside, $\bar{S}$ avoids the vacated origin, and $S$ steps $u \to M_0$ ($O = 0$).

By induction, every $P \notin \mathcal{B}_{51}$ reaches $O = 0$, hence by Lemma 6.3 reaches $H(R^*, \text{stm}^*)$, hence by Lemma 6.1 is reachable from $S_0$. Combining Necessity (Lemmas 1–4, Theorem 5) and Sufficiency (Lemma 5a, Lemmas 6.1–6.4) proves the Main Theorem completely. $\square$
