# Formal Soundness Proof: Exact All-18 Bonferroni-2 (`A2`) and 7-Role Pawn-Column Chain DFA (`Mode B`) Upper Bounds on Legal Chess Positions

**Experiment:** `experiments/036-further-exclusions/` (Task 5b, Phase 1)  
**Scope:** Rigorous mathematical proofs of soundness, exactness, symmetry, and arithmetic overflow safety for:
1. **Module 1 (`A2`):** Extending Experiment 033's exact order-2 Bonferroni distant-ray slider check exclusion from `case 000` to **all remaining 17 aggregated Tromp WTM castling/EP cases (`31` subcases: `15` `noEP` castling + `16` `EP`)**, for both `head` (`CountChess.hs` e7882b7, proven bound) and `cpr` (Monte Carlo / control variate).
2. **Module 2 (`Mode B`):** Exact 7-role 8-file Pawn-Column Chain DFA exclusion on `case 000` for all missing-man budgets $w_{\text{Miss}} + b_{\text{Miss}} \le 4$ (`14` non-trivial $(w_M, b_M)$ pairs; $(0,0)$ has zero failures), combined with order-2 Bonferroni distant-ray exclusion via exact subtraction $B_2(\mathcal{U}'_{000}) = B_2(\mathcal{U}_{000}) - B_2(\mathcal{U}_{\text{fail}})$.

Every claim carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`). Exact computed 45-digit integer totals and V-P cross-checks are recorded in `README.md` alongside saved raw logs.

---

## 1. Preliminaries, Definitions, and Link to Experiments 019, 029, and 033 (`PROVEN`)

### 1.1 Legal Positions (`DECISIONS.md` D1) and `flip` Embedding
Let $L = L_{\text{WTM}} \sqcup L_{\text{BTM}}$ denote the set of all D1-legal chess positions reachable by a finite legal FIDE game $G = (S_0 = P_0 \xrightarrow{m_1} \dots \xrightarrow{m_T} P_T = P)$ ($T \ge 0$) from the standard starting position $S_0$, retaining:
- board occupancy on $\{0..7\} \times \{1..8\}$ (file $f \in \{0..7\}$ for `a..h`, rank $r \in \{1..8\}$; square $(f, r)$ is **light** iff $(f + r) \equiv 0 \pmod 2$),
- side to move $\text{stm} \in \{w, b\}$,
- historical castling rights $\text{castle} = (\text{wc}, \text{bc}) \in \{-, K, Q, KQ\} \times \{-, k, q, kq\}$,
- strictly legal en passant target $\text{ep}$ (`fixp` $\in \{0, 1\}$; rank 6 for WTM, rank 3 for BTM, present iff $m_T$ was an enemy double pawn push across `ep` and a strictly legal EP capture onto `ep` exists).

Let $\text{flip}$ be the colour-swap vertical reflection $(f, r) \mapsto (f, 9 - r)$ with case swap, `w <-> b`, `(K, Q) <-> (k, q)`, and rank-3 $\leftrightarrow$ rank-6 EP reflection. By `experiments/033-local-bonf2-bound/soundness_proof.md` Lemma 1.1 (`PROVEN`), $\text{flip}$ is an involution (hence injective on 4-field FENs) mapping $L_{\text{BTM}}$ injectively into WTM 4-field FENs that satisfy C19's bishop-colour urposition conditions (F), (G), (O) (with `head` e7882b7 EP tables) AND have Black's king (the non-mover king) non-adjacent to White's king and unattacked by every White unit (both locally and along all 8 distant compass rays). Crucially, the doubling inequality
$$|L| = |L_{\text{WTM}}| + |L_{\text{BTM}}| \le B_{\text{WTM}} + B_{\text{WTM}} = 2\,B_{\text{WTM}}$$
requires **only** injectivity of $\text{flip}$ and that every $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ receives Bonferroni weight $\ge 1$ (while every illegal WTM urposition receives weight $\ge 0$); it never assumes $|L_{\text{WTM}}| = |L_{\text{BTM}}|$.

### 1.2 Baseline 5-Zone Local Urposition Space $\mathcal{U}_{\text{local}}^{\text{WTM}}$ (`033`)
Let $\mathcal{U}_{\text{local}}^{\text{WTM}}$ (`head` e7882b7) be the finite set of WTM urpositions $u = (x, \text{epPair}, \mathcal{O})$ constructed in `033/soundness_proof.md` §§1.3–3.3:
- partitioned across the 32 `(wc, bc, fixp)` subcases (aggregating into Tromp's 18 WTM cases by $(\text{fixwr}, \text{fixbr}, \text{fixp}) \in \{0,1,2\}^2 \times \{0,1\}$), all valid EP file pairs $(w_f, b_f)$ when $\text{fixp}=1$, and all valid Black king squares $s_k$,
- excluding adjacent kings, White pawn checks (`no_wpawn_mask`), White knight checks ($Z_3$), adjacent White `Q/R` checks ($Z_1$), adjacent White `Q/B` checks ($Z_2$), and all fixed-White-piece local attacks (`Ke1`, `Rh1`, `Ra1`, fixed EP White pawn on $(w_f, 5)$).

Partition $\mathcal{U}_{\text{local}}^{\text{WTM}} = \mathcal{U}_{000} \sqcup \mathcal{U}_{17}$, where $\mathcal{U}_{000}$ is the no-castling/no-EP slice (`- - noEP`) and $\mathcal{U}_{17}$ is the disjoint union of the remaining 31 castling/EP subcases (17 aggregated Tromp cases). By C19 and `033` Theorem 3.1 (`PROVEN`), every $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ has local urposition multiplicity $m_{\text{local}}(x) = |\{u \in \mathcal{U}_{\text{local}}^{\text{WTM}} : \pi(u) = x\}| \ge 1$.

---

## 2. Module 1 (`A2`): Exact Bonferroni-2 Distant-Ray Exclusion Across All 32 Subcases (`PROVEN`)

### 2.1 Disjoint Distant-Ray Events in the Presence of Fixed Castling and EP Squares
Fix any subcase $(\text{wc}, \text{bc}, \text{fixp})$, EP pair $(w_f, b_f)$ (if $\text{fixp} = 1$), and valid Black king square $s_k = (f_k, r_k)$. Let the 8 compass rays radiating from $s_k$ be indexed $r \in \{0..7\}$:
- orthogonal rays $r \in \{0..3\}$ with steps $(\Delta f, \Delta r) \in \{(1,0), (-1,0), (0,1), (0,-1)\}$,
- diagonal rays $r \in \{4..7\}$ with steps $(\Delta f, \Delta r) \in \{(1,1), (1,-1), (-1,1), (-1,-1)\}$.

For any urposition $u \in \mathcal{U}_{\text{local}}^{\text{WTM}}(\text{wc}, \text{bc}, \text{fixp}, w_f, b_f, s_k)$, let $E_r$ denote the event that Black's king $s_k$ is attacked along ray $r$ by a White slider (`Q`, `R` if $r < 4$, or `B` if $r \ge 4$) at Chebyshev distance $d \ge 2$ with all $d - 1$ strictly interior squares $s_k + j(\Delta f_r, \Delta r_r)$ ($1 \le j \le d - 1$) empty.

Define the fixed board subsets determined by $(\text{wc}, \text{bc}, \text{fixp}, w_f, b_f)$:
- $P_{\text{fix}}$ (fixed occupied squares): `{e1}` if $\text{wc} \ne -$; `{h1}` if $K \in \text{wc}$; `{a1}` if $Q \in \text{wc}$; `{e8}` if $\text{bc} \ne -$; `{h8}` if $k \in \text{bc}$; `{a8}` if $q \in \text{bc}$; `{(wf, 5), (bf, 5)}` if $\text{fixp} = 1$.
- $R_{\text{fix}}^W \subseteq P_{\text{fix}}$ (fixed White castling rooks): `{h1}` if $K \in \text{wc}$, `{a1}` if $Q \in \text{wc}$.
- $E_{\text{fix}}$ (fixed empty squares): `{(bf, 6), (bf, 7)}` if $\text{fixp} = 1$, else $\emptyset$.

**Lemma 2.1 (Exact Ray-Event Decomposition Under Castling and EP Constraints, `PROVEN`).**  
Walk outward along ray $r$ for $d = 1, 2, \dots$ while $s_d = s_k + d(\Delta f_r, \Delta r_r)$ stays on the $8 \times 8$ board, maintaining $\text{path}_d = \{s_1, \dots, s_d\}$:
1. If $s_d \in P_{\text{fix}}$:
   - No urposition can have $s_d$ empty, so **no** distant slider check along ray $r$ can originate at any distance $d' > d$. The walk terminates immediately.
   - If $d \ge 2$, $r \in \{0..3\}$ (orthogonal), and $s_d \in R_{\text{fix}}^W$: then $s_d$ holds a fixed White rook `R`, which checks $s_k$ along ray $r$ **iff** all $d - 1$ interior squares $s_1, \dots, s_{d-1}$ are empty. Emit the unique event $E_{r, d, \text{fixR}}$ (`checker_type = 3`, mask $\text{path}_d$, army decrement $(\Delta q, \Delta r, \Delta b_c) = (0, 0, 0)$).
   - Otherwise (fixed `Ke1`, fixed Black `k`/`r`, fixed EP pawn `P`/`p`, or fixed `R` on a diagonal ray $r \ge 4$, or $d = 1$ already excluded in `local`), $s_d$ never gives a distant slider check along ray $r$; emit nothing and terminate.
2. If $s_d \in E_{\text{fix}}$:
   - Every urposition has $s_d$ empty, so $s_d$ neither holds a checking slider nor blocks the ray. Emit nothing and continue to $d + 1$.
3. Otherwise ($s_d \notin P_{\text{fix}} \cup E_{\text{fix}}$):
   - If $d = 1$, continue (adjacent checks are already forbidden in $\mathcal{U}_{\text{local}}^{\text{WTM}}$).
   - If $d \ge 2$: a distant unfixed checker at $s_d$ with empty interior $s_1, \dots, s_{d-1}$ is either a White Queen (`checker_type = 0`, decrement $(1, 0, 0)$), or a White Rook if $r < 4$ (`checker_type = 1`, decrement $(0, 1, 0)$), or a White same-colour Bishop `B_c` if $r \ge 4$ (`checker_type = 2`, decrement $(0, 0, 1)$, since every diagonal square from $s_k$ shares square colour $c_k = \text{light}(s_k)$!). Emit both disjoint events for $(r, d)$.

Then $E_r = \bigsqcup_{(d, \tau) \text{ emitted on ray } r} E_{r, d, \tau}$ is a **pairwise-disjoint partition** of $E_r$, and for every pair of distinct rays $r \ne s$, $\text{path}_{d_1}^{(r)} \cap \text{path}_{d_2}^{(s)} = \emptyset$.

*Proof.* Along ray $r$, any checking slider must be the **first** non-empty square encountered from $s_k$, so its distance $d$ and piece type $\tau \in \{Q, R, B_c, \text{fixR}\}$ are uniquely determined, making $\{E_{r, d, \tau}\}$ pairwise disjoint. Because $P_{\text{fix}}$ is always occupied and $E_{\text{fix}}$ is always empty in every urposition of the subcase, stopping at $P_{\text{fix}}$ (emitting `fixR` iff orthogonal $d \ge 2$ and $s_d \in R_{\text{fix}}^W$) and passing through $E_{\text{fix}}$ without emitting an event at $s_d$ is exact. Distinct rays from $s_k$ intersect only at $s_k$, which is not in $\text{path}_d$ ($d \ge 1$), so ray masks of distinct rays are always disjoint. $\square$

### 2.2 Exact Counting of $|E_{r, d, \tau}|$ and $|E_{r, d_1, \tau_1} \cap E_{s, d_2, \tau_2}|$ (`PROVEN`)
For any single ray event $E_{r, d, \tau}$ (or pair of distinct-ray events $E_{r, d_1, \tau_1} \cap E_{s, d_2, \tau_2}$) with union mask $M$:
1. **Updated `fixed_mask` and `n_fixed`:** Set $\text{fixed\_mask}' = \text{fixed\_mask} \cup M$ and $n'_{\text{fixed}} = |\text{fixed\_mask}'| = \text{popcount}(\text{fixed\_mask}')$. Note that:
   - Any fixed-empty EP square $(b_f, 6)$ or $(b_f, 7)$ crossed by $M$ was **already** in `fixed_mask`, so $|\text{fixed\_mask}'|$ does **not** double-count it.
   - Any fixed castling rook `h1`/`a1` terminating a `fixR` event was **already** in `fixed_mask`, so $|\text{fixed\_mask}'|$ adds only the $d - 1$ new empty interior squares (minus any fixed-empty EP squares among them).
   - Every newly fixed square in $M \setminus \text{fixed\_mask}$ is unavailable to all unfixed pawns and all remaining unfixed pieces (it is either required empty or occupied by a fixed unfixed-pool checking slider), while still permitted to serve as a Tromp opposing-pair sandwich square (neither empty squares nor pieces are pawns; `033` Lemma 2.1).
2. **Army Decrements and Exact Factorial Adjustment:** Let $(\Delta q, \Delta r, \Delta b_c)$ be the counts of unfixed-pool White `Q`, `R`, `B_c` fixed by the event(s) (with `fixR` contributing $(0, 0, 0)$ because castling rooks are already excluded from the unfixed rook pool `ur = 2 - fixwr`). By `033` Theorem 4.2 (`PROVEN`), conditioning on placing $\Delta q$ White Queens, $\Delta r$ White Rooks, and $\Delta b_c$ White same-colour Bishops on fixed distinct squares outside $Z_1, Z_2, Z_3$ multiplies the unfixed placement formula by the exact identity
   - total army counts $(q, r, bc)$ remain unchanged in promotions $W'$, total captures $c$, guard conditions (F), (G), and `minopp`,
   - remaining unfixed counts become $q_W = q - \Delta q$, $r_W = r - \Delta r$, $b_{Wc} = bc - \Delta b_c$, and $S_W = k_W + q_W + r_W + n_W$,
   - this handles both distinct-slider pairs (e.g. `Q + R`, `Q + fixR`, `R + fixR`, `B_c + fixR`) and identical-slider pairs (`Q + Q`, `R + R`, `B_c + B_c`, `fixR + fixR`) with **zero** extra factorial factor because the two ray endpoints are distinguishable fixed squares (replacing $F!/(q!\cdots)$ by $(F - |M|)! / ((q-\Delta q)!\cdots)$ directly matches fixing one checker on square $s^{(r)}_{d_1}$ and one on $s^{(s)}_{d_2}$).
3. **Bonferroni-2 Weight Inequality:** For any urposition $u$ attacked along $K = K_{\text{far}}(u) \in \{0..8\}$ distinct distant rays,
   $$f(K) := 1 - K + \binom{K}{2} = \frac{(K - 1)(K - 2)}{2} \begin{cases} = 1 & K = 0, \\ = 0 & K \in \{1, 2\}, \\ = \binom{K-1}{2} \ge 1 > 0 & K \ge 3. \end{cases}$$
   Hence for every subcase $C$ with local urposition set $\mathcal{U}_C$,
   $$B_2(\mathcal{U}_C) := |\mathcal{U}_C| - S_1(\mathcal{U}_C) + S_2(\mathcal{U}_C) = \sum_{u \in \mathcal{U}_C} f(K_{\text{far}}(u)) \ge |\{u \in \mathcal{U}_C : K_{\text{far}}(u) = 0\}|.$$

### 2.3 Exact Left–Right Mirror Symmetry on `(-, -, EP)` (`PROVEN`)
**Lemma 2.2 (`(-, -, EP)` L-R Mirror Bijection, `PROVEN`).**  
On the no-castling EP subcase `(-, -, EP)`, the horizontal board reflection $\mu(f, r) = (7 - f, r)$ induces a 1-to-1 measure-preserving bijection between the 7 EP pairs with $b_f \in \{0, 1, 2, 3\}$ and the 7 EP pairs with $b_f \in \{4, 5, 6, 7\}$, preserving $|\mathcal{U}|$, $S_1$, and $S_2$ identically for both `head` and `cpr` EP tables.

*Proof.* Under $\mu(f, r) = (7 - f, r)$:
1. $(w_f, b_f)$ with $|w_f - b_f| = 1$ and $b_f \in \{0..3\}$ bijects to $(7 - w_f, 7 - b_f)$ with $7 - b_f \in \{4..7\}$, preserving the `epWxBw` and `epWxBb` tables (which depend only on ranks $2..7$ within $w_f$ and $b_f$).
2. $s_k = (f_k, r_k)$ maps to $s'_k = (7 - f_k, r_k)$, mapping $A_{\text{orth}}, A_{\text{diag}}, A_{\text{knight}}, A_{\text{diag}}^{\text{south}}$ and all 8 compass rays bijectively onto the corresponding sets for $s'_k$.
3. Because $7 - f + r \equiv 1 - (f + r) \pmod 2$, $\mu$ reverses square colour on **every** square, including $s_k$ itself! Therefore the relative colour predicate $\text{light}(s) = \text{light}(s_k)$ is **invariant** under $\mu$: zone $Z_4$ maps onto zone $Z'_4$ and zone $Z_5$ maps onto zone $Z'_5$, while $Z_1, Z_2, Z_3$ map onto $Z'_1, Z'_2, Z'_3$.
4. Because `wc = -` and `bc = -` have no asymmetric castling squares (`e1`, `a1`, `h1`, `e8`, `a8`, `h8`), $\mu$ is an exact automorphism of `(-, -, EP)`. (When $\text{wc} \ne -$ or $\text{bc} \ne -$, `e1`/`e8` lies on file 4 $\ne 7 - 4 = 3$, so L-R symmetry is **not** assumed and all 14 EP pairs and all valid $s_k$ are summed directly.) $\square$

---

## 3. Module 2 (`Mode B`): Exact 7-Role 8-File Pawn-Column Chain DFA on `case 000` (`PROVEN`)

### 3.1 Missing-Man Capture Budgets and Pawn-Column Evolution
Let $P$ be any D1-legal position reached by a legal game $G = (P_0, \dots, P_T = P)$. By `experiments/029-sound-prefilters/proofs.md` Lemma 0.2 (`PROVEN`):
- $w_{\text{Miss}}(P) := 16 - w_{\text{Tot}}(P)$ is the **exact** number of White men captured by Black during $G$;
- $b_{\text{Miss}}(P) := 16 - b_{\text{Tot}}(P)$ is the **exact** number of Black men captured by White during $G$;
- $\text{caps}(P) := w_{\text{Miss}}(P) + b_{\text{Miss}}(P) = 32 - w_{\text{Tot}}(P) - b_{\text{Tot}}(P)$ is the exact total number of captures in $G$.

For each file $f \in \{0..7\}$ and ply $t \in \{0..T\}$, let $\text{col}_t(f) \in \{\text{W}, \text{B}\}^*$ be the ordered string of pawns on file $f$ in $P_t$, read from rank 2 up to rank 7. Initially $\text{col}_0(f) = \text{"WB"}$ for every $f \in \{0..7\}$.

As proved in `029/proofs.md` §3 (`PROVEN`), every ply in $G$ transforms $(\text{col}(0), \dots, \text{col}(7))$ via one of six operations:
1. **Quiet non-promoting move** (piece move or pawn single/double push): leaves all 8 column strings unchanged (pawns cannot jump over pawns on the same file).
2. **Forward promotion** (`wP` from rank 7 to 8, or `bP` from rank 2 to 1): removes a `'W'` from the **top** (end) of $\text{col}(f)$, or removes a `'B'` from the **bottom** (start) of $\text{col}(f)$.
3. **Pawn takes pawn** (`wP` on $f_s$ captures `bP` on $f_t = f_s \pm 1$, **including en passant**, since the EP destination square is empty and lies immediately adjacent to the captured pawn's square with no intervening pawn): removes one `'W'` from $\text{col}(f_s)$ and replaces one `'B'` in $\text{col}(f_t)$ by `'W'`, consuming $1$ from $b_{\text{Miss}}$. Symmetrically for Black ($1$ from $w_{\text{Miss}}$).
4. **Pawn takes non-pawn piece (non-promoting)**: removes one `'W'` from $\text{col}(f_s)$ and inserts `'W'` into $\text{col}(f_t)$ ($f_t = f_s \pm 1$) at some position, consuming $1$ from $b_{\text{Miss}}$. Symmetrically for Black ($1$ from $w_{\text{Miss}}$).
5. **Capture-promotion** (`wP` on $(f_s, 7)$ captures Black piece on $(f_t, 8)$, $f_t = f_s \pm 1$): requires `'W'` to be the **top** element of $\text{col}(f_s)$, removes it from $\text{col}(f_s)$, leaves $\text{col}(f_t)$ unchanged, and consumes $1$ from $b_{\text{Miss}}$. Symmetrically for Black ($1$ from $w_{\text{Miss}}$).
6. **Piece takes pawn**: removes one `'W'` (consuming $1$ from $w_{\text{Miss}}$) or one `'B'` (consuming $1$ from $b_{\text{Miss}}$) from $\text{col}(f)$.

Form the undirected pawn-capture multigraph $H(G)$ on vertices $\{0..7\}$ by adding one edge $\{f_s, f_t\}$ for every capture of type 3, 4, or 5, and one self-loop at $f$ for every capture of type 6. By `029/proofs.md` Theorem 3.1 (`PROVEN`):
- Since every edge connects adjacent integers $f, f+1$, the connected components of $H(G)$ partition $\{0..7\}$ into **contiguous intervals** $I_1 \sqcup \dots \sqcup I_m = \{0..7\}$;
- Letting $(w_j, b_j)$ be the numbers of White-loss and Black-loss captures in $H(G)$ inside component $I_j$:
  $$\sum_{j=1}^m w_j \le w_{\text{Miss}}(P), \qquad \sum_{j=1}^m b_j \le b_{\text{Miss}}(P), \qquad w_j + b_j \ge |I_j| - 1;$$
- **Zero pawns cross between distinct components** during the entire game $G$, so the final columns $\{\text{col}_T(f) : f \in I_j\}$ are produced from $\text{col}_0(f) = \text{"WB"}$ ($f \in I_j$) purely by the $(w_j, b_j)$ captures inside $I_j$ interleaved with forward promotions inside $I_j$.

### 3.2 Definition of the 7-Role Classification and Soundness of Mode B (`PROVEN`)
Classify each file's final column string $s = \text{col}_T(f) \in \{\text{W}, \text{B}\}^*$ into one of **7 role classes**, represented by a 5-bit mask $\rho(s) \in \{30, 25, 10, 20, 8, 16, 0\}$:

| Role Index | Column Strings $s$ | 5-Bit Mask $\rho(s)$ | Active Bits |
|---:|---|---:|---|
| `0` | `""` | `30` (`0b11110`) | bits `1, 2, 3, 4` |
| `1` | `"WB"` | `25` (`0b11001`) | bits `0, 3, 4` |
| `2` | `"W"` | `10` (`0b01010`) | bits `1, 3` |
| `3` | `"B"` | `20` (`0b10100`) | bits `2, 4` |
| `4` | `"WW"`, `"WWB"`, `"WBW"` | `8` (`0b01000`) | bit `3` |
| `5` | `"BB"`, `"WBB"`, `"BWB"` | `16` (`0b10000`) | bit `4` |
| `6` | All other strings (`"BW"`, length $\ge 4$, `"WWW"`, `"WBBW"`, etc.) | `0` (`0b00000`) | none |

Define the **Mode B feasibility predicate** $\text{ModeB\_ok}(\rho_0, \dots, \rho_7; w_M, b_M)$ to be **true** iff $\{0..7\}$ can be partitioned into contiguous intervals $I_1 \sqcup \dots \sqcup I_m$ with integer budgets $(w_j, b_j) \ge (0, 0)$ satisfying $\sum_j w_j \le w_M$, $\sum_j b_j \le b_M$, and for every interval $I = [L, R]$ of length $\ell = R - L + 1$, at least one of the following rules holds:
- **(R1.0)** $\ell = 1$, $(w_u, b_u) = (0, 0)$: bit 0 of $\rho_L$ is set ($s_L = \text{"WB"}$).
- **(R1.b)** $\ell = 1$, $(w_u, b_u) = (0, 1)$: bit 1 of $\rho_L$ is set ($s_L \in \{\text{""}, \text{"W"}\}$).
- **(R1.w)** $\ell = 1$, $(w_u, b_u) = (1, 0)$: bit 2 of $\rho_L$ is set ($s_L \in \{\text{""}, \text{"B"}\}$).
- **(R2.b)** $\ell = 2$, $(w_u, b_u) = (0, 1)$: $(\text{bit 2 of }\rho_L \land \text{bit 3 of }\rho_{L+1}) \lor (\text{bit 2 of }\rho_{L+1} \land \text{bit 3 of }\rho_L)$.
- **(R2.w)** $\ell = 2$, $(w_u, b_u) = (1, 0)$: $(\text{bit 1 of }\rho_L \land \text{bit 4 of }\rho_{L+1}) \lor (\text{bit 1 of }\rho_{L+1} \land \text{bit 4 of }\rho_L)$.
- **(R2.gen)** $\ell = 2$, $w_u + b_u = 2$: always allowed for any $(\rho_L, \rho_{L+1})$.
- **(R3+.gen)** $\ell \ge 3$, $w_u + b_u = \ell - 1$: always allowed for any $(\rho_L, \dots, \rho_R)$.

Define $\text{ModeB\_fail}(P) := \neg\text{ModeB\_ok}(\rho(\text{col}(0)), \dots, \rho(\text{col}(7)); w_{\text{Miss}}(P), b_{\text{Miss}}(P))$.

**Theorem 3.1 (Soundness of Mode B, `PROVEN`).**  
For every D1-legal position $P \in L_{\text{WTM}} \cup L_{\text{BTM}}$, $\text{ModeB\_fail}(P) = \text{false}$.

*Proof.* Let $G$ be a legal game reaching $P$, and let $I_1 \sqcup \dots \sqcup I_m = \{0..7\}$ be the connected components of $H(G)$ with capture budgets $(w_j, b_j)$ ($\sum w_j \le w_{\text{Miss}}$, $\sum b_j \le b_{\text{Miss}}$). We verify that **every** component $I = [L, R]$ of length $\ell$ and capture count $k = w_u + b_u$ satisfies one of rules (R1.0)–(R3+.gen) at cost $(w'_u, b'_u) \le (w_u, b_u)$:
1. **$\ell = 1$ ($I = \{f\}$):** Zero inter-file edges touch $f$, so only type-6 (`Piece x Pawn`) self-loops and forward promotions occur on $f$, starting from $\text{"WB"}$.
   - $k = 0$: neither pawn can pass the other, so zero forward promotions occur and $\text{col}_T(f) = \text{"WB"}$ (bit 0 $\Rightarrow$ **R1.0**).
   - $k = 1, (w_u, b_u) = (0, 1)$: one Black pawn is captured (`"WB" -> "W"`), after which `'W'` may optionally forward-promote (`"W" -> ""`). Thus $\text{col}_T(f) \in \{\text{"W"}, \text{""}\}$ (bit 1 $\Rightarrow$ **R1.b**).
   - $k = 1, (w_u, b_u) = (1, 0)$: symmetrically $\text{col}_T(f) \in \{\text{"B"}, \text{""}\}$ (bit 2 $\Rightarrow$ **R1.w**).
   - $k \ge 2$: since only 2 pawns ever exist on $f$, both pawns must be captured (requiring $w_u \ge 1$ and $b_u \ge 1$), leaving $\text{col}_T(f) = \text{""}$. Since `""` satisfies **R1.b** at cost $(0, 1) \le (w_u, b_u)$ (and **R1.w** at $(1, 0) \le (w_u, b_u)$), $I$ is dominated by **R1.b**!
2. **$\ell = 2$ ($I = \{L, L+1\}$):** By connectivity, $k \ge 1$.
   - $k = 1, (w_u, b_u) = (0, 1)$: the unique capture in $I$ is a White pawn capture (type 3, 4, or 5) from one file $f_s \in \{L, L+1\}$ to the adjacent file $f_t \in \{L, L+1\} \setminus \{f_s\}$. Before this capture, both columns are `"WB"`, so zero forward promotions can occur beforehand.
     - On the **source file** $f_s$: the capture removes `'W'`, leaving `"B"`; subsequent forward promotion of `'B'` can yield `"B"` or `""` — exactly **bit 2**!
     - On the **target file** $f_t$: we exhaust all three legal capture types:
       - Type 3 (`wP x bP`, including en passant): replaces `'B'` in `"WB"` by `'W'` $\to$ `"WW"`. Forward-promoting `'W'` from the top yields closure $\{\text{"WW"}, \text{"W"}, \text{""}\}$.
       - Type 4 (`wP x Piece`, non-promoting): inserts `'W'` into `"WB"` at index 0 (`"WWB"`), index 1 (`"WWB"`), or index 2 (`"WBW"`). For `"WWB"`, the top pawn is `'B'` and the bottom pawn is `'W'`, so zero forward promotions are possible ($\{\text{"WWB"}\}$). For `"WBW"`, only the top `'W'` can forward-promote, leaving `"WB"` where both remaining pawns block each other ($\{\text{"WBW"}, \text{"WB"}\}$).
       - Type 5 (`wP x Piece` capture-promotion): cannot occur from `"WB"` (the Black pawn on $f_s$ blocks `'W'` from reaching rank 7); even if allowed, $f_t$ stays `"WB"`.
       Taking the exact union gives $T_B = \{\text{""}, \text{"W"}, \text{"WB"}, \text{"WW"}, \text{"WWB"}, \text{"WBW"}\}$ — **exact bit 3**! (In particular, `"B"` $\notin T_B$: in every post-capture string `"WW"`, `"WWB"`, `"WBW"`, no Black pawn ever stands alone at the bottom or survives after all White pawns forward-promote.) Hence **R2.b** holds!
   - $k = 1, (w_u, b_u) = (1, 0)$: by exact colour-vertical symmetry, $f_s$ lies in $\{\text{""}, \text{"W"}\}$ (**bit 1**) and $f_t$ lies in $T_W = \{\text{""}, \text{"B"}, \text{"WB"}, \text{"BB"}, \text{"WBB"}, \text{"BWB"}\}$ (**bit 4**, excluding `"W"`). Hence **R2.w** holds!
   - $k \ge 2$: since $w_u + b_u \ge 2$, choose any $(w'_u, b'_u) \le (w_u, b_u)$ with $w'_u + b'_u = 2$; **R2.gen** holds unconditionally!
3. **$\ell \ge 3$:** By connectivity of $H(G)$ on $\ell$ vertices, $w_u + b_u = k \ge \ell - 1$. Choose any $(w'_u, b'_u) \le (w_u, b_u)$ with $w'_u + b'_u = \ell - 1$; **R3+.gen** holds unconditionally!

Therefore $(I_1, \dots, I_m)$ with budgets $(w'_j, b'_j) \le (w_j, b_j)$ witnesses $\text{ModeB\_ok}(\rho_0, \dots, \rho_7; w_{\text{Miss}}, b_{\text{Miss}}) = \text{true}$. $\square$

### 3.3 Exact `flip` Invariance and L–R Reversal Symmetry (`PROVEN`)
**Lemma 3.2 (`flip` Invariance of Mode B, `PROVEN`).**  
For every 4-field FEN $y$, $\text{ModeB\_fail}(\text{flip}(y)) = \text{ModeB\_fail}(y)$. In particular, $\text{ModeB\_fail}(x) = \text{false}$ for every $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$.

*Proof.* Under $x = \text{flip}(y)$ (rank reversal $r \mapsto 9 - r$ and colour swap `W <-> B`), missing men swap: $(w_M(x), b_M(x)) = (b_M(y), w_M(y))$. On each file $f$, reversing and colour-swapping the column string induces the involution `"" <-> ""`, `"WB" <-> "WB"`, `"W" <-> "B"`, `"WW" <-> "BB"`, `"WWB" <-> "WBB"`, `"WBW" <-> "BWB"`, and maps all other strings to role `6`. This swaps bit 1 $\leftrightarrow$ bit 2 and bit 3 $\leftrightarrow$ bit 4 while preserving bit 0, which swaps **(R1.b) $\leftrightarrow$ (R1.w)** and **(R2.b) $\leftrightarrow$ (R2.w)** while preserving **(R1.0)**, **(R2.gen)**, and **(R3+.gen)** under $(w_u, b_u) \leftrightarrow (b_u, w_u)$. Thus $\text{ModeB\_ok}$ is identical on $x$ and $y$. $\square$

**Lemma 3.3 (Left–Right Reversal Invariance & Minimized DFA Exactness, `PROVEN`).**  
Because every rule (R1.0)–(R3+.gen) is symmetric under reflecting intervals $[L, R] \mapsto [7 - R, 7 - L]$ (notably (R2.b) and (R2.w) are symmetric in $(L, L+1)$), $\text{ModeB\_fail}(\rho_0, \dots, \rho_7; w_M, b_M) = \text{ModeB\_fail}(\rho_7, \dots, \rho_0; w_M, b_M)$. Consequently, sweeping files right-to-left ($f = 7, 6, \dots, 0$) computes the exact same predicate.  
For each $(w_M, b_M)$ with $w_M + b_M \le 4$, the forward online automaton tracking $(c_0, c_1, m_2, \text{pr})$ (exact Pareto frontiers $c_0[w_u]$ at step $f$, $c_1[w_u]$ at step $f-1$, open length-$\ge 3$ relaxation frontier $m_2[w_u]$, and previous file role $\text{pr}$) computes $\text{ModeB\_fail}$ identically to the $O(8^2)$ interval DP, and backward Myhill–Nerode layer minimization produces the unique minimal layered binary DFA outputting `0` (pass) or `1` (fail) at layer 8. Pruning transitions to states with `can_reach[1][step][s] == 0` removes only states from which zero completions reach output `1`, preserving exact `FAIL` counts identically. $\square$

### 3.4 Exact Lower Bound $\text{opp} \ge \max(0, 8 - 2(w_M + b_M))$ and Zero Failures on $(0, 0)$ (`PROVEN`)
**Lemma 3.4 (`PROVEN`).**  
On `case 000` ($\text{fixwr} = \text{fixbr} = \text{fixp} = 0$), every urposition in $\mathcal{U}_{000}$ with missing men $(w_M, b_M)$ satisfies
$$\text{minopp} \ge \max\bigl(0,\; 8 - 2(w_M + b_M)\bigr).$$
In particular, when $(w_M, b_M) = (0, 0)$, every urposition in $\mathcal{U}_{000}$ has $\text{opp} = wp = bp = 8$ and $\text{col}(f) = \text{"WB"}$ on all 8 files, hence **zero** Mode B failures.

*Proof.* On `case 000`, $w_{\text{Tot}} = wp + \text{wpcs\_tot} = 16 - w_M$, where White has 1 king and $\text{wpcs\_tot} - 1 = 15 - w_M - wp$ non-king non-pawn pieces. Since White starts with 7 non-king non-pawn pieces (`Q, R, R, B_c, B_o, N, N`), the bishop-colour promotion lower bound satisfies
$$W' = \max(q-1,0) + \max(r-2,0) + \max(b_c-1,0) + \max(b_o-1,0) + \max(n-2,0) \ge (q + r + b_c + b_o + n) - 7 = 8 - w_M - wp.$$
Symmetrically, $B' \ge 8 - b_M - bp$. Substituting into Tromp's opposing-pair formula with $c = w_M + b_M$:
$$\text{minopp} = \max\bigl(0,\; (wp + W') + (bp + B') - 8 - (w_M + b_M)\bigr) \ge \max\bigl(0,\; (8 - w_M) + (8 - b_M) - 8 - w_M - b_M\bigr) = \max\bigl(0,\; 8 - 2(w_M + b_M)\bigr).$$
For $(w_M, b_M) = (0, 0)$, this forces $\text{opp} \ge 8$; since $\text{opp} \le \min(wp, bp) \le 8$, we must have $\text{opp} = wp = bp = 8$, putting exactly one White pawn below one Black pawn (`"WB"`) on each of the 8 files, which passes **(R1.0)** on every file. Thus only the **14** pairs $(w_M, b_M)$ with $1 \le w_M + b_M \le 4$ can ever fail Mode B within $w_M + b_M \le 4$. $\square$

### 3.5 Multiplicity Preservation and Exact Subtraction Identity (`PROVEN`)
Define the restricted `case 000` urposition set:
$$\mathcal{U}'_{000} := \bigl\{u \in \mathcal{U}_{000} : w_M(u) + b_M(u) \ge 5 \;\lor\; \neg\text{ModeB\_fail}(u)\bigr\}, \qquad \mathcal{U}_{\text{fail}} := \mathcal{U}_{000} \setminus \mathcal{U}'_{000}.$$
Note that $\mathcal{U}_{\text{fail}} = \bigsqcup_{1 \le w_M + b_M \le 4} \mathcal{U}_{\text{fail}}(w_M, b_M)$ is a disjoint union over the 14 `(wM, bM)` army slices.

**Theorem 3.2 (Exact Subtraction and Soundness of the Combined Bound, `PROVEN`).**  
1. For every $x \in L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}})$ belonging to `case 000`, every urposition $u \in \mathcal{U}_{000}$ with $\pi(u) = x$ lies in $\mathcal{U}'_{000}$ (because `ModeB_fail` depends only on the board's 8 file pawn strings and missing-man counts $(w_M, b_M)$, never on the choice of Tromp opposing pairs $\mathcal{O}$). Hence $m_{\mathcal{U}'_{000}}(x) = m_{\mathcal{U}_{000}}(x) \ge 1$.
2. Because $E_r$ ($r = 0..7$) is defined purely on each urposition $u$ and $\mathcal{U}_{000} = \mathcal{U}'_{000} \sqcup \mathcal{U}_{\text{fail}}$ is a disjoint partition,
   $$|\mathcal{U}'_{000}| = |\mathcal{U}_{000}| - |\mathcal{U}_{\text{fail}}|, \qquad S_1(\mathcal{U}'_{000}) = S_1(\mathcal{U}_{000}) - S_1(\mathcal{U}_{\text{fail}}), \qquad S_2(\mathcal{U}'_{000}) = S_2(\mathcal{U}_{000}) - S_2(\mathcal{U}_{\text{fail}}),$$
   and therefore
   $$B_2(\mathcal{U}'_{000}) := |\mathcal{U}'_{000}| - S_1(\mathcal{U}'_{000}) + S_2(\mathcal{U}'_{000}) = B_2(\mathcal{U}_{000}) - \Bigl(|\mathcal{U}_{\text{fail}}| - S_1(\mathcal{U}_{\text{fail}}) + S_2(\mathcal{U}_{\text{fail}})\Bigr) = \sum_{u \in \mathcal{U}'_{000}} f\bigl(K_{\text{far}}(u)\bigr).$$
3. Since $f(K) \ge \mathbf{1}_{K=0} \ge 0$ for every $K \in \mathbb{Z}_{\ge 0}$, summing over $\mathcal{U}'_{000}$ and all 31 castling/EP subcases $\mathcal{U}_{17}$ (`head` e7882b7) gives the **exact proven upper bound**:
   $$|L| = |L_{\text{WTM}}| + |L_{\text{BTM}}| \le 2\Bigl(B_2(\mathcal{U}'_{000}) + B_2(\mathcal{U}_{17,\text{head}})\Bigr). \qquad \square$$

*(Remark on `Mode B` L–R king symmetry on `case 000`: By Lemma 3.3 and `033` §3.4, horizontal reflection $f \mapsto 7 - f$ maps `sk = (f_k, r_k)` with $f_k \in \{0..3\}$ bijectively onto `(7 - f_k, r_k)` with $7 - f_k \in \{4..7\}$, preserving $U_{\text{fail}}$, $S_{1,\text{fail}}$, and $S_{2,\text{fail}}$ identically for every $(w_M, b_M)$. Moreover, on untouched rightmost files $7, \dots, 8 - k$, flipping $c_k \in \{0, 1\}$ swaps zone 4 $\leftrightarrow$ zone 5 on every square, mapping every `R_PRE` state $(d, \text{opp}, wp, bp, p_4)$ bijectively to $(d, \text{opp}, wp, bp, wp + bp - p_4)$.)*

---

## 4. Exact Integer Arithmetic and Overflow Safety Certificate (`PROVEN`)

All exact counts in `bounds5b_counter.cpp` use zero floating-point arithmetic, with non-removable `HARD_CHECK` runtime aborts on every overflow/underflow boundary:
1. **`uint64_t` in 8-file Pawn DP (`FAR_DP`, `R_PRE`, `run_pawn_dp_a2_dual`, `eval_subcase_a2`, `modeb_dp_one_step`):** Choosing at most one opposing pair per file and placing $\le 8$ White and $\le 8$ Black pawns among 48 squares yields strictly fewer than $\sum_{w,b \le 8} \binom{48}{w}\binom{48-w}{b} \cdot 2^8 < 2.9 \times 10^{16} < 2^{55} \ll 2^{64}$ configurations per state. Every `FAR_DP`, `R_PRE`, and `A2` convolution enforces `safe_mul_u64`/`safe_add_u64`, and every flushed state in `modeb_dp_one_step` (`mid_buf` and `buf`) enforces `HARD_CHECK(v < (1ULL << 58))` (6 bits below `2^{64}`, with per-term products $< 2^{51} \cdot 120 < 2^{58}$).
2. **`__uint128_t` in `BlackCollapsed::beta` and `QrnKernel::get_H`:** Every Black-army placement weight `beta[RB]` is $< 2^{70}$, and every precomputed `QrnKernel` White non-bishop placement factor `H[F_B][m1,m2,m3]` is $< 2^{84} \ll 2^{128}$, with `safe_add_u128` / `safe_mul_u128` enforced on every arithmetic operation.
3. **`u256` (4-limb unsigned 256-bit integer) in `TableV5` and all totals:** Every grand total is bounded above by Tromp's BC space $5.28 \times 10^{45} < 2^{153} \ll 2^{256}$, leaving $> 100$ bits of headroom (`HARD_CHECK` on every carry, borrow, `mul_u64`, `add_mul_u64`, and `add_mul_u128` limb).
4. **Independent Python exact `int` reconciliation:** `combine_and_verify_5b.py` parses all saved unmodified C++ solver logs and recomputes every subcase sum, `033` baseline difference, exact subtraction $B_2(\mathcal{U}'_{000}) = B_2(\mathcal{U}_{000}) - B_2(\mathcal{U}_{\text{fail}})$, per-square positivity check, and doubled grand total in arbitrary-precision Python `int`.

---

## 5. Verification Summary (`COMPUTED`)

All computational checks completed with **zero discrepancies** and saved raw logs in `experiments/036-further-exclusions/`:

1. **Self-verification unit suite (`unit_tests_output.txt`, 6/6 PASS):**
   - Test 1: `WhiteArmy`/`BlackCollapsed` and `TableV5_wb` 2D `(wM, bM)` partition identities exact (`nf=4, dq=1`).
   - Test 2: `A2` reproduces `033` `case 000` `a1` `U/S1/S2/B2` to all 44 digits.
   - Test 3: `Mode B` conservation `PASS + FAIL == ALL` exact on `a1` & `d4` for `(1,3)` and `(2,2)`.
   - Test 4: `Mode B` L–R mirror `a1 == h1` (exercising `R_PRE` $c_k=0 \leftrightarrow 1$ flip) exact for `(1,2)` and `(2,2)`.
   - Test 5: `EP` L–R mirror `(wf=0, bf=1, a1) == (wf=7, bf=6, h1)` exact for both `head` and `cpr`.
   - Test 6: Fixed-rook castling ray check on `(K, k, noEP) e8` matches `033` `U` to all 39 digits (and Trie-dedup `A2` matched all four 39-digit `U/S1/S2/B2` values against pre-Trie `out_a2_castling15.txt`).
2. **Mandatory `033` baseline reproduction (`combine_and_verify_5b_output.txt`):**
   - `out_a2_case000_baseline.txt` reproduces `033` `case 000` `U`, `S_1`, `S_2`, `B_2` digit-for-digit (`B2 = 615379325411670739477878738669963290944825104` WTM).
   - `out_a2_castling15.txt` (15 `noEP` castling subcases) + `out_a2_ep16.txt` (16 `EP` subcases) reproduce all 31 `033` local `U` counts digit-for-digit for BOTH `head` and `cpr`, reconstructing `033` `head = 1253672175393175264176293409666205043346097466` and `cpr = 1253378825953507417429358323676194116579589426` exactly.
3. **Internal conservation & direct right-half mirror checks (`out_modeb_le3.txt`, `out_modeb_eq4.txt`, `combine_and_verify_5b_output.txt`):**
   - $\sum_{14\ (w_M, b_M)} \text{MODEB\_WB} = \sum_{64\ s_k} \text{MODEB\_SK} = \text{WTM\_*\_FAIL}$ digit-for-digit across all four quantities `U_fail`, `S1_fail`, `S2_fail`, `B2_fail`, and `U_0 > U_fail`, `S1_0 > S1_fail`, `S2_0 > S2_fail`, `B2_0 > B2_fail` on all 64 squares.
   - Inline direct non-mirrored evaluation of right-half squares `h1` (corner, `ck=1`) and `e4` (center, `ck=1`) matched left-half `a1` (`ck=0`) and `d4` (`ck=0`) across all 14 `(wM, bM)` pairs (`HARD_CHECK` per pair + summed `MODEB_MIRROR_CHECK` verified in `combine_and_verify_5b.py`).
4. **Exact headline proven upper bounds (`PROVEN` + `COMPUTED`):**
   - `A2` all-18 Bonf-2 (`head`): `1245133656569964110471638584159986359829383942` (`1.245134e45`, `-0.6811%` vs `033`).
   - `Mode B` (`wM+bM <= 4`) on `case 000` (`head == cpr`): `B2_pass(000) = 989510669007107329030444536626685504544429824` (`9.895107e44`, sub-$10^{45}$ on `case 000`; `B2_fail = 241247981816234149925312940713241077345220384`).
   - **Combined `036` (`Mode B` on `case 000` + `A2` on all 17 castling/EP cases, `head`):** **`1003885674753729960546325643446745282484163558`** (`1.003886e45`, `-19.9244%` vs `033`, `8.6941×` below Tromp `head`, `5.2572×` below `C16+C19`, `2.0812×` Österlund's `4.823692e44`).
   - **Combined `036` (`cpr`):** `1003691218456927319167294463679949302684958638` (`1.003691e45`).
5. **Empirical soundness & Monte Carlo validation (`mc_and_legal_5b_output.txt`):**
   - **Zero false exclusions:** `0 / 216,173` legal positions failed (`0 / 116,173` D1 proven-legal across 5 independent Texel/pilot corpora + `0 / 100,000` Tromp legal games), checked for `A2` (`NTM`), `Mode B (wM+bM <= 4)`, and `Mode B (all wM+bM)`.
   - **Full 1,000,000-draw HT Monte Carlo check:** All **12 / 12** exact `cpr` quantities (`a2_o17_{U,S1,S2,B2}`, `a2_all18_B2`, `mb_fail_{U,S1,S2,B2}`, `mb_pass_000_B2`, `comb_036_B2`, `base_033_B2`) agree with exact Horvitz–Thompson sample means within `|z| <= 1.52` (`z in [-1.52, +1.16]`).
   - **Zero-ranker Control-Variate Variance Reduction (`56,011` exact legal indicators on `sortedRnd1mFENs`):**
     - 3-feature `033` Bonf-2: `R² = 0.3530`, `VR = 1.546×` (`SE × 0.8044`).
     - 4-feature `036` (`+Mode B`): `R² = 0.4503`, `VR = 1.819×` (`SE × 0.7414`).
     - 5-feature `036` (`+Mode B + A2_o17`): `R² = 0.4546`, **`VR = 1.834×` (`SE × 0.7385`)**.
6. **Independent clean-room verification (`@verifier-bounds` V-P):** Pending formal V-P audit upon handoff.
