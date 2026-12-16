# Formal Soundness & Exactness Proof: Explicit Multiplicity-1 Supersets $R_1$ and $R_2$ (`SOUNDNESS_PROOF.md`)

**Experiment:** `experiments/044-hybrid-bound/m2_exact/` (Milestone 2)  
**Specification:** [`SPEC_R.md`](SPEC_R.md)  
**Scope:** Formal proofs that:
1. $R_{\text{BC}}, R_0, R_{0A}, R_1, R_2 \subset \mathcal{D}_1$ are **explicit sets of distinct 4-field FEN D1 positions** with multiplicity identically $m_R(x) = 1$ (zero Bonferroni inequalities, zero urposition duplicate counting),
2. Every D1-legal chess position $x \in L = L_{\text{WTM}} \sqcup L_{\text{BTM}}$ belongs to $R_2 \subseteq R_1 \subseteq R_0 \subseteq R_{\text{BC}}$ and $R_2 \subseteq R_{0A} \subseteq R_0$, yielding **proven exact upper bounds** $|L| \le |R_2| \le |R_1| \le |R_0| \le |R_{\text{BC}}|$,
3. Every DP bijection, disjoint EP partition, prefix-sum $O \ge \text{minopp}$ collapse, combined-ray inclusion-exclusion formula $W_{k_o, k_d}$, Mode A exact subtraction, symmetry, toggle identity, and exact 256-bit arithmetic bound is mathematically exact.

Every claim carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`).

---

## 1. Exact Multiplicity-1 Containment via `flip` (`PROVEN`)

### Theorem 1.1 (Disjoint Doubling & Exact Cardinality)
Let $S^{\text{WTM}} \subseteq \mathcal{D}_1^{\text{WTM}}$ be any set of WTM 4-field FEN positions, and define $S := S^{\text{WTM}} \sqcup \text{flip}(S^{\text{WTM}}) \subseteq \mathcal{D}_1$. Then:
1. $S^{\text{WTM}} \cap \text{flip}(S^{\text{WTM}}) = \emptyset$ and $|S| = 2\,|S^{\text{WTM}}|$, with every element $x \in S$ represented **exactly once** ($m_S(x) = 1$).
2. If $L_{\text{WTM}} \subseteq S^{\text{WTM}}$ and $\text{flip}(L_{\text{BTM}}) \subseteq S^{\text{WTM}}$, then $L \subseteq S$ and $|L| \le |S| = 2\,|S^{\text{WTM}}|$.

*Proof.*
1. Every $x \in S^{\text{WTM}}$ has $\text{stm}(x) = w$, while $\text{flip}$ swaps $w \leftrightarrow b$ so every $y \in \text{flip}(S^{\text{WTM}})$ has $\text{stm}(y) = b$. Hence $S^{\text{WTM}} \cap \text{flip}(S^{\text{WTM}}) = \emptyset$. Since $\text{flip} \circ \text{flip} = \text{id}_{\mathcal{D}_1}$, $\text{flip}$ is a bijection, so $|\text{flip}(S^{\text{WTM}})| = |S^{\text{WTM}}|$ and $|S| = 2\,|S^{\text{WTM}}|$.
2. Since $\text{flip}(L_{\text{BTM}}) \subseteq S^{\text{WTM}}$ and $\text{flip}^2 = \text{id}$, applying $\text{flip}$ gives $L_{\text{BTM}} = \text{flip}(\text{flip}(L_{\text{BTM}})) \subseteq \text{flip}(S^{\text{WTM}})$. Taking unions with $L_{\text{WTM}} \subseteq S^{\text{WTM}}$ gives $L = L_{\text{WTM}} \sqcup L_{\text{BTM}} \subseteq S^{\text{WTM}} \sqcup \text{flip}(S^{\text{WTM}}) = S$, whence $|L| \le |S| = 2\,|S^{\text{WTM}}|$. $\square$

*(Remark: This argument NEVER assumes $|L_{\text{WTM}}| = |L_{\text{BTM}}|$ nor $L_{\text{BTM}} = \text{flip}(L_{\text{WTM}})$.)*

---

## 2. Soundness: $L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}}) \subseteq R_2^{\text{WTM}}$ (`PROVEN`)

### Theorem 2.1 (Soundness of $R_{\text{BC}}, R_0, R_{0A}, R_1, R_2$)
Every position $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ satisfies every defining condition of $R_2^{\text{WTM}}$ (and therefore of $R_1^{\text{WTM}}, R_{0A}^{\text{WTM}}, R_0^{\text{WTM}}, R_{\text{BC}}^{\text{WTM}}$).

*Proof.* Let $z \in L$ be any D1-legal position reached by a finite legal FIDE game $G = (S_0 = P_0 \xrightarrow{m_1} \dots \xrightarrow{m_T} P_T = z)$, and let $x := z$ if $z \in L_{\text{WTM}}$, or $x := \text{flip}(z)$ if $z \in L_{\text{BTM}}$. We check each condition of `SPEC_R.md` §2:

1. **Kings, Pawn Ranks, Castling, and EP Structure (`R_BC` items 1–3):**
   - In every legal position $z$, each side has exactly one king (`K`, `k`), and no pawn stands on ranks $1$ or $8$ (pawns start on ranks $2, 7$, move forward, and must promote on reaching rank $8, 1$). This is preserved by `flip`.
   - Under `DECISIONS.md` D1, each castling right bit (`K, Q, k, q`) implies the corresponding king (`e1`/`e8`) and rook (`h1`/`a1`/`h8`/`a8`) have never moved or been captured, hence occupy those squares in $z$; `flip` swaps $(e1, h1, a1) \leftrightarrow (e8, h8, a8)$ and $(K, Q) \leftrightarrow (k, q)$, preserving the exact fixed-square structure in $x$.
   - Under D1, if $\text{ep}(z) \ne -$, then $T \ge 1$, the last move $m_T$ was a double pawn push by $\overline{\text{stm}(z)}$ across $\text{ep}(z)$ (leaving the pushed enemy pawn on rank 5 for WTM / rank 4 for BTM and both the skipped square and origin square empty), AND a strictly legal en passant capture exists in $z$ — which in particular requires at least one friendly pawn on an orthogonally adjacent file on rank 5 (WTM) / rank 4 (BTM). Applying `flip` when $z \in L_{\text{BTM}}$ maps rank-4/3/2 Black-to-move EP structure bijectively to rank-5/6/7 White-to-move EP structure with at least one `'P'` on $(b_f \pm 1, 5)$. Thus $x$ satisfies `SPEC_R.md` §2.1 items 1–3.

2. **C19 Bishop-Colour Army & Opposing-File Conditions `(F), (G), (O)` (`R_BC` item 4):**
   - By **C19** (`experiments/019-condition-p/proof.md`, Lemma 1, Lemma 2, Theorem, Corollary — independently verified by V-I and cross-model audited in `experiments/021`): letting $W, B$ be the true numbers of promotions made by White and Black in $G$, $z$ satisfies $w_P(z) + W \le 8$, $b_P(z) + B \le 8$, $c(z) = 32 - w_{\text{Tot}}(z) - b_{\text{Tot}}(z)$, and
     $$O(z) \ge (w_P(z) + W) + (b_P(z) + B) - 8 - c(z),$$
     where $O(z)$ is the number of files $f \in \{0..7\}$ whose pawn sequence (ordered from rank 2 to rank 7) contains a consecutive `('P', 'p')` pair.
   - **Equivalence of consecutive `('P', 'p')` and any `'P'` strictly below a `'p'` (`PROVEN`):**
     ($\Rightarrow$) Immediate. ($\Leftarrow$) If file $f$ holds `'P'` at index $i$ and `'p'` at index $j > i$ in its bottom-to-top pawn sequence $s[0..m-1]$, then considering $s[i], s[i+1], \dots, s[j]$ (which begins with `'P'` and ends with `'p'`), there must exist an index $k \in \{i, \dots, j-1\}$ with $s[k] = \text{'P'}$ and $s[k+1] = \text{'p'}$. Thus $O(z)$ equals the exact count of files containing some `'P'` strictly below some `'p'`.
   - Since each side starts with $1Q, 2R, 1\text{LB}, 1\text{DB}, 2N$ and bishops never change square colour, $W'(z) \le W$ and $B'(z) \le B$ are valid lower bounds (and when castling rights lock $\text{fixwr}$ original rooks, $\max(r_{\text{unfixed}} - (2 - \text{fixwr}), 0) = \max(w_R - 2, 0)$ identically). By C19 Corollary, `(F), (G), (O)` hold for $z$ with $(W'(z), B'(z))$.
   - Under `flip` (when $z \in L_{\text{BTM}}$): $c(\text{flip}(z)) = c(z)$, $O(\text{flip}(z)) = O(z)$ (reversing rank order and swapping `'P' <-> 'p'` maps `'P'` below `'p'` to `'P'` below `'p'`), $(w_P, b_P)$ swaps, light and dark square colours swap (swapping $w_{LB} \leftrightarrow b_{DB}$ and $w_{DB} \leftrightarrow b_{LB}$, leaving $W' \leftrightarrow B'$), and `(F), (G), (O)` are symmetric under swapping White $\leftrightarrow$ Black. Thus $x$ satisfies `(F), (G), (O)`, proving $x \in R_{\text{BC}}^{\text{WTM}}$.

3. **Non-Adjacent Kings & Zero Local/Distant NTM Checks (`R_0` and `R_1`):**
   - In every legal position $z$, the side NOT to move just completed a legal move (or $z = S_0$ where neither king is in check), so under FIDE rules the non-mover's king is NOT in check by any unit of the side to move, and the two kings are never adjacent.
   - If $z \in L_{\text{WTM}}$, Black is not to move, so Black's king $s_k$ is non-adjacent to `'K'`, has zero local White attackers (`P`, `N`, adjacent `Q/R/B`), and has $K_{\text{far}}(z) = 0$.
   - If $z \in L_{\text{BTM}}$, White is not to move, so White's king is non-adjacent to `'k'` and unattacked by all Black units; applying `flip` maps White's king to Black's king $s_k(x)$ and preserves king adjacency, pawn capture direction (Black southward $\mapsto$ White northward), knight jumps, adjacent orthogonal/diagonal attacks, and all 8 slider rays (with blockers mapped bijectively to blockers). Hence $x = \text{flip}(z)$ has non-adjacent kings, zero local White checks on $s_k(x)$, and $K_{\text{far}}(x) = 0$.
   - Therefore $x \in R_0^{\text{WTM}}$ and $x \in R_1^{\text{WTM}}$.

4. **Untruncated 7-Role Pawn-Column Chain Feasibility `Mode A` (`R_0A` and `R_2`):**
   - By `experiments/029-sound-prefilters/proofs.md` Theorem 3.1 and `experiments/036-further-exclusions/soundness_proof_5b.md` Theorem 3.1 (`PROVEN`), for EVERY D1-legal position $z \in L$ (for ALL castling rights, ALL EP states, and ALL total capture counts $c(z) = w_M(z) + b_M(z) \in \{0..30\}$), the connected components $I_1 \sqcup \dots \sqcup I_m$ of the pawn-capture multigraph $H(G)$ witness a partition of $\{0..7\}$ with component costs $(w_j, b_j)$ satisfying $\sum_j (w_j + b_j) \le w_M(z) + b_M(z) = c(z)$ and every component satisfying one of `(R1.0), (R1.b), (R1.w), (R2.b), (R2.w), (R2.gen), (R3+.gen)`.
   - Since `Mode A` relaxes `(R1.b)/(R1.w)` and `(R2.b)/(R2.w)` to total cost $w_j + b_j = 1$ (and `(R2.gen)` to $2$, `(R3+.gen)` to $\ell - 1$), we have $\text{minK}(\rho(\text{col}_z(0)), \dots, \rho(\text{col}_z(7))) \le \sum_j (w_j + b_j) \le c(z)$.
   - **Exact `flip` invariance of `Mode A` (`PROVEN`):** Under $x = \text{flip}(z)$, $c(x) = c(z)$ and on each file $f$ reversing rank order and swapping `'W' <-> 'B'` maps `"" <-> ""`, `"WB" <-> "WB"`, `"W" <-> "B"`, `"WW" <-> "BB"`, `"WWB" <-> "WBB"`, `"WBW" <-> "BWB"`, and role `6 <-> 6`. This swaps bit 1 $\leftrightarrow$ bit 2 and bit 3 $\leftrightarrow$ bit 4 while preserving bit 0, leaving every Mode A rule cost identically invariant. Hence $\text{minK}(x) = \text{minK}(z) \le c(z) = c(x)$.
   - Therefore $x \in R_{0A}^{\text{WTM}}$ and $x \in R_1^{\text{WTM}} \cap R_{0A}^{\text{WTM}} = R_2^{\text{WTM}}$.

Combining Theorem 1.1 and Theorem 2.1 gives:
$$L \subseteq R_2 \subseteq R_1 \subseteq R_0 \subseteq R_{\text{BC}} \quad \text{and} \quad R_2 \subseteq R_{0A} \subseteq R_0,$$
and therefore the **exact proven upper bounds**:
$$|L| \le |R_2| \le |R_1| \le |R_0| \le |R_{\text{BC}}|. \qquad \square$$

---

## 3. Exactness of the Counting Algorithms (`PROVEN`)

### 3.1 Exact Multiplicity-1 Disjoint EP Partition (`Lemma 3.1`, `PROVEN`)
For any fixed $(\text{wc}, \text{bc})$ and $\text{fixp} = 1$:
- Distinct values of $b_f \in \{0..7\}$ have distinct 4-field FEN $\text{ep} = (b_f, 6)$, hence are pairwise disjoint.
- For $b_f = 0$ (resp. $b_f = 7$), the unique adjacent file is $w_f = 1$ (resp. $w_f = 6$), so forcing $\text{board}[(w_f, 5)] = \text{'P'}$ covers every valid board once.
- For each $b_f \in \{1..6\}$, every valid board has $\text{board}[(b_f - 1, 5)] = \text{'P'} \lor \text{board}[(b_f + 1, 5)] = \text{'P'}$. Partitioning into:
  - **Branch L:** $\text{board}[(b_f - 1, 5)] = \text{'P'}$ (no restriction on $(b_f + 1, 5)$), and
  - **Branch R:** $\text{board}[(b_f + 1, 5)] = \text{'P'}$ AND $\text{board}[(b_f - 1, 5)] \ne \text{'P'}$ (implemented by setting bit $(b_f - 1, 5)$ in `no_wpawn_mask`, which forbids `'P'` while still permitting empty, `'p'`, or any non-pawn piece)
  yields a pairwise-disjoint exact partition of all valid EP boards for $b_f$.
- In the 8-file pawn DP on file $w_f$ (resp. $b_f$), the fixed `'P'` on $(w_f, 5)$ (resp. fixed `'p'` on $(b_f, 5)$ and fixed empty $(b_f, 6), (b_f, 7)$) are included directly when constructing the file string $\text{col}(f)$, computing $\text{has\_opp}(\text{col}(f)) \in \{0, 1\}$ and $\text{role}(\text{col}(f)) \in \{0..6\}$, while counting only unfixed pawns in $(dw, db, dp_1, dp_2, dp_3, dp_4)$. Every distinct 8-file pawn board is generated **exactly once**. $\square$

### 3.2 Exact Prefix-Sum Collapse $O(x) \ge \text{minopp}(x)$ (`Lemma 3.2`, `PROVEN`)
Let $V^{\text{ur}}[m][wp][bp][z]$ be the exact 5-zone non-pawn placement count (`033` Theorem 3.1) summed over all valid army pairs $(W, B)$ whose exact required opposing-file count equals $\text{minopp}(W, B) = m$ (note $m \le \min(wp + \text{fixp}, bp + \text{fixp})$ is necessary whenever $O(x) \ge m$, since every opposing file requires at least one White and one Black pawn). Define the prefix-sum table:
$$V^{\text{D1}}[O][wp][bp][z] := \sum_{m = 0}^{O} V^{\text{ur}}[m][wp][bp][z] \qquad (0 \le O \le \min(8, wp + \text{fixp}, bp + \text{fixp})).$$
Let $N_{\text{D1}}(O, wp, bp, p_1, p_2, p_3, p_4)$ be the exact number of distinct 8-file pawn placements having exact opposing-file count $O(P) = O$, unfixed pawn counts $(wp, bp)$, and zone pawn counts $(p_1, p_2, p_3, p_4)$. Then:
$$\sum_{O, wp, bp, p_1..p_4} N_{\text{D1}}(O, wp, bp, p_1..p_4) \cdot V^{\text{D1}}[O][wp][bp][z_0 - p]$$
counts every distinct valid board $x$ (having unique pawn layout $P$, unique $O(P)$, unique army $(W, B)$, unique $\text{minopp}(W, B)$) **exactly once** if $O(P) \ge \text{minopp}(W, B)$, and **zero times** otherwise.

*Proof.* Each distinct pawn board $P$ contributes $1$ to $N_{\text{D1}}(O(P), \dots)$ and $0$ to all $O \ne O(P)$. Each distinct valid non-pawn placement of army $(W, B)$ contributes $1$ to $V^{\text{ur}}[\text{minopp}(W, B)]$, hence $1$ to $V^{\text{D1}}[O(P)]$ iff $\text{minopp}(W, B) \le O(P)$, and $0$ otherwise. Because distinct `(subcase, ep_branch, s_k, pawn_layout, army_placement)` tuples yield distinct 4-field FENs, every $x \in R_0^{\text{WTM}}$ (resp. $R_{\text{BC}}^{\text{WTM}}$, $R_{0A}^{\text{WTM}}$) is counted with multiplicity identically $1$. $\square$

### 3.3 Exact All-8-Ray Inclusion-Exclusion & Combined-Ray Contraction $W_{k_o, k_d}$ (`Theorem 3.3`, `PROVEN`)
Fix `case 000` ($\text{wc} = -, \text{bc} = -, \text{ep} = -$) and any Black king square $s_k \in \{0..63\}$. Let $U$ be either $R_0^{\text{WTM}}(000, s_k)$ or $R_{0A}^{\text{WTM}}(000, s_k)$ (or the Mode-A failure subset $U_{\text{fail}}(c) \subseteq R_0^{\text{WTM}}(000, s_k)$ for fixed total captures $c \in \{1..5\}$). For each ray $r \in \{0..7\}$, let $E_r \subseteq U$ be the event that ray $r$ delivers a distant ($d \ge 2$) White slider check to $s_k$.

1. **Exact Inclusion-Exclusion (ZERO Bonferroni overshoot):** For every $x \in U$,
   $$\mathbf{1}[K_{\text{far}}(x) = 0] = \prod_{r=0}^{7} (1 - \mathbf{1}_{x \in E_r}) = \sum_{A \subseteq \{0..7\}} (-1)^{|A|} \prod_{r \in A} \mathbf{1}_{x \in E_r}.$$
   Summing over all $x \in U$ gives the **exact** equality:
   $$\bigl|\{x \in U : K_{\text{far}}(x) = 0\}\bigr| = \sum_{k=0}^{8} (-1)^k S_k(U), \qquad S_k(U) := \sum_{\substack{A \subseteq \{0..7\} \\ |A| = k}} \left|\bigcap_{r \in A} E_r\right|.$$
2. **Pairwise-Disjoint Ray-Distance Partition:** By `033` Lemmas 4.1–4.2 (`PROVEN`), on `case 000` (zero fixed castling/EP pieces), $E_r = \bigsqcup_{d=2}^{L_r(s_k)} (E_{r,d}^{(Q)} \sqcup E_{r,d}^{(T_r)})$ (where $T_r = R$ for $r \le 3$ and $T_r = B_c$ for $r \ge 4$), and distinct rays $r \ne s$ have pairwise-disjoint square sets avoiding $s_k$ and $Z_3(s_k)$. Hence for any subset $A = A_o \sqcup A_d$ ($|A_o| = k_o \le 4$ orthogonal, $|A_d| = k_d \le 4$ diagonal) and any choice of checking distances $\{d_r \in \{2..L_r\} : r \in A\}$ with union mask $M = \bigsqcup_{r \in A} \{s_k + j\vec{v}_r : 1 \le j \le d_r\}$:
   - Choosing independently on each active orthogonal ray whether its endpoint holds `'Q'` or `'R'` ($a$ queens, $k_o - a$ rooks: $\binom{k_o}{a}$ disjoint assignments) and on each active diagonal ray whether its endpoint holds `'Q'` or `'B_c'` ($b$ queens, $k_d - b$ colour-$c$ bishops: $\binom{k_d}{b}$ disjoint assignments) gives exact total unfixed army decrements $(\Delta q, \Delta r, \Delta b_c) = (a + b,\; k_o - a,\; k_d - b)$ with identical fixed mask $M$ and identical free zone counts $(z_1', z_2', z_3', z_4', z_5')$.
   - By `033` Theorem 4.3 (indistinguishable fixed-slider bijection: placing $\Delta q$ identical queens onto $\Delta q$ distinguished fixed endpoints outside $Z_1 \cup Z_2 \cup Z_3$ leaves $\binom{|A|-\Delta q}{q - \Delta q}$ ways for the remaining $q - \Delta q$ queens, with zero extra factorial factor for identical sliders, and identically for `R` and `B_c`), summing over all $(a, b)$ gives the exact combined-ray placement table:
     $$W_{k_o, k_d}^{(n_f)} = \sum_{a=0}^{k_o} \sum_{b=0}^{k_d} \binom{k_o}{a}\binom{k_d}{b} \, V_5^{(\Delta q = a+b,\; \Delta r = k_o - a,\; \Delta b_c = k_d - b,\; n_f)},$$
     where $n_f = 1 + |M| = 1 + \sum_{r \in A} d_r$, $z_1' \le 4 - k_o$, and $z_2' \le 4 - k_d$.
3. **Exactness of `RANKS_2_7` Trie & Aggregate-First Contraction:** Because pawns occupy only ranks $2..7$, two ray-distance tuples having the same rank-2..7 mask $M \cap \text{Ranks}_{2..7}$ induce the **identical** 8-file pawn DP. By linearity of the inner product, summing shifted pawn DP counts across all leaves/squares sharing the same $(k_o, k_d, n_f)$ before dotting against $W_{k_o, k_d}^{(n_f)}$ yields the exact same integer $S_k(U)$. $\square$

### 3.4 Untruncated Mode A Exact Subtraction & Universal $c \le 5$ Bound (`Lemma 3.4`, `PROVEN`)
1. **Universal bound $\text{minK}(\rho_0, \dots, \rho_7) \le 6$:** Partitioning $\{0..7\} = [0, 2] \sqcup [3, 5] \sqcup [6, 7]$ uses two length-3 intervals (unconditional cost $3 - 1 = 2$ each) and one length-2 interval (unconditional cost $2$), totaling $2 + 2 + 2 = 6$. Therefore NO 8-file role vector ever has $\text{minK} > 6$, and for every $c \ge 6$, $\text{minK} \le 6 \le c$ holds automatically (zero Mode A failures).
2. **Exact lower bound $\text{minopp} \ge \max(0, 8 - 2c)$ across ALL 32 subcases:** For any subcase $(\text{wc}, \text{bc}, \text{fixp})$ with $\text{fixwr} \in \{0,1,2\}$, $\text{fixbr} \in \{0,1,2\}$, $\text{fixp} \in \{0,1\}$:
   $$W' = \max(w_Q-1,0) + \max(w_R-2,0) + \max(w_{LB}-1,0) + \max(w_{DB}-1,0) + \max(w_N-2,0) \ge (w_{\text{Tot}} - 1 - w_P) - 7 = 8 - w_M - w_P,$$
   and symmetrically $B' \ge 8 - b_M - b_P$. Substituting into $\text{minopp} = \max(0, (w_P + W') + (b_P + B') - 8 - c)$ with $c = w_M + b_M$ yields:
   $$\text{minopp} \ge \max(0, 8 - 2c).$$
   In particular, for $c = 0$, $O(x) \ge \text{minopp} = 8$ forces all 8 files to contain `'P'` below `'p'` with $w_P = b_P = 8$, hence $\text{col}(f) = \text{"WB"}$ on every file $f \in \{0..7\}$ and $\text{minK} = 0$ (zero failures).
3. **Exact Disjoint Subtraction:** Since $R_0^{\text{WTM}} = R_{0A}^{\text{WTM}} \sqcup \bigsqcup_{c=1}^{5} U_{\text{fail}}(c)$ and membership in $U_{\text{fail}}(c)$ depends only on pawns and total captures $c$ (never on ray sliders),
   $$|R_{0A}^{\text{WTM}}| = |R_0^{\text{WTM}}| - \sum_{c=1}^{5} |U_{\text{fail}}(c)|, \qquad |R_2^{\text{WTM}}(000)| = |R_1^{\text{WTM}}(000)| - \sum_{c=1}^{5} \sum_{k=0}^{8} (-1)^k S_k\bigl(U_{\text{fail}}(c; 000)\bigr).$$
4. **Minimized Layered Binary DFAs & L-R Reversal Invariance:** Because every Mode A rule is symmetric under reversing $[L, R] \mapsto [7 - R, 7 - L]$, sweeping files right-to-left ($f = 7, \dots, 0$) computes the identical $\text{minK}$ predicate. Backward Myhill-Nerode minimization of the exact online automaton $(c_0, c_1, m_2, \text{pr})$ produces exact minimal binary DFAs for $c \in \{1..5\}$ (max layer sizes $8, 19, 28, 19, 8$), verified exhaustively/randomly against naive $O(8^2)$ interval DP, and pruning states with `can_reach_fail == 0` preserves exact failure counts identically. $\square$

### 3.5 Exact Symmetries & Toggle Identities (`PROVEN`)
1. **Left-right reflection $\mu(f, r) = (7 - f, r)$:**
   - On `case 000`, $\mu$ swaps square colours globally (preserving relative colour $\text{light}(s) = \text{light}(s_k)$), reverses file order (preserving $O(x)$ and $\text{minK}(x)$), and maps all 5 local zones and all 8 compass rays bijectively from $s_k$ to $\mu(s_k)$. Thus all 32 left-half squares $f_k \in \{0..3\}$ match their mirrors $7 - f_k \in \{4..7\}$ identically (spot-checked directly without mirroring on `h1 == a1` and `e4 == d4`).
   - On `(-, -, EP)`, $\mu$ maps the union of Branches `L` and `R` for $b_f \in \{0..3\}$ bijectively onto `L` $\sqcup$ `R` for $7 - b_f \in \{4..7\}$ (and on all castling slices, NO L-R symmetry is assumed).
2. **Toggle Identities:** Switching `--urpositions` replaces the D1 file generator and prefix-summed $V^{\text{D1}}$ by Tromp's `EpOpt` pair generator (`head` e7882b7 tables) and un-summed $V^{\text{ur}}[m]$, reproducing C16 (`--mode bc`), `033` Task 1 (`--mode local`), and `033` Task 2 (`--mode exact_ntm --scope case000` orders $S_0, S_1, S_2$) identically. $\square$

---

## 4. Exact Integer Arithmetic & Overflow Safety (`PROVEN`)

Zero floating-point arithmetic is used in any exact count. Non-removable `HARD_CHECK` runtime assertions guard every operation:
1. **`uint64_t` Pawn DP (`< 2^{59}`):** Total distinct pawn layouts across 8 files with $w_P, b_P \le 8$ is $\le \sum_{w,b \le 8} \binom{48}{w}\binom{48-w}{b} < 2.9 \times 10^{16} < 2^{55} \ll 2^{64}$ (even in `--urpositions` mode, $< 5.08 \times 10^{17} < 2^{59} < 2^{64}$).
2. **`__uint128_t` Aggregated Pawn Histograms & `QrnKernel` (`< 2^{86} \ll 2^{128}`):** Summing pawn DP states across all 32 squares and all $\le 15{,}552$ ray tuples gives $< 32 \times 15{,}552 \times 2^{55} < 2^{74} \ll 2^{128}$; `QrnKernel` entries are $< 36 \times 2^{84} < 2^{90} \ll 2^{128}$.
3. **`u256` Exact Placement Tables & Grand Totals (`< 2^{160} \ll 2^{256}`):** Every partial sum $S_k$ is bounded by $\binom{8}{k} \cdot 5.28 \times 10^{45} \le 70 \times 5.28 \times 10^{45} < 3.7 \times 10^{47} < 2^{159} \ll 2^{256}$, providing $> 97$ bits of headroom. Every carry, borrow, `mul_u64`, `add_mul_u64`, and `add_mul_u128` enforces `HARD_CHECK`. $\square$
