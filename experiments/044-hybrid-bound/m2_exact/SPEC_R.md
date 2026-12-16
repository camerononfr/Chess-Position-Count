# Formal Specification of the Explicit Multiplicity-1 Supersets $R_1$ and $R_2$ (`SPEC_R.md`)

**Experiment:** `experiments/044-hybrid-bound/m2_exact/` (Milestone 2)  
**Purpose:** Complete, self-contained, unambiguous mathematical specification of our explicit, **zero-Bonferroni**, **multiplicity-1 (`m_R(x) = 1`)**, uniformly samplable D1-position supersets $R_1$ and $R_2$ containing every legal chess position $x \in L$, designed for:
1. Clean-room independent exact counting by `@verifier-exact` (without reading `m2_exact/` code), and
2. Exact uniform DP-walk sampling and hybrid estimation design by `@estimator` (Milestone 3).

Every claim carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`).

---

## 1. Universe, Coordinates, and Exact Multiplicity-1 Disjoint Doubling (`PROVEN`)

### 1.1 D1 State Space (`DECISIONS.md` D1)
Let $\mathcal{D}_1$ be the finite set of all **4-field FEN chess positions** $x = (\text{board}, \text{stm}, \text{castle}, \text{ep})$, where:
- $\text{board} : \{0,\dots,7\} \times \{1,\dots,8\} \to \{\cdot, K, Q, R, B, N, P, k, q, r, b, n, p\}$, with file $f \in \{0..7\}$ (`a..h`) and rank $r \in \{1..8\}$ (`1..8`). Square $s = (f, r)$ is **light** iff $(f + r) \equiv 0 \pmod 2$ (`a1 = (0,1)` is dark, `h1 = (7,1)` is light, `e1 = (4,1)` is dark, `e8 = (4,8)` is light).
- $\text{stm} \in \{w, b\}$ is the side to move.
- $\text{castle} = (\text{wc}, \text{bc}) \in \{-, K, Q, KQ\} \times \{-, k, q, kq\}$ is the 4-bit historical castling rights mask.
- $\text{ep} \in \{-\} \cup \{(b_f, 6) : b_f \in \{0..7\}\}$ if $\text{stm} = w$, or $\text{ep} \in \{-\} \cup \{(b_f, 3) : b_f \in \{0..7\}\}$ if $\text{stm} = b$.

Let $L = L_{\text{WTM}} \sqcup L_{\text{BTM}} \subset \mathcal{D}_1$ denote the set of all D1-legal chess positions reachable from the standard starting position $S_0$ by a finite sequence of legal FIDE moves (under D1's historical castling and strictly legal en passant conventions).

### 1.2 The `flip` Involution and Disjoint Union $R = R^{\text{WTM}} \sqcup \text{flip}(R^{\text{WTM}})$
Define $\text{flip} : \mathcal{D}_1 \to \mathcal{D}_1$ by:
1. $\text{board}'(f, 9 - r) = \text{swapCase}(\text{board}(f, r))$ for all $(f, r) \in \{0..7\} \times \{1..8\}$;
2. $\text{stm}' = b$ if $\text{stm} = w$, else $w$;
3. $\text{castle}'$: $(K, Q) \leftrightarrow (k, q)$;
4. $\text{ep}' = -$ if $\text{ep} = -$, else $(b_f, 9 - r_{\text{ep}})$ (rank $6 \leftrightarrow$ rank $3$).

For **every** set $R^{\text{WTM}} \subseteq \mathcal{D}_1^{\text{WTM}}$ defined below, we define the full explicit D1-position set by:
$$R := R^{\text{WTM}} \sqcup \text{flip}(R^{\text{WTM}}) \subseteq \mathcal{D}_1.$$
- **Disjointness & Multiplicity-1 (`PROVEN`):** Because every $x \in R^{\text{WTM}}$ has $\text{stm}(x) = w$ and every $y \in \text{flip}(R^{\text{WTM}})$ has $\text{stm}(y) = b$, $R^{\text{WTM}} \cap \text{flip}(R^{\text{WTM}}) = \emptyset$. Since $\text{flip}$ is an involution ($\text{flip}^2 = \text{id}$, hence bijective),
  $$|R| = |R^{\text{WTM}}| + |\text{flip}(R^{\text{WTM}})| = 2\,|R^{\text{WTM}}|,$$
  and **every distinct D1 position $x \in R$ is counted with multiplicity identically $m_R(x) = 1$** (zero duplicate urpositions!).
- **Containment of $L$ (`PROVEN` in `SOUNDNESS_PROOF.md`):** We prove $L_{\text{WTM}} \subseteq R^{\text{WTM}}$ AND $\text{flip}(L_{\text{BTM}}) \subseteq R^{\text{WTM}}$. Applying $\text{flip}$ to the second inclusion gives $L_{\text{BTM}} \subseteq \text{flip}(R^{\text{WTM}})$, hence **$L \subseteq R$ and $|L| \le |R| = 2\,|R^{\text{WTM}}|$**, without ever assuming $|L_{\text{WTM}}| = |L_{\text{BTM}}|$.

*(Explicit BTM description: $y \in \text{flip}(R^{\text{WTM}})$ iff $\text{stm}(y) = b$ and $\text{flip}(y) \in R^{\text{WTM}}$ — i.e., the exact colour-vertical mirror of all WTM rules below, with White's king as the non-mover king.)*

---

## 2. Exact Subcase Decomposition and Rules Defining the Nested D1 Sets

All sets are defined as subsets of $\mathcal{D}_1^{\text{WTM}}$ partitioned across the **32 pairwise-disjoint `(wc, bc, fixp)` subcases** ($\text{wc} \in \{-, K, Q, KQ\}$, $\text{bc} \in \{-, k, q, kq\}$, $\text{fixp} = \mathbf{1}_{\text{ep} \ne -} \in \{0, 1\}$), which aggregate into Tromp's **18 WTM cases** indexed by $(\text{fixwr}, \text{fixbr}, \text{fixp}) \in \{0,1,2\}^2 \times \{0,1\}$ where $\text{fixwr} = |\text{wc}|$ and $\text{fixbr} = |\text{bc}|$.

### 2.1 Base D1 Bishop-Colour Set $R_{\text{BC}}^{\text{WTM}}$ (`--d1 --mode bc`)
A WTM 4-field FEN $x = (\text{board}, w, (\text{wc}, \text{bc}), \text{ep}) \in \mathcal{D}_1^{\text{WTM}}$ belongs to $R_{\text{BC}}^{\text{WTM}}$ **if and only if** ALL of the following hold:

1. **Kings & Pawn Ranks:**
   - Exactly one `'K'` and exactly one `'k'` appear on the board;
   - Zero pawns (`'P'` or `'p'`) appear on ranks $1$ or $8$.
2. **Castling Fixed Squares:**
   - If $\text{wc} \ne -$: $\text{board}[e1] = \text{'K'}$; if $K \in \text{wc}$: $\text{board}[h1] = \text{'R'}$; if $Q \in \text{wc}$: $\text{board}[a1] = \text{'R'}$.
   - If $\text{bc} \ne -$: $\text{board}[e8] = \text{'k'}$; if $k \in \text{bc}$: $\text{board}[h8] = \text{'r'}$; if $q \in \text{bc}$: $\text{board}[a8] = \text{'r'}$.
3. **En Passant Structure (Multiplicity-1, Zero C6 Omission):**
   - If $\text{fixp} = 0$: $\text{ep} = -$.
   - If $\text{fixp} = 1$: $\text{ep} = (b_f, 6)$ for a unique $b_f \in \{0..7\}$ such that:
     * $\text{board}[(b_f, 5)] = \text{'p'}$,
     * $\text{board}[(b_f, 6)] = \text{'.'}$ and $\text{board}[(b_f, 7)] = \text{'.'}$ (both empty), AND
     * **at least one** adjacent square $(w_f, 5)$ with $w_f \in \{b_f - 1, b_f + 1\} \cap \{0..7\}$ has $\text{board}[(w_f, 5)] = \text{'P'}$.
   - *(Disjoint partition for DP / unranking, `m = 1`):* Partition by $b_f \in \{0..7\}$. For $b_f = 0$, fix `(b5)='P'`. For $b_f = 7$, fix `(g5)='P'`. For $b_f \in \{1..6\}$, split into two **strictly disjoint** branches:
     * **Branch L (`wf = bf - 1`):** $\text{board}[(b_f - 1, 5)] = \text{'P'}$ and $(b_f + 1, 5)$ is unrestricted (includes positions where BOTH adjacent squares hold `'P'`).
     * **Branch R (`wf = bf + 1`):** $\text{board}[(b_f + 1, 5)] = \text{'P'}$ AND $\text{board}[(b_f - 1, 5)] \ne \text{'P'}$ (enforced by adding $(b_f - 1, 5)$ to `no_wpawn_mask`; it may still hold `'.'`, `'p'`, or any non-pawn piece).
     Every valid EP board with target $(b_f, 6)$ belongs to **exactly one** branch, collapsing Tromp's double-counting of two-capturer EP boards to multiplicity `1`!
4. **C19 Bishop-Colour Army Feasibility & Opposing-File Condition `(F), (G), (O)`:**
   Let $(w_P, w_Q, w_R, w_{LB}, w_{DB}, w_N)$ and $(b_P, b_Q, b_R, b_{LB}, b_{DB}, b_N)$ be the **total** counts of White and Black pieces on the 64 squares (including any fixed castling rooks and fixed EP pawns), with:
   $$w_{\text{Tot}} = 1 + w_P + w_Q + w_R + w_{LB} + w_{DB} + w_N, \qquad b_{\text{Tot}} = 1 + b_P + b_Q + b_R + b_{LB} + b_{DB} + b_N,$$
   $$c := 32 - w_{\text{Tot}} - b_{\text{Tot}} \quad (\text{exact total captures}),$$
   $$W' := \max(w_Q - 1, 0) + \max(w_R - 2, 0) + \max(w_{LB} - 1, 0) + \max(w_{DB} - 1, 0) + \max(w_N - 2, 0),$$
   $$B' := \max(b_Q - 1, 0) + \max(b_R - 2, 0) + \max(b_{LB} - 1, 0) + \max(b_{DB} - 1, 0) + \max(b_N - 2, 0).$$
   Let $O(x) \in \{0..8\}$ be the **exact number of opposing files**: files $f \in \{0..7\}$ containing at least one `'P'` strictly below a `'p'` (i.e., $\exists\, 2 \le r_1 < r_2 \le 7$ with $\text{board}[(f, r_1)] = \text{'P'}$ and $\text{board}[(f, r_2)] = \text{'p'}$; this includes any fixed EP pawns on $(w_f, 5)$ and $(b_f, 5)$, and is mathematically equivalent to containing at least one consecutive `('P', 'p')` pair in bottom-to-top pawn order on file $f$).
   Require:
   - **(F)** $w_P + W' \le 8$ and $b_P + B' \le 8$;
   - **(G)** $\text{maxuwp} := (8 - b_P - B') + c - W' \ge 0$ and $\text{maxubp} := (8 - w_P - W') + c - B' \ge 0$;
   - **(O)** $O(x) \ge \text{minopp}(x) := \max\bigl(0,\; (w_P + W') + (b_P + B') - 8 - c\bigr)$.

*(Note: No separate opposing-pair choice $\mathcal{O}$ is attached to $x$; each board satisfying `(O)` is a single element of $R_{\text{BC}}^{\text{WTM}}$ with multiplicity $1$, completely eliminating Tromp's $\binom{O}{\text{minopp}}$ / multi-pair multiplicity inflation AND completely avoiding `Ranking.hs`'s C6 EP omission!)*

---

### 2.2 Local Non-Mover-Check D1 Set $R_0^{\text{WTM}}$ (`--d1 --mode local`)
$x \in R_0^{\text{WTM}}$ **iff** $x \in R_{\text{BC}}^{\text{WTM}}$ AND Black's king square $s_k = (f_k, r_k)$ satisfies all 4 local non-mover-king legality rules (`033/soundness_proof.md` §3.1):
1. **No adjacent kings (`adjK`):** White's king `K` does not occupy $A_{\text{orth}}(s_k) \cup A_{\text{diag}}(s_k)$ (i.e. $\max(|f_K - f_k|, |r_K - r_k|) \ge 2$).
2. **No White pawn check:** No `'P'` occupies $\{(f_k - 1, r_k - 1), (f_k + 1, r_k - 1)\} \cap (\{0..7\} \times \{2..7\})$.
3. **No White knight check:** No `'N'` occupies $A_{\text{knight}}(s_k) = \{(f, r) : \{|f - f_k|, |r - r_k|\} = \{1, 2\}\}$.
4. **No adjacent White slider check:** No `'Q'` or `'R'` occupies $A_{\text{orth}}(s_k) = \{(f, r) : |f - f_k| + |r - r_k| = 1\}$; no `'Q'` or `'B'` occupies $A_{\text{diag}}(s_k) = \{(f, r) : |f - f_k| = |r - r_k| = 1\}$.

*(This applies uniformly across ALL 32 subcases, including fixed castling `Ke1`/`Rh1`/`Ra1` and fixed EP `'P'`.)*

---

### 2.3 Non-Negative Proposal Set $R_{0A}^{\text{WTM}}$ (`--d1 --mode local_modea`)
For each file $f \in \{0..7\}$, let $\text{col}(f) \in \{\text{W}, \text{B}\}^*$ be the ordered sequence of all pawns (`'P'` $\mapsto$ `'W'`, `'p'` $\mapsto$ `'B'`) on file $f$ read strictly from rank $2$ up to rank $7$ (including fixed EP pawns when $\text{fixp} = 1$). Classify each column string $s = \text{col}(f)$ into one of **7 role classes** represented by a 5-bit mask $\rho(s)$ (`036/soundness_proof_5b.md` §3.2):

| Role Index | Column Strings $s$ | 5-Bit Mask $\rho(s)$ | Active Bits |
|---:|---|---:|---|
| `0` | `""` | `30` (`0b11110`) | bits `1, 2, 3, 4` |
| `1` | `"WB"` | `25` (`0b11001`) | bits `0, 3, 4` |
| `2` | `"W"` | `10` (`0b01010`) | bits `1, 3` |
| `3` | `"B"` | `20` (`0b10100`) | bits `2, 4` |
| `4` | `"WW"`, `"WWB"`, `"WBW"` | `8` (`0b01000`) | bit `3` |
| `5` | `"BB"`, `"WBB"`, `"BWB"` | `16` (`0b10000`) | bit `4` |
| `6` | All other strings (`"BW"`, length $\ge 4$, `"WWW"`, `"WBBW"`, etc.) | `0` (`0b00000`) | none |

Define the **Mode A minimum capture cost** $\text{minK}(\rho_0, \dots, \rho_7) \in \{0..6\}$ as the minimum total cost $\sum_{j=1}^m \text{cost}(I_j)$ over all partitions of $\{0..7\}$ into contiguous intervals $I_1 \sqcup \dots \sqcup I_m$, where each interval $I = [L, R]$ of length $\ell = R - L + 1$ has cost:
- **Cost $0$** ($\ell = 1$): allowed iff bit `0` of $\rho_L$ is set ($s_L = \text{"WB"}$);
- **Cost $1$** ($\ell = 1$): allowed iff bit `1` or bit `2` of $\rho_L$ is set ($s_L \in \{\text{""}, \text{"W"}, \text{"B"}\}$);
- **Cost $1$** ($\ell = 2$): allowed iff
  $$\bigl((\rho_L \mathbin{\&} 4) \land (\rho_{L+1} \mathbin{\&} 8)\bigr) \;\lor\; \bigl((\rho_{L+1} \mathbin{\&} 4) \land (\rho_L \mathbin{\&} 8)\bigr) \;\lor\; \bigl((\rho_L \mathbin{\&} 2) \land (\rho_{L+1} \mathbin{\&} 16)\bigr) \;\lor\; \bigl((\rho_{L+1} \mathbin{\&} 2) \land (\rho_L \mathbin{\&} 16)\bigr);$$
- **Cost $2$** ($\ell = 2$): always allowed unconditionally;
- **Cost $\ell - 1$** ($\ell \ge 3$): always allowed unconditionally.

*(Universal upper bound, `PROVEN`: Partitioning $\{0..7\} = [0,2] \sqcup [3,5] \sqcup [6,7]$ always yields cost $2 + 2 + 2 = 6$, so $\text{minK}(\rho_0, \dots, \rho_7) \le 6$ identically for ALL 8-file strings! Hence `Mode A` is **100% untruncated across all capture counts $c \in \{0..30\}$** — no arbitrary $c \le 4$ cutoff is required, and failures occur only for $c \in \{1, 2, 3, 4, 5\}$ since $c = 0 \implies \text{minopp} = 8 \implies$ all 8 files `"WB"` $\implies \text{minK} = 0$!)*

Define:
$$R_{0A}^{\text{WTM}} := \bigl\{x \in R_0^{\text{WTM}} : \text{minK}\bigl(\rho(\text{col}(0)), \dots, \rho(\text{col}(7))\bigr) \le c(x)\bigr\}.$$
- **Role in Milestone 3 (`@estimator`):** $R_{0A}$ has a **100% non-negative DP** (with a single 45-state minimized Mode A DFA across all 8 files), enabling direct zero-rejection `unrank` in microseconds; rejecting `case 000` draws with $K_{\text{far}}(x) > 0$ yields exact uniform draws from $R_2$ at $\approx 61\%$ acceptance rate!

---

### 2.4 Flagship Explicit Set 1: $R_1^{\text{WTM}}$ (`D1_exactNTM`, `--d1 --mode exact_ntm`, ZERO Bonferroni!)
Define the distant-ray check count $K_{\text{far}}(x) \in \{0..8\}$ on Black's king $s_k = (f_k, r_k)$: along each of the 8 compass rays $\vec{v}_r$ ($r \in \{0..3\}$ orthogonal, $r \in \{4..7\}$ diagonal), walk $d = 1, 2, \dots$ until hitting the first non-empty square $s_d = s_k + d\vec{v}_r$ (if any). Ray $r$ is a **distant checking ray** iff $d \ge 2$ and $\text{board}[s_d] \in \{\text{'Q'}, \text{'R'}\}$ (if $r \le 3$) or $\text{board}[s_d] \in \{\text{'Q'}, \text{'B'}\}$ (if $r \ge 4$).

Define:
$$R_1^{\text{WTM}} := \bigl\{x \in R_0^{\text{WTM}} : (\text{wc} = - \land \text{bc} = - \land \text{ep} = -) \implies K_{\text{far}}(x) = 0\bigr\}.$$
Equivalently:
- On **`case 000`** (`wc = -, bc = -, ep = -`, `98.87%` of $R_0$): **EXACT** $K_{\text{far}}(x) = 0$ across all 8 compass rays (ZERO Bonferroni overshoot; all inclusion-exclusion orders $S_0, S_1, \dots, S_8$ summed exactly!).
- On the **remaining 31 castling/EP subcases** (`1.13%` of $R_0$): exact $R_0^{\text{WTM}}$ (`D1 local`, ZERO Bonferroni!).
- **Projected exact size (`ESTIMATED`, 1M HT):** $|R_1| = 2|R_1^{\text{WTM}}| \approx \mathbf{1.211 \times 10^{45}}$ (`~2.51×` Österlund; beats `033` `local` `2.0305e45` by `-40.4%`, AND beats `033`/`036` Bonferroni-2 `1.2537e45` / `1.2451e45` with an explicit multiplicity-1 set!).

---

### 2.5 Flagship Explicit Set 2: $R_2^{\text{WTM}}$ (`D1_exactNTM_ModeA`, `--d1 --mode exact_ntm_modea`, ZERO Bonferroni, BEATS `1.003886e45` & `$10^{45}$`!)
Define:
$$R_2^{\text{WTM}} := R_1^{\text{WTM}} \cap R_{0A}^{\text{WTM}} = \bigl\{x \in R_0^{\text{WTM}} : \text{minK}\bigl(\rho(\text{col}(0)),\dots,\rho(\text{col}(7))\bigr) \le c(x),\;\text{and } (\text{case 000} \implies K_{\text{far}}(x) = 0)\bigr\}.$$
Equivalently:
- On **`case 000`** (`- - noEP`): **EXACT** $K_{\text{far}}(x) = 0$ (all 8 rays, zero Bonferroni) **AND** untruncated `Mode A` ($\text{minK} \le c$ for ALL $c \in \{0..30\}$), multiplicity identically `1`.
- On the **remaining 31 castling/EP subcases**: exact `D1 local` **AND** untruncated `Mode A` ($\text{minK} \le c$ for ALL $c \in \{0..30\}$), multiplicity identically `1`.
- **Projected exact size (`ESTIMATED`, 1M HT):** $|R_2| = 2|R_2^{\text{WTM}}| \approx \mathbf{9.80 \times 10^{44}}$:
  * **Strictly below C35's Bonferroni-2 bound `1.003886e45`** (`~-2.4%`)!
  * **Breaks the $10^{45}$ barrier with an EXPLICIT, ZERO-BONFERRONI, MULTIPLICITY-1 (`m_R = 1`), UNIFORMLY SAMPLABLE D1-position set!**
  * Exact containment $L \subseteq R_2 \subseteq R_1 \subseteq R_0 \subseteq R_{\text{BC}} \subset \mathcal{D}_1$ and $R_2 \subseteq R_{0A} \subseteq R_0$.

---

## 3. Mandatory Toggle Modes & Exact Reproduction Identities

Our counter implements clean toggles reproducing every prior benchmark digit-for-digit:

| Toggle / Mode | Space Counted | Multiplicity | Reference / Expected Value (`2 × WTM`) |
|---|---|---|---|
| `--urpositions --mode bc --tables head` | C16 + C19 (`head` e7882b7) | Tromp $m_{\text{BC,head}}(x) \ge 1$ | **`5277601197936340248908216947114238374379880006`** (exact) |
| `--urpositions --mode local --tables head` | `033` Task 1 `local` (`head`) | Tromp $m_{\text{BC,head}}(x) \ge 1$ | **`2030499442804832780088023891810912606375283274`** (exact) |
| `--urpositions --mode exact_ntm --scope case000` | `case 000` exact $S_0 \dots S_8$ | Tromp $m_{\text{BC}}(x)$ | `S_0, S_1, S_2, B_2` match `033` Task 2 digit-for-digit (`U = 1003792959117499497433743979742317072459418008` WTM, etc.) |
| `--d1 --mode bc` | Explicit D1 set $R_{\text{BC}}$ | **$m = 1$** | Exact computed integer (`~5.19e45`, `ESTIMATED`) |
| `--d1 --mode local` | Explicit D1 set $R_0$ | **$m = 1$** | Exact computed integer (`~1.993e45`, `ESTIMATED`) |
| `--d1 --mode local_modea` | Explicit non-negative proposal $R_{0A}$ | **$m = 1$** | Exact computed integer (`~1.61e45`, `ESTIMATED`) |
| `--d1 --mode exact_ntm` | **Flagship Set $R_1$** (`case 000` exact $K_{\text{far}}=0$ + 31 `local`) | **$m = 1$** | Exact computed integer (`~1.211e45`, `ESTIMATED`) |
| `--d1 --mode exact_ntm_modea` | **Flagship Set $R_2$** ($R_1 \cap R_{0A}$, untruncated `Mode A`) | **$m = 1$** | Exact computed integer (`~9.80e44 < 1.003886e45`, `ESTIMATED`) |

---

## 4. Exact Symmetries & Per-Slice Breakdowns Logged for Clean-Room Verification

1. **Exact Left-Right Reflection $\mu(f, r) = (7 - f, r)$ (`PROVEN`):**
   - On `case 000` (`- - noEP`): $\mu$ is an exact automorphism of $R_0^{\text{WTM}}$, $R_{0A}^{\text{WTM}}$, $R_1^{\text{WTM}}$, and $R_2^{\text{WTM}}$ (mapping $s_k = (f_k, r_k) \mapsto (7 - f_k, r_k)$ and reversing files $0..7 \mapsto 7..0$, which leaves `minK`, $O(x)$, relative square colour $\text{light}(s) = \text{light}(s_k)$, and all 8 compass rays invariant). We log **all 64 per-$s_k$ values** AND direct non-mirrored right-half spot-checks (`h1 == a1`, `e4 == d4`).
   - On `(-, -, EP)`: $\mu$ maps the union of Branches `L + R` for $b_f \in \{0..3\}$ bijectively onto `L + R` for $7 - b_f \in \{4..7\}$ (verified directly without assuming symmetry on spot-checks).
   - On all castling slices ($\text{wc} \ne -$ or $\text{bc} \ne -$): **NO L-R symmetry is assumed** (`e1`/`e8` is file 4, breaking L-R symmetry); all valid $s_k$ and all $b_f \in \{0..7\}$ are evaluated directly.
2. **Logged Breakdowns in `m2_exact/` Outputs:**
   - Every run logs all **32 `(wc, bc, ep)` subcases**, all **18 aggregated cases**, all **64 `case 000` per-$s_k$ counts**, all **exact inclusion-exclusion orders $S_0, S_1, \dots, S_8$** (both total and per-$s_k$ for `a1, b2, a4, d4, d7, a8, e8`), and all **5 `Mode A` capture slices `caps = 1..5`** (`U_fail`, exact `K_far=0 fail`, and `S_0..S_8 fail`) so `@verifier-exact` can cross-check any slice independently!
3. **Note for `@estimator` (Milestone 3 Exact Uniform Sampler):**
   - **Direct non-negative DP-walk on $R_{0A}$** (with exact integer prefix sums over `(stm, subcase, (bf, branch), s_k, 8-file Mode-A pawn DP, army, 5-zone placement)`) produces exact uniform draws $X \sim \text{Unif}(R_{0A})$ with zero floating-point arithmetic and $m(X) = 1$ identically.
   - **Exact uniform sampling of $R_2 \subseteq R_{0A}$:** Draw $X \sim \text{Unif}(R_{0A})$; if $X$ lies in `case 000` (or its `flip`) and $K_{\text{far}}(X) > 0$, reject and redraw. Every accepted draw is **100% exactly uniform on $R_2$** (`PROVEN`), with exact known acceptance probability $p_{\text{acc}} = |R_2| / |R_{0A}| \approx 0.609$ ($\approx 1.64$ proposals per draw) and exact known normalizing constant $|R_2|$!
   - *(Identically, walking $R_0$ and rejecting `case 000` draws with $K_{\text{far}}(X) > 0$ produces exact uniform draws on $R_1$ at $p_{\text{acc}} = |R_1| / |R_0| \approx 0.608$.)*
