# Formal Soundness Proofs for New Pre-Stage-1 Filters (Experiment 029)

All soundness theorems below are **PROVEN** under the fixed legal-position definition **DECISIONS.md D1**:
- Standard initial position $S_0 = \text{\texttt{rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -}}$.
- A position $P = (B, \text{stm}, \text{castle}, \text{ep})$ is **legal** iff there exists a finite legal chess game $G = (S_0 = P_0 \xrightarrow{m_1} P_1 \xrightarrow{m_2} \dots \xrightarrow{m_T} P_T = P)$ ($T \ge 0$).
- **Historical castling rights (`castle`)**: bit `K` (`Q`) is set iff White's king on `e1` and rook on `h1` (`a1`) have never moved or been captured during $m_1, \dots, m_T$; symmetrically `k` (`q`) for Black's `e8` and `h8` (`a8`).
- **Strictly legal en passant right (`ep`)**: `ep != 0` iff $T \ge 1$, the last move $m_T$ was a two-square pawn advance by $\overline{\text{stm}}$ across square `ep`, **and** at least one strictly legal en passant capture onto `ep` exists in $P$.

Throughout, board coordinates use file $f \in \{0,\dots,7\}$ (`a`..`h`) and row $r \in \{0,\dots,7\}$ where $r=0$ is rank 8 and $r=7$ is rank 1; square index is $\text{sq} = 8r + f$. A square is **dark** iff $(f + r) \bmod 2 = 1$ (e.g., `a1`: $f=0,r=7 \Rightarrow$ dark; `h1`: $f=7,r=7 \Rightarrow$ light; `a8`: $f=0,r=0 \Rightarrow$ light).

Each proposed rule **N1–N4** is **NEW** relative to `experiments/016-native-generator/cprgen.cpp` (which already checks `adjK`, `ntmChk`, `tm3`, `budTrapped`, `cornerB`, `epBad`, `pawnCap`, `trompDbl`, `retro1`). Every rule returns `REJECT` only when no legal game $G$ from $S_0$ to $P$ can exist (**soundness = zero false rejections**).

---

## 0. Preliminaries: Static Obstacles, Capture Accounting, and Symmetry

Let $G = (P_0, \dots, P_T = P)$ be any legal game reaching $P$.

### Lemma 0.1 (Continuously Occupied Static Obstacle Set `BLOCKED`) — **PROVEN**
Define the subset of squares $\mathcal{B}(P) \subseteq \{0,\dots,63\}$ (`bi.blocked` in `prefilters.cpp`):
1. For each $f \in \{0,\dots,7\}$: $(f, r=6) \in \mathcal{B}(P)$ iff $B[48+f] = \text{'P'}$ (White pawn on rank 2).
2. For each $f \in \{0,\dots,7\}$: $(f, r=1) \in \mathcal{B}(P)$ iff $B[8+f] = \text{'p'}$ (Black pawn on rank 7).
3. If `castle` contains `K`, then `e1` ($60$) and `h1` ($63$) $\in \mathcal{B}(P)$; if `Q`, then `e1` ($60$) and `a1` ($56$) $\in \mathcal{B}(P)$; if `k`, then `e8` ($4$) and `h8` ($7$) $\in \mathcal{B}(P)$; if `q`, then `e8` ($4$) and `a8` ($0$) $\in \mathcal{B}(P)$.

**Claim**: For every $s \in \mathcal{B}(P)$ and every ply $t \in \{0, \dots, T\}$, the original piece that started on $s$ in $S_0$ occupies $s$ in $P_t$ and has never moved.

**Proof**:
- Every legal White pawn move (single push, double push, normal capture, en passant capture) strictly decreases $r$ (increases rank). Since all White pawns start at $r=6$ and no pawn can be created by promotion, any White pawn at $(f, 6)$ in $P_T$ must be the initial White pawn of file $f$ and could never have moved at any $t \le T$. Symmetrically for Black pawns at $(f, 1)$.
- By D1, a castling right is lost permanently as soon as its king or rook moves or is captured; hence presence of the right in $P_T$ guarantees the corresponding king and rook remained on their initial squares for all $t \in \{0,\dots,T\}$. $\square$

### Lemma 0.2 (Total Captures and Material Identity) — **PROVEN**
Let $w_{\text{Tot}}, b_{\text{Tot}}$ be the total numbers of surviving White and Black pieces (including kings and pawns) in $P$. Since $S_0$ has 16 White and 16 Black pieces, every capture removes exactly one enemy piece, and promotions preserve total piece count:
- $w_{\text{Miss}} := 16 - w_{\text{Tot}}$ equals the **exact** number of White pieces/pawns captured by Black in $G$.
- $b_{\text{Miss}} := 16 - b_{\text{Tot}}$ equals the **exact** number of Black pieces/pawns captured by White in $G$.
- $\text{caps} := w_{\text{Miss}} + b_{\text{Miss}} = 32 - w_{\text{Tot}} - b_{\text{Tot}}$ equals the **exact** total number of captures in $G$. $\square$

### Lemma 0.3 (Colour & Mirror Symmetry) — **PROVEN**
Every definition and rule below is invariant under swapping White $\leftrightarrow$ Black together with vertical reflection $r \mapsto 7 - r$ (preserving `isDark` up to parity flip: $(f + (7-r)) \bmod 2 = 1 - ((f+r) \bmod 2)$, which swaps the home bishop colours `c1` dark $\leftrightarrow$ `c8` light and `f1` light $\leftrightarrow$ `f8` dark correctly). All proofs are written for White and hold symmetrically for Black. $\square$

---

## 1. Rule N1 (`N1_SEALED_CAP`): Sealed Back-Rank Bishops, Sealed Promotion Bishops, Dead Trapped Original Bishops, and Capped Opposing-File Event Bound

### Statement of Rule N1
Let:
- $w_{\text{ODB}} = 0$ if `b2, d2` $\in \mathcal{B}(P)$ and $B[\text{c1}] \neq \text{'B'}$, else $1$; $w_{\text{OLB}} = 0$ if `e2, g2` $\in \mathcal{B}(P)$ and $B[\text{f1}] \neq \text{'B'}$, else $1$.
- $b_{\text{OLB}} = 0$ if `b7, d7` $\in \mathcal{B}(P)$ and $B[\text{c8}] \neq \text{'b'}$, else $1$; $b_{\text{ODB}} = 0$ if `e7, g7` $\in \mathcal{B}(P)$ and $B[\text{f8}] \neq \text{'b'}$, else $1$.
- $w_{\text{DeadTrapB}} := (1 - w_{\text{ODB}}) + (1 - w_{\text{OLB}}) \in \{0,1,2\}$, and $b_{\text{DeadTrapB}} := (1 - b_{\text{OLB}}) + (1 - b_{\text{ODB}}) \in \{0,1,2\}$.
- $\text{maxW} := w_{\text{Miss}} - w_{\text{DeadTrapB}}$ and $\text{maxB} := b_{\text{Miss}} - b_{\text{DeadTrapB}}$.
- For each file $f \in \{0,\dots,7\}$, define:
  - $\text{wSealedPromSq}[f] := (f = 0 \lor (f-1, 1) \in \mathcal{B}(P)) \land (f = 7 \lor (f+1, 1) \in \mathcal{B}(P))$ (rank-8 square $(f,0)$ diagonally sealed by unmoved Black pawns on rank 7),
  - $\text{bSealedPromSq}[f] := (f = 0 \lor (f-1, 6) \in \mathcal{B}(P)) \land (f = 7 \lor (f+1, 6) \in \mathcal{B}(P))$ (rank-1 square $(f,7)$ diagonally sealed by unmoved White pawns on rank 2).
- Let $w_{\text{ReqLB}}^{\text{sealed}}$ ($w_{\text{ReqDB}}^{\text{sealed}}$) be the number of light (dark) squares $(f, 0)$ with $\text{wSealedPromSq}[f]$ and $B[f] = \text{'B'}$; symmetrically $b_{\text{ReqLB}}^{\text{sealed}}, b_{\text{ReqDB}}^{\text{sealed}}$ on rank 1.
- Define required surviving promotions:
  $$w_{\text{LB,prom}} := \max\bigl(w_{\text{ReqLB}}^{\text{sealed}},\; \max(0, w_{\text{LB}} - w_{\text{OLB}})\bigr), \qquad w_{\text{DB,prom}} := \max\bigl(w_{\text{ReqDB}}^{\text{sealed}},\; \max(0, w_{\text{DB}} - w_{\text{ODB}})\bigr),$$
  $$w_{\text{Other,prom}} := \max(0, w_Q - 1) + \max(0, w_R - 2) + \max(0, w_N - 2), \qquad w_{\text{Prom}} := w_{\text{LB,prom}} + w_{\text{DB,prom}} + w_{\text{Other,prom}},$$
  and symmetrically $b_{\text{Prom}}$; let $w_{\text{px}} := 8 - w_P - w_{\text{Prom}}$, $b_{\text{px}} := 8 - b_P - b_{\text{Prom}}$.
- Let $n_{\text{Opp}}$ be the number of files $f \in \{0,\dots,7\}$ containing at least one White pawn strictly below a Black pawn (i.e., $\exists\, r_b < r_w$ in $\{1,\dots,6\}$ with $B[8r_b+f] = \text{'p'}$ and $B[8r_w+f] = \text{'P'}$).

**Rule N1 rejects $P$ iff any of the following holds:**
1. **(Material/Promotion Budget)**: $w_{\text{Tot}} > 16 \lor b_{\text{Tot}} > 16 \lor w_{\text{px}} < 0 \lor b_{\text{px}} < 0 \lor \text{maxW} < 0 \lor \text{maxB} < 0$.
2. **(Sealed Home-Rank Bishop)**: $\exists\, f \notin \{2,5\}$ such that ($B[56+f] = \text{'B'} \land \text{bSealedPromSq}[f]$) or ($B[f] = \text{'b'} \land \text{wSealedPromSq}[f]$).
3. **(Capped Opposing-File Event Bound)**: $8 - n_{\text{Opp}} > \min(w_{\text{px}}, \text{maxW}) + \min(b_{\text{px}}, \text{maxB}) + \text{maxW} + \text{maxB}$.

### Soundness Proof of Rule N1 — **PROVEN**

**Part 1 (Sealed Home-Rank Bishops — generalizes `cprgen`'s 4 corners to all 12 non-home back-rank squares):**
Suppose $B[56+f] = \text{'B'}$ for $f \in \{0,1,3,4,6,7\}$ and $\text{bSealedPromSq}[f]$ holds. By Lemma 0.1, every diagonal neighbor of $(f, 7)$ on the board (i.e. $(f-1, 6)$ if $f > 0$, and $(f+1, 6)$ if $f < 7$) is continuously occupied by an unmoved White pawn for all $t \in \{0,\dots,T\}$. Because bishops move only diagonally and cannot jump over occupied squares, no bishop can enter $(f, 7)$ during $G$. Neither original White bishop starts at $(f, 7)$ since $f \notin \{2,5\}$, and White pawns promote only on rank 8 ($r=0$), never rank 1 ($r=7$). Thus $B[56+f] = \text{'B'}$ is impossible. Symmetrically for Black on rank 8. $\square$

**Part 2 (Dead Trapped Original Bishops are Forced `Piece x Piece` Captures):**
Suppose `b2, d2` $\in \mathcal{B}(P)$ and $B[\text{c1}] \neq \text{'B'}$. By Lemma 0.1, both diagonal exits of `c1` (`b2` and `d2`) are occupied by White pawns at all plies $0,\dots,T$. Hence White's original `c1` bishop can never move off `c1`; since it is absent from `c1` in $P_T$, it must have been captured **on `c1`** at some ply $t^* \le T$. Could the capturing Black unit be a Black pawn? A Black pawn can capture onto `c1` only from `b2` or `d2` (regular or capture-promotion; en passant never occurs on rank 1). Since `b2` and `d2` are occupied by White pawns at every ply, no Black pawn ever stands on `b2` or `d2`. Therefore the capture of White's `c1` bishop is necessarily a **non-pawn Black piece capturing a non-pawn White piece** (`Piece x Piece`).
The same holds independently for `f1`, `c8`, `f8`. Because these four squares hold four distinct original bishops, $G$ contains at least $w_{\text{DeadTrapB}}$ distinct `Piece x Piece` captures of White pieces by Black non-pawns, and at least $b_{\text{DeadTrapB}}$ distinct `Piece x Piece` captures of Black pieces by White non-pawns. Consequently:
- At most $\text{maxW} = w_{\text{Miss}} - w_{\text{DeadTrapB}}$ captures by Black can involve a pawn (either as capturer or as victim), and $\text{maxW} \ge 0$.
- At most $\text{maxB} = b_{\text{Miss}} - b_{\text{DeadTrapB}}$ captures by White can involve a pawn, and $\text{maxB} \ge 0$. $\square$

**Part 3 (Enemy-Sealed Promotion-Rank Bishops & Promotion Lower Bounds):**
Suppose $B[f] = \text{'B'}$ on rank 8 ($r=0$) and $\text{wSealedPromSq}[f]$ holds. By Lemma 0.1, every diagonal neighbor of $(f,0)$ is continuously occupied by an unmoved Black pawn throughout $G$. Thus no bishop can enter $(f,0)$ by a bishop move, and no White bishop starts on rank 8. The surviving White bishop at $(f,0)$ must therefore have been created directly on $(f,0)$ by promoting a White pawn to a bishop on $(f,0)$ (in fact by a straight push $(f,1) \to (f,0)$ since $(f\pm 1, 1)$ are occupied by Black pawns).
Because these $w_{\text{ReqLB}}^{\text{sealed}}$ bishops on sealed light rank-8 squares are distinct surviving promoted White light-squared bishops, the number $P_{W,\text{LB}}^{\text{surv}}$ of surviving promoted White light-squared bishops satisfies $P_{W,\text{LB}}^{\text{surv}} \ge w_{\text{ReqLB}}^{\text{sealed}}$. Independently, at most $w_{\text{OLB}}$ surviving White light-squared bishops can be the original `f1` bishop (0 if `f1` is dead-trapped, 1 otherwise), so $P_{W,\text{LB}}^{\text{surv}} \ge \max(0, w_{\text{LB}} - w_{\text{OLB}})$. Hence $P_{W,\text{LB}}^{\text{surv}} \ge w_{\text{LB,prom}}$.
Similarly $P_{W,\text{DB}}^{\text{surv}} \ge w_{\text{DB,prom}}$, and since surviving promoted queens/rooks/knights/light-bishops/dark-bishops are disjoint piece types, the total number $P_W^{\text{true}}$ of White pawns that promote during $G$ (including any promoted pawns later captured) satisfies $P_W^{\text{true}} \ge P_W^{\text{surv}} \ge w_{\text{Prom}}$. Since every initial White pawn either survives as a pawn ($w_P$), promotes ($P_W^{\text{true}}$), or is captured as a pawn ($d_W$):
$$8 = w_P + P_W^{\text{true}} + d_W \implies 0 \le d_W = 8 - w_P - P_W^{\text{true}} \le 8 - w_P - w_{\text{Prom}} = w_{\text{px}}.$$
Thus $w_{\text{px}} \ge 0$ (and symmetrically $b_{\text{px}} \ge 0$). Notice this handles **underpromotions** completely: underpromoting to R/B/N still consumes an initial pawn and is tracked by type, and promoting an extra pawn that is later captured increases $P_W^{\text{true}}$ (only tightening $d_W \le w_{\text{px}}$). $\square$

**Part 4 (Capped Opposing-File Event Bound):**
Label the 16 initial pawns in $S_0$ as $W_0,\dots,W_7$ and $B_0,\dots,B_7$ by starting file. Say an initial pawn $p$ experiences an **event** in $G$ if $p$ is captured while still a pawn (counted in $d_W$ or $d_B$) or makes at least one diagonal capture (each diagonal capture by a White/Black pawn is counted in $c_W$/$c_B$, including en passant and capture-promotions).
- If neither $W_f$ nor $B_f$ experiences any event, both remain on file $f$ for all $t \in \{0,\dots,T\}$. Since pawns move strictly forward without jumping over other pawns, $r(B_f) < r(W_f)$ holds at every ply $t$: neither can pass the other to promote, so both survive in $P_T$ on file $f$ with $W_f$ strictly below $B_f$, making $f$ an opposing file!
- Contrapositively, each of the $8 - n_{\text{Opp}}$ non-opposing files $f$ must have at least one pawn in $\{W_f, B_f\}$ experience an event. Since the pairs $\{W_f, B_f\}$ are disjoint across files $f=0,\dots,7$:
  $$8 - n_{\text{Opp}} \le \#\{\text{initial pawns with an event}\} \le d_W + d_B + c_W + c_B.$$
- By Part 2 and Part 3:
  - Every capture counted in $d_W$ removes a White pawn (hence is a pawn-involving Black capture, disjoint from the $w_{\text{DeadTrapB}}$ forced `Piece x Piece` captures): $d_W \le \min(w_{\text{px}}, \text{maxW})$.
  - Symmetrically $d_B \le \min(b_{\text{px}}, \text{maxB})$.
  - Every capture counted in $c_W$ is executed by a White pawn (hence is a pawn-involving White capture, disjoint from $b_{\text{DeadTrapB}}$): $c_W \le \text{maxB}$.
  - Symmetrically $c_B \le \text{maxW}$.
- Combining yields $8 - n_{\text{Opp}} \le \min(w_{\text{px}}, \text{maxW}) + \min(b_{\text{px}}, \text{maxB}) + \text{maxW} + \text{maxB}$.
(Note: This strictly strengthens Tromp's $8 - n_{\text{Opp}} \le w_{\text{px}} + b_{\text{px}} + \text{caps}$ both by capping $d_W \le \text{maxW}, d_B \le \text{maxB}$ and by subtracting dead trapped original bishops from both pawn-capture and dead-pawn budgets.) $\square$

---

## 2. Rule N2 (`N2_PAWN_PROM`): Per-Color Static-Blocked Pawn + Promotion + Bishop-Color Minimum-Capture Assignment

### Statement of Rule N2
For White (and symmetrically for Black):
1. Compute $\text{dist}_W(s; r, f)$ as the minimum-capture shortest path from $(s, 6)$ to $(f, r)$ in the DAG with transitions $(x, y) \to (x, y-1)$ (cost $0$) and $(x, y) \to (x \pm 1, y-1)$ (cost $1$), forbidding entry into any square $(x, y) \in \mathcal{B}(P)$ for $y < 6$.
2. Form the multiset of $m = w_P + w_{\text{Prom}} \le 8$ required surviving White pawn/promotion items, each assigned a starting-file cost vector $c_i(s)$ ($s \in \{0,\dots,7\}$):
   - For each surviving White pawn at $(f, r)$: if $r=6$, $c_i(s) = 0$ for $s=f$ and $\infty$ otherwise; if $r < 6$, $c_i(s) = \text{dist}_W(s; r, f)$.
   - For each enemy-sealed rank-8 square $(f, 0)$ with $\text{wSealedPromSq}[f]$ and $B[f] = \text{'B'}$: $c_i(s) = \text{dist}_W(s; 0, f)$.
   - For each of the remaining $w_{\text{LB,prom}} - w_{\text{ReqLB}}^{\text{sealed}}$ required promoted light-squared bishops: $c_i(s) = \min\{\text{dist}_W(s; 0, f) : (f,0) \notin \mathcal{B}(P),\; \neg\text{wSealedPromSq}[f],\; \neg\text{isDark}(f,0)\}$.
   - For each of the remaining $w_{\text{DB,prom}} - w_{\text{ReqDB}}^{\text{sealed}}$ required promoted dark-squared bishops: $c_i(s) = \min\{\text{dist}_W(s; 0, f) : (f,0) \notin \mathcal{B}(P),\; \neg\text{wSealedPromSq}[f],\; \text{isDark}(f,0)\}$.
   - For each of the $w_{\text{Other,prom}}$ required Q/R/N promotions: $c_i(s) = \min\{\text{dist}_W(s; 0, f) : (f,0) \notin \mathcal{B}(P)\}$.
3. Compute the exact minimum-weight injective assignment $\sigma: \{1,\dots,m\} \hookrightarrow \{0,\dots,7\}$ via bitmask DP over subsets of $\{0,\dots,7\}$:
   $$C_W^* := \min_{\sigma \text{ injective}} \sum_{i=1}^m c_i(\sigma(i)).$$
**Rule N2 rejects $P$ iff $C_W^* > \text{maxB}$ or $C_B^* > \text{maxW}$.**

### Soundness Proof of Rule N2 — **PROVEN**
1. **Valid pawn trajectories avoid $\mathcal{B}(P)$**: By Lemma 0.1, no moving White pawn can ever occupy a square in $\mathcal{B}(P)$ (except its own starting square $(s, 6)$ if it never moved). Every legal White pawn move from $(x, y)$ goes to:
   - $(x, y-1)$ (single push, 0 captures),
   - $(x, y-2)$ from $y=6$ (double push, 0 captures, requires $(x, 5)$ empty; note $(x, 5)$ is on rank 3, never in $\mathcal{B}(P)$, so a double push is equivalent to two cost-0 single pushes in the DAG),
   - $(x \pm 1, y-1)$ (normal capture, capture-promotion, or en passant capture: in all three cases the pawn lands on $(x \pm 1, y-1)$ and executes 1 capture of a Black piece/pawn!).
   Hence any legal White pawn trajectory from $(s, 6)$ to $(f, r)$ is a path in the DAG avoiding $\mathcal{B}(P)$ (after $y=6$) whose number of captures is at least $\text{dist}_W(s; r, f)$.
2. **Exact target restrictions for promoted bishops**:
   - No White pawn can promote on a castling-locked square $(f, 0) \in \mathcal{B}(P)$ (Lemma 0.1).
   - Every bishop on an enemy-sealed rank-8 square $(f,0)$ must have promoted on that exact square $(f,0)$ (Rule N1, Part 3).
   - Any surviving promoted White bishop **not** currently sitting on a sealed rank-8 square could **never** have promoted on a sealed rank-8 square (because a bishop promoted on a sealed rank-8 square can never diagonally exit it!). Moreover, a bishop never changes square colour after promotion. Since the $w_{\text{LB,prom}}$ required surviving promoted light-squared bishops contain the $w_{\text{ReqLB}}^{\text{sealed}}$ bishops sitting on sealed light rank-8 squares, the remaining $w_{\text{LB,prom}} - w_{\text{ReqLB}}^{\text{sealed}} \ge 0$ of them must have promoted on **unsealed** light rank-8 squares. Symmetrically for dark-squared bishops.
   - Any other promoted piece (Q, R, N) could have promoted on any rank-8 square not in $\mathcal{B}(P)$ (even a diagonally sealed one, since Q/R/N can exit vertically or by jumping!). Our rule allows all $(f, 0) \notin \mathcal{B}(P)$ for `wOther_prom`, handling underpromotions to R/N and Q promotions completely.
3. **Distinctness and capture budget**: The $m = w_P + w_{\text{Prom}}$ items correspond to $m$ **distinct** surviving White pawns and surviving promoted pieces, which necessarily originated from $m$ distinct initial White pawns on distinct starting files $\sigma(1), \dots, \sigma(m) \in \{0,\dots,7\}$. Their capture moves in $G$ are pairwise distinct moves executed by White pawns, and by Rule N1 Part 2 none of them can be among the $b_{\text{DeadTrapB}}$ forced `Piece x Piece` captures of Black's dead trapped bishops. Therefore:
   $$C_W^* \le \sum_{i=1}^m c_i(\sigma(i)) \le \#(\text{captures by White pawns in } G) \le b_{\text{Miss}} - b_{\text{DeadTrapB}} = \text{maxB}.$$
Symmetrically $C_B^* \le \text{maxW}$. $\square$

---

## 3. Rule N3 (`N3_CHAIN_DP`): 8-File Connected-Component Pawn-Capture Chain DP

### Mathematical Abstraction of Pawn Columns in Any Legal Game $G$
For each file $f \in \{0,\dots,7\}$ and each ply $t \in \{0,\dots,T\}$, let $\text{col}_t(f) \in \{\text{W}, \text{B}\}^*$ be the ordered sequence of pawns on file $f$ in $P_t$, listed from rank 2 ($r=6$) up to rank 7 ($r=1$). At $t=0$, $\text{col}_0(f) = \text{WB}$ for all $f$.

Consider the subsequence of all **pawn-involving captures** in $G$ (disjoint from `Piece x Piece` captures, including the $w_{\text{DeadTrapB}} + b_{\text{DeadTrapB}}$ dead trapped bishops). Every ply in $G$ transforms $(\text{col}(0), \dots, \text{col}(7))$ as one of:
1. **Non-capturing non-promoting move** (piece move or pawn single/double push): since pawns cannot jump over other pawns on the same file, the column strings $\text{col}(0), \dots, \text{col}(7)$ are **completely unchanged**!
2. **Forward promotion** (quiet push $(f,1)\to(f,0)$ for White, or $(f,6)\to(f,7)$ for Black):
   - Only the **top** pawn of $\text{col}(f)$ (if `'W'`, not blocked by an unmoved Black pawn on $(f,1)$, and $(f,0) \notin \mathcal{B}(P)$) can promote forward for White, removing it from the top of $\text{col}(f)$.
   - Only the **bottom** pawn of $\text{col}(f)$ (if `'B'`, not blocked by an unmoved White pawn on $(f,6)$, and $(f,7) \notin \mathcal{B}(P)$) can promote forward for Black, removing it from the bottom of $\text{col}(f)$.
3. **Pawn takes pawn** (`wP` on $f_s$ captures `bP` on $f_t = f_s \pm 1$, **including en passant**):
   - Removes a `'W'` from $\text{col}(f_s)$ and replaces a `'B'` in $\text{col}(f_t)$ by `'W'`, consuming $1$ of $\text{maxB}$.
   - **En passant verification**: In White en passant (`(f_s, 3) x (f_t, 3)` landing on `(f_t, 2)`), the destination `(f_t, 2)` is empty in the pre-move position, so no pawn lies strictly between `(f_t, 3)` and `(f_t, 2)`. Thus removing `'B'` at `(f_t, 3)` and placing `'W'` at `(f_t, 2)` produces the **exact** same relative column order on $f_t$ as replacing that `'B'` in place by `'W'`. Symmetrically for Black en passant.
4. **Pawn takes non-pawn piece (non-promoting)** (`wP` on $f_s$ captures Black piece on $f_t = f_s \pm 1$ at rank 3..7; note this includes capturing a previously promoted Black pawn!):
   - Removes a `'W'` from $\text{col}(f_s)$ and inserts `'W'` into $\text{col}(f_t)$ at some valid index, consuming $1$ of $\text{maxB}$. Symmetrically for Black (`maxW`).
5. **Capture-promotion** (`wP` on $(f_s, 1)$ captures Black piece on $(f_t, 0)$ with $f_t = f_s \pm 1$):
   - Because no pawn can lie above $(f_s, 1)$ on $f_s$, the capturing `'W'` MUST be the **top** element of $\text{col}(f_s)$ at the moment of capture, and $(f_t, 0) \notin \mathcal{B}(P)$.
   - Removes that `'W'` from $\text{col}(f_s)$, consumes $1$ of $\text{maxB}$, and records a White promotion on $(f_t, 0)$ (allowed **even if** $(f_t, 1) \in \mathcal{B}(P)$ holds an unmoved Black pawn!). Symmetrically for Black onto $(f_t, 7)$.
6. **Piece takes pawn** (non-pawn piece captures a pawn on file $f$):
   - Removes one `'W'` (consuming $1$ of $\text{maxW}$) or one `'B'` (consuming $1$ of $\text{maxB}$) from $\text{col}(f)$.

**Unmoved-Pawn Wall Invariant (`canMoveIdx`, `canInsertIdx`)**: By Lemma 0.1, if $(f, 6) \in \mathcal{B}(P)$ (unmoved White pawn on rank 2), the initial `'W'` remains at index $0$ of $\text{col}_t(f)$ for all $t$: it can never be moved/captured/promoted, and no pawn can ever be inserted below index $0$ (no rank below rank 2). Symmetrically, if $(f, 1) \in \mathcal{B}(P)$ (unmoved Black pawn on rank 7), the initial `'B'` remains at the top index $|\text{col}_t(f)|-1$ for all $t$, can never be removed, and no pawn can be inserted above it.

### Theorem 3.1 (Connected-Component Path Decomposition) — **PROVEN**
Construct an undirected multigraph $H(G)$ on vertex set $\{0,\dots,7\}$ by adding:
- One edge $\{f_s, f_t\}$ for every pawn capture in $G$ (types 3, 4, 5 above; always $|f_s - f_t| = 1$);
- One self-loop at $f$ for every `Piece x Pawn` capture in $G$ (type 6 above).

Then:
1. Because every edge connects adjacent integers $f, f+1$, the connected components of $H(G)$ form a partition of $\{0,\dots,7\}$ into **contiguous intervals** $I_1 = [L_1, R_1], \dots, I_m = [L_m, R_m]$.
2. Let $k_j = w_j + b_j$ be the number of captures (edges + self-loops) in $H(G)$ lying inside component $I_j$ ($w_j$ White losses, $b_j$ Black losses). Then:
   - $\sum_{j=1}^m w_j \le \text{maxW}$ and $\sum_{j=1}^m b_j \le \text{maxB}$.
   - By connectivity, $k_j \ge |I_j| - 1$ (every connected graph on $|I_j|$ vertices has at least $|I_j|-1$ edges).
   - **Zero pawns cross between distinct components** during the entire game $G$ (any pawn changing file creates an edge in $H(G)$). Consequently, the evolution of columns $\{\text{col}(f) : f \in I_j\}$ depends **only** on the $k_j$ captures inside $I_j$ and forward promotions inside $I_j$. (Note: if a pawn in component $I_{j'}$ promotes and that promoted piece later moves to $I_j$ and is captured by a pawn in $I_j$, that capture is already modeled as a type-4/5 `Pawn x Piece` capture in $I_j$, while the promotion is counted in $I_{j'}$!)
3. **Promotion-Sum & Sealed-Bishop Soundness**: For each component $I_j$, let $(W^{\text{tot}}_j, W^{\text{LB}}_j, W^{\text{DB}}_j)$ be valid **upper bounds** on the number of White pawns that can promote in $I_j$ (total, to surviving light-squared bishops, to surviving dark-squared bishops), and symmetrically $(B^{\text{tot}}_j, B^{\text{LB}}_j, B^{\text{DB}}_j)$ for Black.
   - Note on sealed promotion squares: If $\text{wSealedPromSq}[f]$ holds, any White bishop promoted on $(f,0)$ can never leave $(f,0)$. Therefore, even if multiple White pawns promote on $(f,0)$ during $G$ (with earlier ones captured), **at most $1$** surviving White bishop in $P_T$ can originate from $(f,0)$ (and $0$ if $B[f] \neq \text{'B'}$), while all such promotions still count toward $W^{\text{tot}}_j$ (as Q/R/N or captured bishops). Capping each sealed square's contribution to $W^{\text{LB}}_j / W^{\text{DB}}_j$ at $\mathbf{1}_{B[f]=\text{'B'}}$ is therefore 100% sound.
   - Summing over all components $j=1,\dots,m$:
     $$\sum_j W^{\text{tot}}_j \ge w_{\text{Prom}},\quad \sum_j W^{\text{LB}}_j \ge w_{\text{LB,prom}},\quad \sum_j W^{\text{DB}}_j \ge w_{\text{DB,prom}},$$
     and symmetrically for Black. $\square$

### Soundness of Every Component Case in `ruleN3_ChainDP` — **PROVEN**
For each candidate component $I = [L, R]$ of length $\ell = R - L + 1$, let $w_{\text{in}} = \sum_{f=L}^R \text{colW}[f]$ and $b_{\text{in}} = \sum_{f=L}^R \text{colB}[f]$. Because $\ell$ White and $\ell$ Black pawns start in $I$ and zero pawns cross $\partial I$, $w_{\text{in}} \le \ell$ and $b_{\text{in}} \le \ell$ are always necessary.

- **Case $\ell = 1$ ($I = \{f\}$)**: Zero edges touch $f$, so only type-6 (`Piece x Pawn`) self-loops and forward promotions occur on $f$:
  - $k=0$: $\text{col}(f)$ remains `"WB"`, 0 promotions (`"WB"` blocks both pawns).
  - $k=1$: either `Piece x bP` ($b=1$, state `"W"`, forward-promotable if $f$ unblocked) or `Piece x wP` ($w=1$, state `"B"`).
  - $k=2$: both pawns captured ($w=1, b=1$, state `""`, 0 promotions). (Any capture of a pawn *after* the other already promoted is dominated by $k=1$.)
  - $k \ge 3$: impossible since only 2 pawns ever reside on $f$.
  This exhausts 100% of legal histories for $\ell=1$.

- **Case $\ell = 2$ ($I = \{L, L+1\}$)**:
  - $k=1$: Must be 1 edge across $\{L, L+1\}$ (types 3, 4, 5). Before capture 1, both columns are `"WB"`, so zero forward promotions are possible before capture 1. After capture 1, only forward promotions occur, which `matchColByProms` matches over **all** valid goal-substring offsets `offs` (taking the componentwise maximum across tied offsets, which is a provably sound upper bound — avoiding Texel's C12 tie bug!).
  - $k=2$: Since $I$ is connected, at least one of the 2 captures is an edge across $\{L, L+1\}$; the other is either an edge or a self-loop (`Piece x Pawn`). `extendLen2Full` enumerates all orders (edge then edge/loop; loop then edge), and between Capture 1 and Capture 2 exhaustively branches over **all** subsets of legal intermediate forward promotions (`withIntermediatePromsCols` on $j \in \{0,1\}$), tracking `sealedUsedW/B` per square. State deduplication (`DedupPool`) merges states only when the exact column strings, `(wUsed, bUsed)`, and `sealedUsedW/B` are identical and one promotion tuple dominates the other in all 6 coordinates.
  - $k \ge 3$: Handled by the general sound relaxation (`minK = 3`).

- **Case $\ell = 3$ ($I = \{L, L+1, L+2\}$)**:
  - $k=2$: A connected multigraph on 3 vertices with 2 captures must contain **one edge on $\{L, L+1\}$ and one edge on $\{L+1, L+2\}$** (zero self-loops), occurring in either time order.
    - In Order 1 (`(0,1)` then `(1,2)`): After Step 1, file $L+2$ is still `"WB"` (zero intermediate promotions possible on $j=2$), and file $L+0$ is never read or modified by Step 2 on `(1,2)` (so any forward promotions on $j=0$ commute with Step 2 and can be postponed to `finalizeSmall`, and `matchColByProms` on $L+0$ is already necessary immediately after Step 1!). Only intermediate forward promotions on the shared middle file $j=1$ can affect Step 2, and `withIntermediatePromsCols(..., 1, 1, ...)` enumerates all of them.
    - Symmetrically for Order 2 (`(1,2)` then `(0,1)`).
  - $k \ge 3$: Handled by the general sound relaxation (`minK = 3`).

- **General Sound Relaxation ($\ell \le 3, k \ge 3$ or $\ell \ge 4, k \ge \ell - 1$)**:
  For every $(w_u, b_u)$ with $w_u + b_u \ge \text{minK}$:
  - **Doubled-pawn lower bound**: Each file $f \in I$ starts with 1 White pawn. Each extra surviving White pawn beyond 1 on file $f$ must have entered file $f$ via a distinct White pawn capture (specifically, its final capture). Summing over $f \in I$ gives $b_u \ge \sum_{f \in I} \max(0, \text{colW}[f] - 1)$. Symmetrically $w_u \ge \sum_{f \in I} \max(0, \text{colB}[f] - 1)$.
  - **Promotion upper bounds**: At most $\ell - w_{\text{in}}$ White pawns can promote in $I$ ($0$ if every rank-8 square in $I$ is in $\mathcal{B}(P)$). If no unsealed light rank-8 square exists in $I$, surviving promoted White light-squared bishops from $I$ are bounded by the count of sealed light rank-8 squares in $I$ holding `'B'` (and symmetrically for dark bishops and Black).
  - **Zero-capture same-file restriction**: If $b_u = 0$, zero White pawn captures occurred inside $I$, so every White pawn in $I$ stayed on its starting file for the entire game. Thus file $f \in I$ can yield a White promotion only if $\text{colW}[f] = 0$, $(f,0) \notin \mathcal{B}(P)$, and $(f,1) \notin \mathcal{B}(P)$ (no capture-promotion possible). Summing `forwardPromCaps(f, true, 1, false)` over such files bounds $(W^{\text{tot}}, W^{\text{LB}}, W^{\text{DB}})$ when $b_u = 0$; whenever $b_u = 0$ is feasible and $\text{maxB} \ge 1$, the unrestricted $b_u = 1$ option is also added (dominating all $b_u \ge 1$). Symmetrically for $w_u = 0$.

- **Exactness of Two-Phase Optimization & Quick-Reject**:
  - Greedy adjacent-pair cover of files where $\text{col}(f) \neq \text{"WB"}$: every non-`"WB"` file requires at least one capture in $H(G)$ incident to it, and each capture is incident to at most 2 adjacent files; hence the greedy cover size is a proven lower bound on $w_u + b_u \le \text{maxW} + \text{maxB}$.
  - Phase A checks whether a valid partition already exists using only $\ell=1$ and $\ell=2 (k=1)$ options; if yes, `ruleN3_ChainDP` immediately accepts (never causing a false rejection!). Phase B lazily builds the remaining $\ell \ge 2$ options only on failure of Phase A, and `OptList` / `DedupPool` have capacity 256 with fatal overflow checks (empirically max used $\le 48$, zero overflows).
  - **Therefore, if `ruleN3_ChainDP` rejects $P$, no legal game $G$ from $S_0$ to $P$ exists.** $\square$

---

## 4. Rule N4 (`N4_RETRO_ENH`): Enhanced Sound 1-Ply/2-Ply Retrograde Check

### Statement of Rule N4
If $P = S_0$, accept immediately. Otherwise, since $P$ is reachable in $T \ge 1$ plies, there must exist a legal predecessor position $P' = P_{T-1}$ (with side to move $\text{last} = \overline{\text{stm}}$) and a legal chess move $m_T: P' \to P$.

**Rule N4 enumerates every syntactically possible reverse move $m_T$ by $\text{last}$ from $P$ to a candidate $P'$:**
- If $P.\text{ep} \neq 0$: **only** the forced double pawn push of $\text{last}$ across $P.\text{ep}$ (requiring destination pawn present, skipped & origin squares empty).
- If $P.\text{ep} = 0$:
  1. Quiet and capture unmoves of every $\text{last}$ piece (`N, B, R, Q, K`) not on a castling-locked square of $P.\text{castle}$, moving backward to an empty, non-locked square `fromSq` (along empty rays for sliders). On every capture unmove, **all** legally possible captured $\text{stm}$ piece types are tested on `toSq`: `{Q, R, B, N}` (and `'P'` iff `toSq` is on ranks 2..7 and $\text{stmPawns} < 8$).
  2. Quiet and capture un-promotions of $\text{last}$ `Q, R, B, N` on $\text{last}$'s promotion rank (when $\text{lastPawns} < 8$), testing `{Q, R, B, N}` on `toSq` for capture-promotions (no pawn can sit on rank 1 or 8).
  3. Pawn unmoves of $\text{last}$: single push back (ranks 2..7), double push back (ONLY if setting $\text{ep} = \text{mid}$ on $P$ would **not** yield a strictly legal EP capture in $P$), normal diagonal capture back (testing `{Q, R, B, N}` and `'P'` if $\text{stmPawns} < 8$), and **en passant capture back** (when `toSq` is on rank 6/3, $\text{stmPawns} < 8$, **both** `capPawnSq` on rank 5/4 **and** `capOrigSq` on rank 7/2 are empty in $P$, setting $P'.\text{ep} = \text{toSq}$).
  4. Un-castling of $\text{last}$ (kingside and queenside, only when $\text{last}$ has zero remaining castling rights in $P.\text{castle}$, king and rook sit on castled squares, original squares + queenside `b`-file square are empty, and king origin, transit, and destination squares are not attacked by $\text{stm}$ in $P'$).

For each candidate $P'$ (assigned $P'.\text{castle} := P.\text{castle}$ and $P'.\text{wtm} := \neg P.\text{wtm}$), $P'$ is accepted iff **either** $P' = S_0$ **or** ALL of the following hold:
1. **King safety**: $\text{stm}$'s king is not attacked by $\text{last}$ in $P'$ (also ruling out adjacent kings).
2. **Triple-check ban**: $\text{last}$'s king has $< 3$ attackers in $P'$.
3. **Full static legality on $P'$**: $P'$ passes **N1**, **N2**, and **N3** (note: for quiet non-pawn, non-bishop piece unmoves when $P$ already passed N1–N3, `BoardInfo(P')` is bit-for-bit identical to `BoardInfo(P)`, so N1–N3 are automatically preserved and skipped as an exact O(1) fast path!).
4. **2-ply retrograde existence (`hasAnySimpleLastMove(P', epUnknown)`)**:
   - If $m_T$ was an en passant capture, $P'.\text{ep} = \text{toSq}$ is **known** (`epUnknown = false`), forcing the preceding move $m_{T-1}$ to be $\text{stm}$'s double pawn push from `capOrigSq` to `capPawnSq` and verifying $\text{last}$'s king was not in check in $P_{T-2}$.
   - For all other moves $m_T$, $P'.\text{ep}$ is **unknown** (`epUnknown = true`!): `hasAnySimpleLastMove` allows $\text{stm}$'s double pawn pushes unconditionally (even if $\text{last}$ would have had a legal EP capture in $P'$, since $\text{last}$ could have declined EP to play $m_T$!), avoiding Texel's C9 false-rejection bug!

**Rule N4 rejects $P$ iff zero candidate predecessors $P'$ are accepted.**

### Soundness Proof of Rule N4 — **PROVEN**
Suppose $P \neq S_0$ is reachable via $S_0 = P_0 \xrightarrow{m_1} \dots \xrightarrow{m_{T-1}} P_{T-1} \xrightarrow{m_T} P_T = P$. We verify that $P' = P_{T-1}$ is generated by Rule N4 and passes all 4 checks:
1. **Exhaustiveness of reverse moves**: Every legal chess move $m_T$ is one of: normal piece quiet/capture, pawn 1-step, pawn 2-step, pawn diagonal capture, en passant capture, quiet/capture promotion, or kingside/queenside castling.
   - **Castling-locked pieces**: Any piece locked by $P.\text{castle}$ never moved (Lemma 0.1), so `toSq` and `fromSq` cannot be locked by $P.\text{castle}$.
   - **Double pawn push when $P.\text{ep} = 0$**: Under D1, if $m_T$ were a double pawn push across `mid` and a strictly legal EP capture onto `mid` existed in $P$, then $P.\text{ep}$ would equal `mid`, contradicting $P.\text{ep} = 0$.
   - **En passant capture back**: If $m_T$ was an EP capture onto `toSq`, then $m_{T-1}$ was $\text{stm}$'s double pawn push from `capOrigSq` (rank 7/2) across `toSq` (rank 6/3) to `capPawnSq` (rank 5/4); since $m_T$ vacated `fromC` and `capPawnSq` and moved onto `toSq`, both `capPawnSq` and `capOrigSq` must be empty in $P$, and $P_{T-1}.\text{ep} = \text{toSq}$.
   - **Typed un-captures**: If $m_T$ captured a $\text{stm}$ piece on `toSq`, its type in $P_{T-1}$ was one of `Q, R, B, N` (or `P` if `toSq` is on ranks 2..7, in which case `stm` had at most 7 remaining pawns in $P$). All valid types are tested. (A king can never be captured.)
   - **Un-castling**: Castling removes all castling rights of $\text{last}$, requires `e1/f1/g1` (or `e1/d1/c1`) not attacked by $\text{stm}$ in $P_{T-1}$ (notice `Ke1` cannot shield `f1/g1` or `d1/c1` from a rank-1 slider without `e1` itself being attacked!), and requires empty origin/transit squares (`b1`/`b8` empty but may be attacked — our code checks only `d[b1] == EMPTY`).
2. **Soundness of using $P'.\text{castle} := P.\text{castle}$**: Castling rights are monotone non-increasing along any game, so $P.\text{castle} \subseteq P_{T-1}.\text{castle}$. Replacing $P_{T-1}.\text{castle}$ by its subset $P.\text{castle}$ can only **shrink** $\mathcal{B}(P')$ (fewer blocked squares in N1–N3) and **shrink** `locked[]` / `lastKingLocked` in `hasAnySimpleLastMove` (more allowed 2-ply unmoves, including un-castling). Hence it can never reject a legal $P_{T-1}$.
3. **Validity of the 4 checks on $P_{T-1}$**:
   - If $T = 1$, $P_{T-1} = S_0$ and Rule N4 accepts immediately.
   - If $T \ge 2$, $P_{T-1}$ is a legal position reachable in $T-1 \ge 1$ plies:
     - $\text{stm}$'s king cannot be in check in $P_{T-1}$ (it is $\text{last}$'s turn in $P_{T-1}$).
     - $\text{last}$'s king cannot be in triple+ check in $P_{T-1}$ (a single move $m_{T-1}$ can give at most double check: one direct + one discovered, since two sliders cannot be discovered along two rays by a single vacating square, nor by an EP capture whose two vacated squares are horizontally adjacent on rank 4/5 while the pawn lands on rank 3/6 — wait: an EP capture vacates TWO squares on rank 4/5 and moves a pawn to rank 3/6, which could align with at most TWO of the three squares on distinct rays through the enemy king! Indeed, let enemy king be at $(x_k, y_k)$, capturing pawn moves $(x, y) \to (x \pm 1, y \pm 1)$ capturing $(x \pm 1, y)$: the landing square $(x \pm 1, y \pm 1)$ gives pawn check iff $(x_k, y_k)$ is at $(x, y \pm 2)$ or $(x \pm 2, y \pm 2)$; in the first case $(x_k, y_k)$ lies on the file of $(x, y)$ [at most 1 discovered slider] and is a knight's move from $(x \pm 1, y)$ [no slider ray]; in the second case $(x_k, y_k)$ is on the diagonal through $(x, y)$ **blocked** by the landing pawn $(x \pm 1, y \pm 1)$ and a knight's move from $(x \pm 1, y)$ [0 discovered sliders]! If the landing pawn does NOT give check, at most 2 rays can pass through the 2 vacated squares! Hence at most **2** checkers in EVERY legal chess position, including after EP!).
     - By Theorems N1, N2, N3, $P_{T-1}$ must pass N1, N2, and N3.
     - Since $T - 1 \ge 1$, $m_{T-1}: P_{T-2} \to P_{T-1}$ is a legal move by $\text{stm}$ from a legal position $P_{T-2}$ (where $\text{last}$'s king is not in check). Setting `epUnknown = !epKnown` guarantees $m_{T-1}$ is generated by `hasAnySimpleLastMove(P', epUnknown)` even if $P_{T-1}$ carried an EP square that $m_T$ declined (C9).
4. **Exactness of Quiet Non-Pawn Fast Path**: When `posAlreadyPassedN123` is true and $m_T$ is a quiet move of `Q, R, N, or K`, moving that piece between `toSq` and `fromSq` leaves all piece counts, all pawn positions/columns, $\mathcal{B}$, `wODB/wOLB/bODB/bOLB`, and all bishop positions on rank 1/8 unchanged; thus `BoardInfo(P') == BoardInfo(P)` bit-for-bit, so N1–N3 already pass on $P'$. (Quiet `B`/`b` moves explicitly re-run `predStaticallyIllegal` since unmoving a bishop can place it on a sealed back-rank square or affect `wODB/wOLB/wReq*_sealed`.)

Therefore, if $P$ is legal, $P_{T-1}$ is always accepted, so Rule N4 never falsely rejects a legal position. $\square$

---

## 5. Summary of Edge Cases Verified Explicitly

| Edge Case | How Handled in Proofs & Code |
|---|---|
| **Underpromotions (R, B, N)** | N1/N2/N3 track `wLB_prom`, `wDB_prom`, `wOther_prom` separately; Q/R/N may promote on any non-castling-locked rank-8/1 square (including diagonally sealed squares). N4 tests un-promotion from Q, R, B, N. |
| **Promoted pawn later captured** | N1: $P^{\text{true}} \ge w_{\text{Prom}} \implies d_W \le w_{\text{px}}$ still holds. N2: matches only surviving pawns + required surviving promoted pieces. N3: captured promoted piece is modeled by `Pawn x Piece` in the capturing component, while its promotion is counted in its origin component's upper bound. |
| **Capture-promotions** | N2: cost-1 diagonal step to rank 8/1 avoiding $\mathcal{B}(P)$. N3: explicitly generated as type-5 moves (allowed even when enemy rank-7/2 pawn on target file is unmoved, as long as capturing pawn is the frontmost on its source file and target square $\notin \mathcal{B}(P)$). N4: tests all 4 non-pawn captured types `{Q, R, B, N}`. |
| **En passant (D1 & C9)** | N2: identical diagonal cost-1 step. N3: exact column-order replacement on target file since landing square is empty. N4: enforces D1 strict EP absence on `pos.ep == 0` double pushes, checks both `capPawnSq` and rank-7/2 `capOrigSq` empty on EP un-captures, fixes `pred.ep = toSq` on EP un-captures, and sets `epUnknown = true` on 2-ply check for all non-EP unmoves (C9). |
| **Castling rights (D1)** | N1/N2/N3: castling-locked kings/rooks added to $\mathcal{B}(P)$. N4: uses $P'.\text{castle} := P.\text{castle} \subseteq P_{T-1}.\text{castle}$ (monotone relaxation, never tighter than true rights); un-castling checks `b1/b8` empty only (not unattacked) and checks `e1/f1/g1` (`e1/d1/c1`) unattacked. |
| **Starting position $S_0$ ($T=0$)** | Explicitly accepted at entry to N4 (`isStartPos`) and inside `checkPredFull` / `checkPredQuietNonPawn` / `hasAnySimpleLastMove` ($T=1$ and $T=2$ positions). |
| **Colour symmetry** | All 4 rules apply symmetric logic to White and Black (accounting for `isDark` rank inversion on `c1/f1` vs `c8/f8`). |
| **Finite-buffer overflow safety** | `OptList` and `DedupPool` in `N3` hold 256 entries with explicit fatal abort on overflow (peak observed across all 299k+ positions: `maxOpt = 47`, `maxDedup = 48`). |
