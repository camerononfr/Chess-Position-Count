# Formal Specification of the Two-King Explicit Multiplicity-1 Superset $R_3$ (`SPEC_R3.md`)

**Experiment:** `experiments/045-two-king/`  
**Builds on:** Experiment `044` (`experiments/044-hybrid-bound/m2_exact/SPEC_R.md`, exact $|R_2| = 985{,}277{,}214{,}587{,}862{,}047{,}462{,}011{,}545{,}154{,}379{,}649{,}487{,}140{,}090$)  
**Purpose:** Complete, self-contained, unambiguous mathematical specification of the explicit, **zero-Bonferroni**, **multiplicity-1 (`m_R(x) = 1`)** D1-position sets $R_{0B}, R_{0AB}, R_{1B}, R_3$ obtained by intersecting Experiment `044`'s sets $R_0, R_{0A}, R_1, R_2$ with the **two-king close-range double-check exclusion (`B2`: $k_{\text{loc}}(x) \le 1$)**, enabling:
1. Exact implementation by `@builder` (`counter/`), and
2. Fully independent clean-room implementation and exact integer verification by `@verifier-exact` (`verify_exact/`) from this document alone (without reading `counter/`).

Every claim carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`) per `AGENTS.md`.

---

## 1. Universe, Coordinates, and Exact Multiplicity-1 `flip` Doubling (`PROVEN`)

### 1.1 D1 State Space (`DECISIONS.md` D1)
Let $\mathcal{D}_1 = \mathcal{D}_1^{\text{WTM}} \sqcup \mathcal{D}_1^{\text{BTM}}$ be the finite set of all **4-field FEN chess positions** $x = (\text{board}, \text{stm}, \text{castle}, \text{ep})$:
- $\text{board} : \{0,\dots,7\} \times \{1,\dots,8\} \to \{\cdot, K, Q, R, B, N, P, k, q, r, b, n, p\}$, with file $f \in \{0..7\}$ (`a..h`) and rank $r \in \{1..8\}$ (`1..8`), linear index $\text{sq}(f, r) = 8(r - 1) + f \in \{0..63\}$.
- Square colour: $s = (f, r)$ is **light** iff $(f + r) \equiv 0 \pmod 2$ (`a1 = (0,1)` dark, `h1 = (7,1)` light, `e1 = (4,1)` dark, `e8 = (4,8)` light).
- $\text{stm} \in \{w, b\}$ is the side to move.
- $\text{castle} = (\text{wc}, \text{bc}) \in \{-, K, Q, KQ\} \times \{-, k, q, kq\}$ is the 4-bit historical castling rights mask.
- $\text{ep} \in \{-\} \cup \{(b_f, 6) : b_f \in \{0..7\}\}$ if $\text{stm} = w$, or $\text{ep} \in \{-\} \cup \{(b_f, 3) : b_f \in \{0..7\}\}$ if $\text{stm} = b$.

Let $L = L_{\text{WTM}} \sqcup L_{\text{BTM}} \subset \mathcal{D}_1$ be the set of all D1-legal chess positions reachable from the standard starting position $S_0$ (`rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -`) by a finite sequence of legal FIDE moves (historical castling rights, strictly legal en passant right).

### 1.2 The `flip` Involution and Disjoint Doubling
Define $\text{flip} : \mathcal{D}_1 \to \mathcal{D}_1$ by:
1. $\text{board}'(f, 9 - r) = \text{swapCase}(\text{board}(f, r))$ for all $(f, r) \in \{0..7\} \times \{1..8\}$;
2. $\text{stm}' = b$ if $\text{stm} = w$, else $w$;
3. $\text{castle}'$: $(K, Q) \leftrightarrow (k, q)$;
4. $\text{ep}' = -$ if $\text{ep} = -$, else $(b_f, 9 - r_{\text{ep}})$ (rank $6 \leftrightarrow$ rank $3$).

For every WTM set $R_S^{\text{WTM}} \subseteq \mathcal{D}_1^{\text{WTM}}$ defined below, the full explicit D1 set is:
$$R_S := R_S^{\text{WTM}} \sqcup \text{flip}(R_S^{\text{WTM}}) \subseteq \mathcal{D}_1, \qquad |R_S| = 2\,|R_S^{\text{WTM}}|,$$
with multiplicity identically $m_{R_S}(x) = 1$ for every $x \in R_S$ (zero duplicate urpositions). Soundness ($L_{\text{WTM}} \subseteq R_S^{\text{WTM}}$ and $\text{flip}(L_{\text{BTM}}) \subseteq R_S^{\text{WTM}}$, hence $L \subseteq R_S$ and $|L| \le |R_S| = 2\,|R_S^{\text{WTM}}|$ without ever assuming $|L_{\text{WTM}}| = |L_{\text{BTM}}|$) is proved in [`SOUNDNESS_PROOF.md`](SOUNDNESS_PROOF.md).

---

## 2. Review of Experiment `044` Baseline Sets $R_{\text{BC}}, R_0, R_{0A}, R_1, R_2$ (Self-Contained)

All WTM sets are partitioned across the **32 pairwise-disjoint `(wc, bc, fixp)` subcases** ($\text{wc} \in \{-, K, Q, KQ\}$, $\text{bc} \in \{-, k, q, kq\}$, $\text{fixp} = \mathbf{1}_{\text{ep} \ne -} \in \{0, 1\}$), which aggregate into Tromp's **18 WTM cases** indexed by $(\text{fixwr}, \text{fixbr}, \text{fixp}) \in \{0,1,2\}^2 \times \{0,1\}$ where $\text{fixwr} = |\text{wc}|$ and $\text{fixbr} = |\text{bc}|$. Subcase `(-, -, 0)` is denoted **`case 000`**; the remaining 31 subcases are denoted **`other 31`**.

### 2.1 Base Set $R_{\text{BC}}^{\text{WTM}}$
A position $x = (\text{board}, w, (\text{wc}, \text{bc}), \text{ep}) \in \mathcal{D}_1^{\text{WTM}}$ belongs to $R_{\text{BC}}^{\text{WTM}}$ iff:
1. **Kings & Pawn Ranks:** Exactly one `'K'` (at square $s_K = (f_K, r_K)$) and one `'k'` (at square $s_k = (f_k, r_k)$); zero pawns (`'P'`, `'p'`) on ranks $1$ or $8$.
2. **Fixed Castling Squares:**
   - $\text{wc} \ne - \implies \text{board}[e1] = \text{'K'}$; $K \in \text{wc} \implies \text{board}[h1] = \text{'R'}$; $Q \in \text{wc} \implies \text{board}[a1] = \text{'R'}$.
   - $\text{bc} \ne - \implies \text{board}[e8] = \text{'k'}$; $k \in \text{bc} \implies \text{board}[h8] = \text{'r'}$; $q \in \text{bc} \implies \text{board}[a8] = \text{'r'}$.
3. **En Passant Structure (Multiplicity-1, Zero C6 Omission):**
   - If $\text{fixp} = 0$: $\text{ep} = -$.
   - If $\text{fixp} = 1$: $\text{ep} = (b_f, 6)$ for a unique $b_f \in \{0..7\}$ with $\text{board}[(b_f, 5)] = \text{'p'}$, $\text{board}[(b_f, 6)] = \text{board}[(b_f, 7)] = \text{'.'}$, and $\exists\, w_f \in \{b_f - 1, b_f + 1\} \cap \{0..7\}$ with $\text{board}[(w_f, 5)] = \text{'P'}$.
   - *Exact Disjoint Branch Partition (14 branches across $b_f \in \{0..7\}$):*
     * $b_f = 0$: unique branch with $w_f = 1$, $\text{board}[(1, 5)] = \text{'P'}$.
     * $b_f = 7$: unique branch with $w_f = 6$, $\text{board}[(6, 5)] = \text{'P'}$.
     * $b_f \in \{1..6\}$: strictly disjoint union of:
       - **Branch L:** $w_f = b_f - 1$, $\text{board}[(b_f - 1, 5)] = \text{'P'}$, and $(b_f + 1, 5)$ unrestricted (includes 2-capturer boards);
       - **Branch R:** $w_f = b_f + 1$, $\text{board}[(b_f + 1, 5)] = \text{'P'}$, AND $\text{board}[(b_f - 1, 5)] \ne \text{'P'}$ (forbids `'P'` only; `'.'`, `'p'`, `'K'`, `'k'`, and any non-pawn piece remain allowed on $(b_f - 1, 5)$!).
4. **C19 Bishop-Colour Army & Opposing-File Constraints `(F), (G), (O)`:**
   Let $(w_P, w_Q, w_R, w_{LB}, w_{DB}, w_N)$ and $(b_P, b_Q, b_R, b_{LB}, b_{DB}, b_N)$ be the **total** piece counts (including all fixed castling rooks and fixed EP pawns), with
   $$w_{\text{Tot}} = 1 + w_P + w_Q + w_R + w_{LB} + w_{DB} + w_N, \quad b_{\text{Tot}} = 1 + b_P + b_Q + b_R + b_{LB} + b_{DB} + b_N, \quad c = 32 - w_{\text{Tot}} - b_{\text{Tot}},$$
   $$W' = \max(w_Q - 1, 0) + \max(w_R - 2, 0) + \max(w_{LB} - 1, 0) + \max(w_{DB} - 1, 0) + \max(w_N - 2, 0),$$
   $$B' = \max(b_Q - 1, 0) + \max(b_R - 2, 0) + \max(b_{LB} - 1, 0) + \max(b_{DB} - 1, 0) + \max(b_N - 2, 0),$$
   and $O(x) \in \{0..8\}$ = number of files $f \in \{0..7\}$ containing at least one `'P'` strictly below a `'p'` (equivalently a consecutive `('P', 'p')` in bottom-to-top pawn order on file $f$, including fixed EP pawns). Require:
   - **(F)** $w_P + W' \le 8$ and $b_P + B' \le 8$;
   - **(G)** $(8 - b_P - B') + c - W' \ge 0$ and $(8 - w_P - W') + c - B' \ge 0$;
   - **(O)** $O(x) \ge \text{minopp}(x) := \max\bigl(0,\; (w_P + W') + (b_P + B') - 8 - c\bigr)$.

### 2.2 Local Non-Mover-King Zone $Z_{\text{loc}}(s_k)$ and Set $R_0^{\text{WTM}}$
For Black's king $s_k = (f_k, r_k)$, define its pairwise-disjoint local attack zones:
- $Z_1(s_k) := A_{\text{orth}}(s_k) = \{(f, r) \in \{0..7\}\times\{1..8\} : |f - f_k| + |r - r_k| = 1\}$ ($\le 4$ squares, all colour $\overline{c(s_k)}$),
- $Z_2(s_k) := A_{\text{diag}}(s_k) = \{(f, r) \in \{0..7\}\times\{1..8\} : |f - f_k| = |r - r_k| = 1\}$ ($\le 4$ squares, all colour $c(s_k)$),
- $Z_3(s_k) := A_{\text{knight}}(s_k) = \{(f, r) \in \{0..7\}\times\{1..8\} : \{|f - f_k|, |r - r_k|\} = \{1, 2\}\}$ ($\le 8$ squares, all colour $\overline{c(s_k)}$),
- $Z_{\text{pawn}}(s_k) := \{(f_k - 1, r_k - 1), (f_k + 1, r_k - 1)\} \cap (\{0..7\} \times \{2..7\}) \subseteq Z_2(s_k)$ ($\le 2$ squares).

Then $x \in R_0^{\text{WTM}}$ iff $x \in R_{\text{BC}}^{\text{WTM}}$ AND:
1. **Non-adjacent kings (`adjK`):** $s_K \notin Z_1(s_k) \cup Z_2(s_k)$, i.e., $\max(|f_K - f_k|, |r_K - r_k|) \ge 2$;
2. **No local White pawn check:** $\forall s \in Z_{\text{pawn}}(s_k)$, $\text{board}[s] \ne \text{'P'}$;
3. **No local White knight check:** $\forall s \in Z_3(s_k)$, $\text{board}[s] \ne \text{'N'}$;
4. **No adjacent White slider check:** $\forall s \in Z_1(s_k)$, $\text{board}[s] \notin \{\text{'Q'}, \text{'R'}\}$; $\forall s \in Z_2(s_k)$, $\text{board}[s] \notin \{\text{'Q'}, \text{'B'}\}$.

### 2.3 Untruncated 7-Role `Mode A` ($R_{0A}^{\text{WTM}}$) and Exact 8-Ray NTM Checks ($R_1^{\text{WTM}}, R_2^{\text{WTM}}$)
1. **7-Role `Mode A`:** For each file $f \in \{0..7\}$, let $\text{col}(f) \in \{\text{W}, \text{B}\}^*$ be the bottom-to-top sequence of `'P'` $\mapsto$ `'W'` and `'p'` $\mapsto$ `'B'` on ranks $2..7$ (including fixed EP pawns). Map $\text{col}(f)$ to its 5-bit role mask $\rho_f$:
   - `""` $\mapsto 30$ (`0b11110`, idx `0`), `"WB"` $\mapsto 25$ (`0b11001`, idx `1`), `"W"` $\mapsto 10$ (`0b01010`, idx `2`), `"B"` $\mapsto 20$ (`0b10100`, idx `3`),
   - `"WW"`, `"WWB"`, `"WBW"` $\mapsto 8$ (`0b01000`, idx `4`),
   - `"BB"`, `"WBB"`, `"BWB"` $\mapsto 16$ (`0b10000`, idx `5`),
   - all other strings $\mapsto 0$ (`0b00000`, idx `6`).

   Define $\text{minK}(\rho_0, \dots, \rho_7) \in \{0..6\}$ as the minimum sum $\sum_j \text{cost}(I_j)$ over all partitions of $\{0..7\}$ into contiguous intervals $I = [L, R]$ of length $\ell = R - L + 1$:
   - cost $0$ ($\ell = 1$) iff $\rho_L \mathbin{\&} 1$;
   - cost $1$ ($\ell = 1$) iff $\rho_L \mathbin{\&} 6$;
   - cost $1$ ($\ell = 2$) iff $((\rho_L \mathbin{\&} 4) \land (\rho_{L+1} \mathbin{\&} 8)) \lor ((\rho_{L+1} \mathbin{\&} 4) \land (\rho_L \mathbin{\&} 8)) \lor ((\rho_L \mathbin{\&} 2) \land (\rho_{L+1} \mathbin{\&} 16)) \lor ((\rho_{L+1} \mathbin{\&} 2) \land (\rho_L \mathbin{\&} 16))$;
   - cost $2$ ($\ell = 2$) unconditionally;
   - cost $\ell - 1$ ($\ell \ge 3$) unconditionally.

   Universally $\text{minK} \le 6$, and Mode A failures occur only for $c \in \{1, 2, 3, 4, 5\}$ (`044` Lemma 3.4).
   $$R_{0A}^{\text{WTM}} := \{x \in R_0^{\text{WTM}} : \text{minK}(x) \le c(x)\}.$$
2. **Distant 8-Ray NTM Check Count $K_{\text{far}}(x) \in \{0..8\}$:** Along each of the 8 compass rays $\vec{v}_r$ from $s_k$ ($r \in \{0..3\}$ orthogonal: $(\pm 1, 0), (0, \pm 1)$; $r \in \{4..7\}$ diagonal: $(\pm 1, \pm 1)$), walk $d = 1, 2, \dots$ until the first non-empty square $s_d = s_k + d\vec{v}_r$ (if any). Ray $r$ is a distant checking ray iff $d \ge 2$ and $\text{board}[s_d] \in \{\text{'Q'}, \text{'R'}\}$ ($r \le 3$) or $\{\text{'Q'}, \text{'B'}\}$ ($r \ge 4$).
   $$R_1^{\text{WTM}} := \{x \in R_0^{\text{WTM}} : \text{case 000} \implies K_{\text{far}}(x) = 0\}, \qquad R_2^{\text{WTM}} := R_1^{\text{WTM}} \cap R_{0A}^{\text{WTM}}.$$

---

## 3. Exact Definition of Close-Range Attackers, B2, and the New Sets $R_{0B}, R_{0AB}, R_{1B}, R_3$ (`PROVEN`)

### 3.1 Close-Range Attack Zones Around the Side-to-Move King $s_K$ (WTM)
For any WTM position $x \in R_0^{\text{WTM}}$ with White king at $s_K = (f_K, r_K) \in \{0..7\} \times \{1..8\}$, define the three **pairwise-disjoint** close-range zones around $s_K$:
- $W_1(s_K) := A_{\text{orth}}(s_K) = \{(f, r) \in \{0..7\}\times\{1..8\} : |f - f_K| + |r - r_K| = 1\}$ ($\le 4$ squares, all colour $\overline{c(s_K)}$),
- $W_2(s_K) := A_{\text{diag}}(s_K) = \{(f, r) \in \{0..7\}\times\{1..8\} : |f - f_K| = |r - r_K| = 1\}$ ($\le 4$ squares, all colour $c(s_K)$),
- $W_3(s_K) := A_{\text{knight}}(s_K) = \{(f, r) \in \{0..7\}\times\{1..8\} : \{|f - f_K|, |r - r_K|\} = \{1, 2\}\}$ ($\le 8$ squares, all colour $\overline{c(s_K)}$),
and the **close-range Black pawn attack subset**:
- $W_{\text{pawn}}(s_K) := \{(f_K - 1, r_K + 1), (f_K + 1, r_K + 1)\} \cap (\{0..7\} \times \{2..7\}) \subseteq W_2(s_K)$ ($\le 2$ squares).
  *(Boundary notes: when $r_K = 1$, $r_K + 1 = 2 \in \{2..7\}$, so Black pawns on rank 2 attack White's king on rank 1; when $r_K = 6$, $r_K + 1 = 7 \in \{2..7\}$, so Black pawns on rank 7 are included in $W_{\text{pawn}}(s_K)$; when $r_K \in \{7, 8\}$, $W_{\text{pawn}}(s_K) = \emptyset$ since rank 8 holds no pawns.)*

Let $A_{\text{loc}}(s_K) := W_1(s_K) \sqcup W_2(s_K) \sqcup W_3(s_K)$ ($|A_{\text{loc}}(s_K)| \le 16$).

### 3.2 Exact Close-Range Attacker Count $k_{\text{loc}}(x)$ and the B2 Predicate
For each square $s \in A_{\text{loc}}(s_K)$, define the close-range Black attacker indicator $\alpha_{\text{WTM}}(x, s) \in \{0, 1\}$:
$$\alpha_{\text{WTM}}(x, s) := \begin{cases}
1 & \text{if } s \in W_1(s_K) \text{ and } \text{board}[s] \in \{\text{'q'}, \text{'r'}\}, \\
1 & \text{if } s \in W_2(s_K) \setminus W_{\text{pawn}}(s_K) \text{ and } \text{board}[s] \in \{\text{'q'}, \text{'b'}\}, \\
1 & \text{if } s \in W_{\text{pawn}}(s_K) \text{ and } \text{board}[s] \in \{\text{'p'}, \text{'q'}, \text{'b'}\}, \\
1 & \text{if } s \in W_3(s_K) \text{ and } \text{board}[s] = \text{'n'}, \\
0 & \text{otherwise.}
\end{cases}$$
*(Clarifications: (i) Each square holds at most one piece, so `'p'` and `'q'/'b'` are mutually exclusive on any square $s \in W_{\text{pawn}}(s_K)$. (ii) Black's king `'k'` is already excluded from $W_1(s_K) \cup W_2(s_K)$ by `adjK` in $R_0 \dots R_2$ and always has $\alpha_{\text{WTM}} = 0$. (iii) Non-attacking enemy pieces — e.g. `'b'` or `'p'` on $W_1(s_K)$, `'r'` on $W_2(s_K)$, `'p'` on $W_2(s_K) \setminus W_{\text{pawn}}(s_K)$ [behind $s_K$], or non-knights on $W_3(s_K)$ — have $\alpha_{\text{WTM}} = 0$. (iv) Distant sliders at distance $d \ge 2$ along rays from $s_K$ do NOT contribute to $k_{\text{loc}}$. (v) ALL Black pieces on the board, including fixed castling rooks `'r'` on `a8`/`h8` and fixed EP pawn `'p'` on $(b_f, 5)$, ARE included in $\alpha_{\text{WTM}}(x, s)$!)*

Define the **exact close-range attacker count** on $s_K$:
$$k_{\text{loc}}^{\text{WTM}}(x) := \sum_{s \in A_{\text{loc}}(s_K)} \alpha_{\text{WTM}}(x, s) = k_p(x) + k_{\text{orth}}(x) + k_{\text{diag}}(x) + k_{\text{kn}}(x) \in \{0,\dots,16\},$$
where $k_p = |\{s \in W_{\text{pawn}} : \text{board}[s] = \text{'p'}\}| \in \{0, 1, 2\}$, $k_{\text{orth}} = |\{s \in W_1 : \text{board}[s] \in \{\text{'q'}, \text{'r'}\}\}| \in \{0..4\}$, $k_{\text{diag}} = |\{s \in W_2 : \text{board}[s] \in \{\text{'q'}, \text{'b'}\}\}| \in \{0..4\}$, and $k_{\text{kn}} = |\{s \in W_3 : \text{board}[s] = \text{'n'}\}| \in \{0..8\}$.

For a **BTM** position $y \in \mathcal{D}_1^{\text{BTM}}$, $k_{\text{loc}}^{\text{BTM}}(y)$ is defined identically with colours swapped and pawn capture direction reversed (White `'P'` on $(f_k \pm 1, r_k - 1) \cap \{0..7\}\times\{2..7\}$, White `'Q'/'R'` on $A_{\text{orth}}(s_k)$, White `'Q'/'B'` on $A_{\text{diag}}(s_k)$, White `'N'` on $A_{\text{knight}}(s_k)$), and satisfies $k_{\text{loc}}^{\text{BTM}}(y) = k_{\text{loc}}^{\text{WTM}}(\text{flip}(y))$ identically (`SOUNDNESS_PROOF.md` §1).

**The B2 Predicate:**
$$\mathrm{B2}(x) \;:\Longleftrightarrow\; k_{\text{loc}}(x) \le 1.$$

### 3.3 Exact Definitions of the Four New Multiplicity-1 D1 Sets
All four sets apply **B2 (`k_loc <= 1`) uniformly across ALL 32 `(wc, bc, fixp)` subcases** and use disjoint `flip` doubling ($|R_S| = 2\,|R_S^{\text{WTM}}|$, $m_{R_S} \equiv 1$):

| Set | Definition (WTM; full set $= R^{\text{WTM}} \sqcup \text{flip}(R^{\text{WTM}})$) | `case 000` NTM Rays | `Mode A` (all 32) | `B2: k_loc <= 1` (all 32) |
|---|---|---|---|---|
| **`R_0B`** | $R_{0B}^{\text{WTM}} := R_0^{\text{WTM}} \cap \{k_{\text{loc}}^{\text{WTM}} \le 1\}$ | Local only | Off | **On (all 32)** |
| **`R_0AB`** | $R_{0AB}^{\text{WTM}} := R_{0A}^{\text{WTM}} \cap \{k_{\text{loc}}^{\text{WTM}} \le 1\}$ | Local only | **On (untruncated)** | **On (all 32)** |
| **`R_1B`** | $R_{1B}^{\text{WTM}} := R_1^{\text{WTM}} \cap \{k_{\text{loc}}^{\text{WTM}} \le 1\}$ | **Exact 8-ray (`K_far = 0`)** | Off | **On (all 32)** |
| **`R_3` (= `R_2B`)** | **$R_3^{\text{WTM}} := R_2^{\text{WTM}} \cap \{k_{\text{loc}}^{\text{WTM}} \le 1\}$** | **Exact 8-ray (`K_far = 0`)** | **On (untruncated)** | **On (all 32)** |

**Mandatory Subtotals Logged Unambiguously:**
Every exact output MUST report both the **`case 000`** (`- - noEP`) subtotal and the **`other 31`** (castling + EP) subtotal separately, as well as their sum (the full all-32 total):
- **Full all-32 flagship bound:** $|R_3| = 2\bigl(|R_3^{\text{WTM}}(\text{case 000})| + |R_3^{\text{WTM}}(\text{other 31})|\bigr)$.
- **Hybrid fallback reference (if comparing `case 000`-only B2):** $|R_{3,\text{000only}}| := 2\bigl(|R_3^{\text{WTM}}(\text{case 000})| + |R_2^{\text{WTM}}(\text{other 31})|\bigr)$, where $|R_2^{\text{WTM}}(\text{other 31})| = 8{,}518{,}333{,}293{,}582{,}400{,}689{,}238{,}074{,}725{,}903{,}682{,}988{,}659{,}231$ (`COMPUTED`, `044`). Note $|R_3| < |R_{3,\text{000only}}| < |R_2|$.

**Exact Inclusion Lattice (`PROVEN` in `SOUNDNESS_PROOF.md`):**
$$L \;\subseteq\; R_3 \;\subseteq\; R_{1B} \;\subseteq\; R_{0B} \;\subseteq\; R_0 \;\subseteq\; R_{\text{BC}}, \qquad R_3 \;\subseteq\; R_{0AB} \;\subseteq\; R_{0B}, \qquad R_3 \;\subseteq\; R_2 \;\subseteq\; R_1 \;\subseteq\; R_0, \qquad R_{0AB} \;\subseteq\; R_{0A} \;\subseteq\; R_0.$$

---

## 4. Exact Two-King Conditioning $(s_k, s_K)$ & Fixed-Piece / Overlap / Ray Rules (`PROVEN`)

### 4.1 Valid $(s_k, s_K)$ Pairs Across All 32 Subcases
Fix a WTM subcase $(\text{wc}, \text{bc}, \text{fixp})$ and (if $\text{fixp} = 1$) one of the 14 disjoint EP branches $(b_f, w_f, \text{branch})$. Define the fixed-square sets:
- $F_{\text{fix}}^W$: $e1$ (`'K'`, if $\text{wc} \ne -$), $h1$ (`'R'`, if $K \in \text{wc}$), $a1$ (`'R'`, if $Q \in \text{wc}$), $(w_f, 5)$ (`'P'`, if $\text{fixp} = 1$).
- $F_{\text{fix}}^B$: $e8$ (`'k'`, if $\text{bc} \ne -$), $h8$ (`'r'`, if $k \in \text{bc}$), $a8$ (`'r'`, if $q \in \text{bc}$), $(b_f, 5)$ (`'p'`, if $\text{fixp} = 1$).
- $F_{\text{fix}}^{\text{emp}}$: $\{(b_f, 6), (b_f, 7)\}$ (fixed `'.'`, if $\text{fixp} = 1$).
- **EP Branch R non-fixed restriction ($b_f \in \{1..6\}$, `branch = R` only):** square $(b_f - 1, 5)$ is **NOT** in $F_{\text{fix}}$; it is only forbidden from holding `'P'`. In particular, **$s_k$ or $s_K$ MAY occupy $(b_f - 1, 5)$**, and an unfixed `'p'` MAY occupy $(b_f - 1, 5)$ (and counts toward $k_{\text{loc}}$ if $(b_f - 1, 5) \in W_{\text{pawn}}(s_K)$!).

An ordered pair $(s_k, s_K) \in \{0..63\}^2$ is **valid** for this subcase/branch iff ALL of the following hold:
1. **Black king $s_k$:**
   - If $\text{bc} \ne -$: $s_k = e8$.
   - If $\text{bc} = -$: $s_k \notin F_{\text{fix}}^W \cup F_{\text{fix}}^B \cup F_{\text{fix}}^{\text{emp}}$ (all fixed squares).
2. **White king $s_K$:**
   - If $\text{wc} \ne -$: $s_K = e1$.
   - If $\text{wc} = -$: $s_K \notin F_{\text{fix}}^W \cup F_{\text{fix}}^B \cup F_{\text{fix}}^{\text{emp}}$ (all fixed squares).
3. **Non-adjacent kings (`adjK`):** $\max(|f_K - f_k|, |r_K - r_k|) \ge 2$ (which also ensures $s_k \ne s_K$).
4. **No fixed White local attack on $s_k$ (from $R_0$):**
   - If $K \in \text{wc}$: $s_k \notin \{g1, h2\}$ (orthogonally adjacent to fixed `'R'` on $h1$).
   - If $Q \in \text{wc}$: $s_k \notin \{b1, a2\}$ (orthogonally adjacent to fixed `'R'` on $a1$).
   - If $\text{fixp} = 1$: $s_k \notin \{(w_f - 1, 6), (w_f + 1, 6)\} \cap (\{0..7\} \times \{6\})$ (attacked by fixed `'P'` on $(w_f, 5)$).
   *(Note: on the 31 castling/EP subcases, distant checks from fixed `wR` on $a1$/$h1$ are NOT excluded, matching `044` `SPEC_R.md` §2.4–2.5.)*

**Exact Subcase Pair-Count Inventory (`PROVEN`):**
- **18 subcases** ($\text{wc} \ne -$ and $\text{bc} \ne -$): **1 pair** $(s_k, s_K) = (e8, e1)$ (per EP branch if $\text{fixp} = 1$).
- **6 subcases** ($\text{wc} \ne -$, $\text{bc} = -$): $s_K = e1$ fixed; for $\text{fixp} = 0$, exactly `55` (`K`), `55` (`Q`), `52` (`KQ`) valid $s_k$.
- **6 subcases** ($\text{wc} = -$, $\text{bc} \ne -$): $s_k = e8$ fixed; for $\text{fixp} = 0$, exactly `57` (`k`), `57` (`q`), `56` (`kq`) valid $s_K$.
- **1 subcase** (`- - EP`, 14 disjoint branches): both kings free outside the 4 fixed EP squares (and $s_k$ outside fixed `wP` attack squares).
- **1 subcase** (`case 000`: `- - noEP`): **$4 \times 60 + 24 \times 58 + 36 \times 55 = \mathbf{3,612}$** valid pairs $\longrightarrow$ **`1,806` canonical pairs** under L–R reflection $\mu$ (§4.5).

### 4.2 Fixed Black Close-Range Attackers on $s_K$ ($k_{\text{fix}}(s_K)$) — CRITICAL EDGE CASES
Because $k_{\text{loc}}(x)$ counts ALL close-range Black attackers on $s_K$, every fixed Black piece in $F_{\text{fix}}^B$ MUST be checked for close-range attack on $s_K$:
$$k_{\text{fix}}(s_K) := \mathbf{1}[k \in \text{bc} \land s_K \in \{g8, h7\}] \;+\; \mathbf{1}[q \in \text{bc} \land s_K \in \{a7, b8\}] \;+\; \mathbf{1}[\text{fixp} = 1 \land s_K \in \{(b_f - 1, 4), (b_f + 1, 4)\}].$$
- **Exact range (`PROVEN`):** Because $\{g8, h7\}$, $\{a7, b8\}$, and rank-4 squares $\{(b_f \pm 1, 4)\}$ are pairwise disjoint, **$k_{\text{fix}}(s_K) \in \{0, 1\}$ always**! (Fixed `'k'` on $e8$ never attacks $s_K$ by `adjK`.)
- **Non-attacking fixed Black squares (`k_fix += 0`, still removed from free squares):**
  - Fixed `'r'` on $h8$ does NOT attack $s_K = g7$ (diagonal) or $s_K \in \{f8, h6\}$ (distance 2, distant check).
  - Fixed `'r'` on $a8$ does NOT attack $s_K = b7$ (diagonal) or $s_K \in \{c8, a6\}$ (distance 2).
  - Fixed `'p'` on $(b_f, 5)$ does NOT attack $s_K = (b_f, 4)$ (orthogonal), $s_K = (b_f \pm 1, 6)$ (behind Black pawn; also $b_f, 6$ is fixed empty), or $s_K = (b_f \pm 1, 5)$ (orthogonal).
- **Remaining unfixed close-range attacker budget:** Let $k_{\text{unfix}}(x) := k_{\text{loc}}^{\text{WTM}}(x) - k_{\text{fix}}(s_K)$ be the count of **unfixed** close-range Black attackers on $s_K$. Then:
  $$\mathrm{B2}(x) \;\Longleftrightarrow\; k_{\text{unfix}}(x) \le 1 - k_{\text{fix}}(s_K) = \begin{cases} 1 & \text{if } k_{\text{fix}}(s_K) = 0, \\ 0 & \text{if } k_{\text{fix}}(s_K) = 1. \end{cases}$$
- **Occupied non-free squares:** Every square in $F_{\text{occ}} := \{s_k, s_K\} \cup F_{\text{fix}}^W \cup F_{\text{fix}}^B \cup F_{\text{fix}}^{\text{emp}}$ is unavailable to ALL unfixed pawns and ALL unfixed non-pawn pieces, and MUST be deducted from every local zone ($Z_1, Z_2, Z_3, Z_{\text{pawn}}, W_1, W_2, W_3, W_{\text{pawn}}$) and colour pool it intersects.

### 4.3 Overlapping Local Zones $Z_{\text{loc}}(s_k) \cap W_{\text{loc}}(s_K)$
When $s_k$ and $s_K$ have small separation (e.g., Chebyshev distance 2–4), a free square $s \notin F_{\text{occ}}$ can simultaneously lie in some $Z_i(s_k)$ ($i \in \{1, 2, 3\}$) and some $W_j(s_K)$ ($j \in \{1, 2, 3\}$), and possibly in $Z_{\text{pawn}}(s_k)$ and/or $W_{\text{pawn}}(s_K)$.
- On every free square $s \notin F_{\text{occ}}$, the two constraints apply **simultaneously** to the single piece (or `'.'`) placed on $s$:
  1. **White pieces** on $s$ obey $Z_{\text{loc}}(s_k)$'s prohibition (`P` forbidden on $Z_{\text{pawn}}$; `Q, R` forbidden on $Z_1$; `Q, B` forbidden on $Z_2$; `N` forbidden on $Z_3$; plus `P` forbidden on $(b_f - 1, 5)$ in EP Branch R) and always contribute `0` to $k_{\text{unfix}}$.
  2. **Black pieces** on $s$ are never forbidden by $Z_{\text{loc}}(s_k)$ and contribute `+1` to $k_{\text{unfix}}$ iff $s \in W_{\text{pawn}}$ with `'p'`, $s \in W_1$ with `'q'/'r'`, $s \in W_2$ with `'q'/'b'`, or $s \in W_3$ with `'n'`.
  3. **Mutual exclusivity on $s$:** Each free square $s$ holds at most one piece (either empty, a permitted White piece, or a Black piece), so placing a White piece on $s$ occupies $s$ and prevents any Black piece from occupying $s$, and vice versa.
- *(Note on knight-jump kings: if $s_K \in Z_3(s_k)$ — equivalently $s_k \in W_3(s_K)$ — then $s_K$ is occupied by `'K'` [deducted from $Z_3(s_k)$] and $s_k$ is occupied by `'k'` [deducted from $W_3(s_K)$].)*

### 4.4 Exact 8-Ray Truncation by $s_K$ and Ray–$W_{\text{loc}}(s_K)$ Overlap (`case 000`)
On **`case 000`** (`- - noEP`) in $R_{1B}^{\text{WTM}}$ and $R_3^{\text{WTM}}$, we require $K_{\text{far}}(x) = 0$ along all 8 compass rays $\vec{v}_r$ ($r \in \{0..7\}$) from $s_k$:
1. **Strict ray truncation by $s_K$:** If $s_K$ lies along ray $r$ at distance $d_K \ge 2$ ($s_K = s_k + d_K \vec{v}_r$), then `'K'` permanently blocks ray $r$ at $d_K$. Therefore ray $r$ can deliver a distant White slider check to $s_k$ **only** at distances
   $$d \in \{2, \dots, L_r(s_k, s_K)\}, \qquad L_r(s_k, s_K) := \begin{cases} d_K - 1 & \text{if } s_K \text{ lies on ray } r \text{ at distance } d_K, \\ L_r(s_k) & \text{otherwise,} \end{cases}$$
   where $L_r(s_k)$ is the distance from $s_k$ to the board edge along $\vec{v}_r$. In particular, when $d_K = 2$, $L_r(s_k, s_K) = 1 < 2$, so ray $r$ has **zero** distant checking events!
2. **Ray-mask overlap with $W_{\text{loc}}(s_K)$:** In exact 8-ray inclusion-exclusion $\sum_{A \subseteq \{0..7\}} (-1)^{|A|} |\bigcap_{r \in A} E_r|$, an active checking tuple fixes mask $M = \bigsqcup_{r \in A} \{s_k + j\vec{v}_r : 1 \le j \le d_r\}$ (empty on $1 \le j < d_r$; White slider `'Q'/'R'/'B'` on $j = d_r$). Every square $s \in M$ is **unavailable to pawns and unfixed pieces** (and thus deducted from whichever of $Z_1, Z_2, W_1, W_2, W_3, W_{\text{pawn}}$ and colour pools it intersects), while contributing `0` to $k_{\text{loc}}(x)$ (since every square in $M$ holds either `'.'` or a White slider).

### 4.5 Exact Symmetries (`PROVEN` in `SOUNDNESS_PROOF.md`)
Let $\mu(f, r) = (7 - f, r)$ be left-right board reflection:
1. **`case 000` (`- - noEP`):** $\mu$ is an exact fixed-point-free involution on the `3,612` valid $(s_k, s_K)$ pairs, preserving `adjK`, relative bishop colours, $O(x)$, `Mode A` $\text{minK}(x)$, local NTM checks, all 8 rays (including $s_K$ truncation), and $k_{\text{loc}}(x)$. Hence the `3,612` pairs reduce without approximation to **`1,806` canonical pairs** $\{(s_k, s_K) : f_k \in \{0, 1, 2, 3\},\; \max(|f_K - f_k|, |r_K - r_k|) \ge 2\}$, each carrying weight **`2`**.
2. **`(-, -, EP)`:** $\mu$ maps the **union** `Branch L ⊔ Branch R` of file $b_f \in \{0..3\}$ bijectively onto `Branch L ⊔ Branch R` of file $7 - b_f \in \{4..7\}$ (individual Branch L does NOT mirror to Branch L; only the union mirrors).
3. **All 30 castling subcases ($\text{wc} \ne -$ or $\text{bc} \ne -$):** **NO L–R symmetry is assumed** (files `e`, `a`, `h` are asymmetric); every valid $(s_k, s_K)$ pair and every EP branch MUST be evaluated directly.

---

## 5. Mandatory Toggles & Exact Verification Slices for Clean-Room Reconciliation

### 5.1 Mandatory Toggle `--b2 off` (Exact Digit-for-Digit `044` Reproduction Gate)
Running the two-king counter with **`--b2 off`** (conditioning on all valid $(s_k, s_K)$ pairs without applying $k_{\text{loc}} \le 1$) MUST reproduce Experiment `044`'s verified exact integers **digit-for-digit (`0`-digit tolerance)** (`experiments/044-hybrid-bound/m2_exact/m2_exact_counts.json`, `out_d1_local.txt`, `out_d1_local_modea.txt`, `out_d1_r1_r2_case000.txt`):

| Mode (`--b2 off`) | Scope | Exact Reference (`COMPUTED`, `044`) |
|---|---|---:|
| `R_0` | Full `2 × WTM` (`all 32`) | `1998301650993032394156371050629626045833816398` |
| `R_0A` | Full `2 × WTM` (`all 32`) | `1634300578981094429826791054758765077875748618` |
| `R_1` | Full `2 × WTM` (`all 32`) | `1215562875469655780634318851823800906663725238` |
| **`R_2`** | **Full `2 × WTM` (`all 32`)** | **`985277214587862047462011545154379649487140090`** |
| `R_0 / R_0A / R_1 / R_2` | `case 000` WTM | `988222722460385155577665862496193436571783508` / `808631956196964814224157452653478855949215078` / `596853334698696848816639763093280866986737928` / `484120274000348623041767697851286141754910814` |
| `R_0 / R_1 / R_2` | `case 000` `s_k = a1` WTM (sum over 60 $s_K$) | `28462665081954909320010761915509015092103962` / `18874829257037210327669361988935015277014967` / `15286673519539300925353351742482997927309951` |
| `R_0 / R_1 / R_2` | `case 000` `s_k = d4` WTM (sum over 55 $s_K$) | `10474210169350545378678651924872947832223046` / `4696202607692105439126330202959774062401015` / `3789886332579326185467154963204162915202359` |
| `R_0 / R_0A` | `(KQ, kq, noEP)` WTM (1 pair `(e8, e1)`) | `1387006328684210102126864885058332213` / `1164485097529899639359085925839848977` |
| `R_0 / R_0A` | `(K, kq, noEP)` WTM (1 pair `(e8, e1)`) | `33757641144059115666430678183233612224` / `27950957233968149627297097016616940760` |
| `R_0 / R_0A` | `(Q, kq, noEP)` WTM (1 pair `(e8, e1)`) | `33830217605658368849339562595916249008` / `28006051382706212472422395976690668064` |
| `R_0 / R_0A` | `(-, k, noEP)` WTM (57 pairs `(e8, s_K)`) | `908857416655742060776026142800357972606424` / `745251311272342499838299849032628638046796` |

### 5.2 Standard Logged Verification Slices (`--b2 on` and `--b2 off`)
Both `@builder` and `@verifier-exact` MUST log exact integers (WTM, decimal, zero rounding) for the following canonical slices so clean-room comparison achieves `0`-digit reconciliation across every geometric regime:

1. **Subcase & Case Totals:** All **32 `(wc, bc, fixp)` subcases**, all **18 aggregated cases**, `case 000` subtotal, `other 31` subtotal, WTM total, and `2 × WTM` grand total (for `R_0B`, `R_0AB`, and — for full or sliced runs — `R_1B`, `R_3`).
2. **8 Canonical Representative `(s_k, s_K)` Pairs on `case 000`** (covering corner/edge/center, disjoint/overlapping zones, knight-jump kings, `s_K` ray truncation at $d_K = 2, 3, 4, 7$, and rank-1/6/7/8 `W_pawn` boundaries):
   - `(a1, h8)` — corner-corner, disjoint local zones, same colour, NE ray truncated to $d \le 6$, $W_{\text{pawn}}(h8) = \emptyset$.
   - `(a1, a3)` — corner-edge, overlapping zones, same colour, N ray completely blocked ($d_K = 2$).
   - `(a1, b3)` — corner-interior, knight-jump apart ($s_K \in Z_3(s_k)$ & $s_k \in W_3(s_K)$), opposite colour, overlapping zones.
   - `(d4, d6)` — center-center, maximal close overlap, same colour, N ray blocked ($d_K = 2$), rank-7 $W_{\text{pawn}}(d6) = \{c7, e7\}$.
   - `(d4, e6)` — center-center, knight-jump apart, opposite colour, rich cross-zone overlap.
   - `(d4, h8)` — center-corner, strictly disjoint local zones, same colour, NE ray truncated to $d \le 3$.
   - `(d4, d1)` — center-edge, overlapping $Z_3(d4) \cap W_{\text{pawn}}(d1) = \{c2, e2\}$, opposite colour, S ray truncated to $d = 2$ only ($d_K = 3$), rank-2 $W_{\text{pawn}}(d1)$.
   - `(a7, h2)` — edge-edge, strictly disjoint local zones, same colour (both dark), $s_K$ not on any ray of $s_k$.
3. **5 Direct Non-Mirrored Right-Half L–R Mirror Checks on `case 000`** (evaluated directly without $\mu$-folding, MUST match left-half mirrors digit-for-digit):
   - `(h1, a8) == (a1, h8)`, `(h1, h3) == (a1, a3)`, `(e4, e6) == (d4, d6)`, `(e4, d6) == (d4, e6)`, `(e4, e1) == (d4, d1)`.
4. **Full Single-$s_k$ Families on `case 000`:**
   - Full `s_k = a1` (sum over all `60` non-adjacent $s_K$) + direct right-half mirror `s_k = h1`;
   - Full `s_k = d4` (sum over all `55` non-adjacent $s_K$) + direct right-half mirror `s_k = e4`.
5. **Castling & EP Fixed-Attacker Edge Slices:**
   - Fixed-king single-pair castling subcases: `(KQ, kq, noEP)`, `(K, kq, noEP)`, `(Q, kq, noEP)` (each 1 pair `(e8, e1)`).
   - Fixed-rook close-range attacker pairs inside `(-, k, noEP)`: `(e8, h7)` ($k_{\text{fix}} = 1$), `(e8, g8)` ($k_{\text{fix}} = 1$), vs `(e8, g7)` ($k_{\text{fix}} = 0$, diagonal non-attacking rook).
   - Fixed-EP-pawn close-range attacker & Branch-R `no_wpawn` pairs inside `(-, -, EP)` at $b_f = 4$ (`ep = e6`):
     * Branch L ($w_f = 3$, fixed `'P'` on `d5`, fixed `'p'` on `e5`): `(a8, d4)` ($k_{\text{fix}} = 1$), `(a8, f4)` ($k_{\text{fix}} = 1$), vs `(a8, e4)` ($k_{\text{fix}} = 0$);
     * Branch R ($w_f = 5$, fixed `'P'` on `f5`, fixed `'p'` on `e5`, `no_wpawn` on `d5`): `(d5, a1)` ($s_k$ on `d5`) and `(a8, d5)` ($s_K$ on `d5`).
