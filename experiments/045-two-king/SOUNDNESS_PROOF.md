# Formal Soundness & Exactness Proof: Two-King Close-Range Double-Check Rule (`B2`) and Superset $R_3$ (`SOUNDNESS_PROOF.md`)

**Experiment:** `experiments/045-two-king/`  
**Specification:** [`SPEC_R3.md`](SPEC_R3.md)  
**Builds on:** Experiment `044` (`experiments/044-hybrid-bound/m2_exact/SOUNDNESS_PROOF.md`, independently audited PASS with 0 proof gaps)  
**Scope:** Complete, self-contained formal proofs of:
1. **Main Soundness Theorem (B2):** For every D1-legal chess position $z \in L = L_{\text{WTM}} \sqcup L_{\text{BTM}}$, $k_{\text{loc}}(z) \le 1$, proved via the Unblockability Lemma and an exhaustive case analysis over **all 8 FIDE move types**;
2. **Exact `flip` Invariance & Containment:** $L_{\text{WTM}} \cup \text{flip}(L_{\text{BTM}}) \subseteq R_3^{\text{WTM}}$, yielding exact multiplicity-1 containment $L \subseteq R_3 \subseteq R_2$ and $|L| \le |R_3| = 2\,|R_3^{\text{WTM}}|$ (plus $R_{0B}, R_{0AB}, R_{1B}$);
3. **Exact Two-King Decomposition, Fixed-Attacker Accounting, Ray Truncation, L–R Reflection Symmetry (`1,806` pairs on `case 000`), and Exact $k_{\text{loc}} \le 1$ Identities** (both direct $k_{\text{loc}} \in \{0, 1\}$ and exact Signed Inclusion-Exclusion);
4. **Exact 256-Bit Integer Non-Overflow Bounds.**

Every claim carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`).

---

## 1. Unblockability Lemma and Exhaustive FIDE Soundness Proof of `B2` (`PROVEN`)

### Lemma 1.1 (Unblockability of Close-Range Attacks)
Let $P \in \mathcal{D}_1$ be any board position with a king of colour $\bar{C}$ on square $s^* = (f^*, r^*)$ and a piece $u$ of opposite colour $C$ and type $\tau \in \{\text{P}, \text{N}, \text{Q}, \text{R}, \text{B}\}$ on square $s \in A_{\text{loc}}(s^*)$ delivering a **close-range attack** to $s^*$ (as defined in `SPEC_R3.md` §3.1–3.2: $\tau = \text{P}$ on $A_{\text{pawn}}^{(C)}(s^*)$, $\tau = \text{N}$ on $A_{\text{knight}}(s^*)$, $\tau \in \{\text{Q}, \text{R}\}$ on $A_{\text{orth}}(s^*)$, or $\tau \in \{\text{Q}, \text{B}\}$ on $A_{\text{diag}}(s^*)$).

Then whether square $s$ delivers a check to $s^*$ depends **exclusively** on the contents of squares $s$ and $s^*$ and is **100% independent of the occupancy of all other 62 squares of the board**.

*Proof.* Under the FIDE Laws of Chess:
- A pawn capture from $A_{\text{pawn}}^{(C)}(s^*)$ to $s^*$ traverses step $(\pm 1, \pm 1)$ of Chebyshev distance $1$ with **zero** intervening squares.
- A knight jump from $A_{\text{knight}}(s^*)$ to $s^*$ leaps directly to $s^*$ with **zero** blocking squares.
- An orthogonal slider (`Q`/`R`) on $A_{\text{orth}}(s^*)$ lies at Manhattan/Chebyshev distance $1$ from $s^*$ with **zero** intervening squares.
- A diagonal slider (`Q`/`B`) on $A_{\text{diag}}(s^*)$ lies at Chebyshev distance $1$ from $s^*$ with **zero** intervening squares.

Because no intervening square exists in any of the four cases, adding, removing, or moving pieces on any subset of $\{0..63\} \setminus \{s, s^*\}$ can neither block nor unblock (discover) a close-range attack from $s$ onto $s^*$. $\square$

---

### Corollary 1.2 (Every Close-Range Attacker in $P_T$ Must Be Newly Placed on Its Square by $m_T$)
Let $P_{T-1} \xrightarrow{m_T} P_T$ ($T \ge 1$) be any legal FIDE move by colour $C$, and let $s^*$ be the square of opponent $\bar{C}$'s king in $P_T$. Define the set of squares holding a close-range $C$-attacker on $s^*$ in $P_T$:
$$S_{\text{atk}}(P_T) := \bigl\{s \in A_{\text{loc}}(s^*) : \alpha^{(C)}(P_T, s) = 1\bigr\}, \qquad k_{\text{loc}}(P_T) = |S_{\text{atk}}(P_T)|.$$
Then **every** square $s \in S_{\text{atk}}(P_T)$ must have received a newly placed non-king piece of colour $C$ during move $m_T$ (i.e., $\text{board}_{P_T}[s] \ne \text{board}_{P_{T-1}}[s]$ with a non-king $C$-piece arriving on $s$).

*Proof.*
1. Because $m_T$ is a legal move by colour $C$, the opponent $\bar{C}$'s king neither moves nor is captured during $m_T$; hence $\bar{C}$'s king stands on the identical square $s^*$ in both $P_{T-1}$ and $P_T$.
2. Suppose for contradiction that some square $s \in S_{\text{atk}}(P_T)$ already held the identical piece type of colour $C$ in $P_{T-1}$ (equivalently, $s$ was not a landing square of a piece placed by $m_T$, since any square untouched by $m_T$ has $\text{board}_{P_{T-1}}[s] = \text{board}_{P_T}[s]$, and any square vacated by $m_T$ is empty in $P_T$ and therefore not in $S_{\text{atk}}(P_T)$).
3. By Lemma 1.1, that $C$-piece on $s$ already attacked $\bar{C}$'s king on $s^*$ in $P_{T-1}$.
4. Therefore in $P_{T-1}$ — where colour $C$ is to move and $\bar{C}$ is **not** to move — $\bar{C}$'s king was in check. This contradicts FIDE legality of $P_{T-1}$: if $T - 1 = 0$, neither king is in check in $S_0$; if $T - 1 \ge 1$, $\bar{C}$'s preceding move $m_{T-1}$ would have illegally left or placed its own king in check. Contradiction!
5. Finally, a king of colour $C$ never belongs to `{'P','N','Q','R','B'}` / `{'p','n','q','r','b'}` (and cannot occupy $A_{\text{orth}}(s^*) \cup A_{\text{diag}}(s^*)$ by FIDE king-safety), so every $s \in S_{\text{atk}}(P_T)$ must be the landing square of a non-king $C$-piece moved or promoted by $m_T$. $\square$

---

### Theorem 1.3 (Soundness of Rule `B2`: $k_{\text{loc}}(z) \le 1$ for Every Legal Chess Position)
For **every** D1-legal chess position $z \in L = L_{\text{WTM}} \sqcup L_{\text{BTM}}$,
$$k_{\text{loc}}(z) \le 1.$$

*Proof.* Let $G = (S_0 = P_0 \xrightarrow{m_1} \dots \xrightarrow{m_T} P_T = z)$ be any finite legal FIDE game reaching $z$, with $T \ge 0$. If $T \ge 1$, let $C$ be the colour making the last move $m_T$ and $\bar{C} = \text{stm}(z)$ the side to move in $z$, with $\bar{C}$'s king on $s^*$. We partition exhaustively over **every** FIDE move type for $m_T$:

- **Case (a): $T = 0$ (Initial position $z = S_0$).**
  White is to move with $s^* = e1$. The 9 squares of $A_{\text{loc}}(e1)$ are $W_1(e1) = \{d1, f1, e2\}$, $W_2(e1) = \{d2, f2\}$, and $W_3(e1) = \{c2, g2, d3, f3\}$: seven hold White pieces (`d1, f1, e2, d2, f2, c2, g2`) and two are empty (`d3, f3`). Thus $S_{\text{atk}}(S_0) = \emptyset$ and $k_{\text{loc}}(S_0) = 0 \le 1$.

- **Case (b): Quiet non-king, non-pawn move (`Q, R, B, N` of colour $C$ from origin $u$ to empty destination $v$).**
  Move $m_T$ empties $u$, places the moved $C$-piece on $v$, and leaves all other 62 squares unchanged. By Corollary 1.2, $S_{\text{atk}}(P_T) \subseteq \{v\}$, so $k_{\text{loc}}(P_T) = |S_{\text{atk}}(P_T)| \le 1$.

- **Case (c): Normal non-king, non-promotion, non-EP capture (piece or pawn of colour $C$ from $u$ to $v$, capturing a $\bar{C}$-piece on $v$).**
  Move $m_T$ empties $u$, replaces the $\bar{C}$-piece on $v$ by the moved $C$-piece, and leaves all other 62 squares unchanged. By Corollary 1.2, $S_{\text{atk}}(P_T) \subseteq \{v\}$, so $k_{\text{loc}}(P_T) \le 1$. *(King captures are covered in Case (h).)*

- **Case (d): Pawn single push or double push (pawn of colour $C$ from $u$ to empty $v$).**
  Move $m_T$ empties $u$, places the $C$-pawn on $v$, and leaves all other 62 squares unchanged (for a double push, the intermediate skipped square was already empty in $P_{T-1}$ and remains empty in $P_T$). By Corollary 1.2, $S_{\text{atk}}(P_T) \subseteq \{v\}$, so $k_{\text{loc}}(P_T) \le 1$. *(Remark: a double pawn push CAN legally achieve $k_{\text{loc}}(P_T) = 1$ with an active D1 EP right when $v \in A_{\text{pawn}}^{(C)}(s^*)$ and an adjacent $\bar{C}$-pawn can legally capture en passant to resolve the check.)*

- **Case (e): Pawn promotion — quiet or capture, to ANY of the 4 FIDE promotion types (`Q, R, B, N`) from $u$ to $v$.**
  Move $m_T$ empties $u$, places the single promoted $C$-piece (`Q`, `R`, `B`, or `N`) on $v$, and leaves all other 62 squares unchanged. Although the newly promoted piece has different attack geometry than a pawn, it occupies only the single square $v$. By Corollary 1.2, $S_{\text{atk}}(P_T) \subseteq \{v\}$, so $k_{\text{loc}}(P_T) \le 1$. *(Remark: a promotion CAN deliver a legal double check with 1 close-range check from $v$ plus 1 distant discovered slider check through $u$, giving $k_{\text{loc}} = 1 \le 1$.)*

- **Case (f): Castling (`O-O` or `O-O-O` by colour $C$).**
  Castling is the unique FIDE move that relocates **two** pieces of colour $C$: $C$'s king moves from $u_K$ (`e1`/`e8`) to $v_K$ (`g1`/`c1`/`g8`/`c8`), and $C$'s rook moves from $u_R$ (`h1`/`a1`/`h8`/`a8`) to $v_R$ (`f1`/`d1`/`f8`/`d8`). Squares $u_K, u_R$ become empty and all other 60 squares are unchanged.
  1. The king's landing square $v_K$ holds $C$'s king, which cannot attack $s^*$ (by FIDE king safety / `adjK`, $v_K \notin A_{\text{orth}}(s^*) \cup A_{\text{diag}}(s^*)$, and kings are never close-range attackers in $\alpha^{(C)}$). Hence $v_K \notin S_{\text{atk}}(P_T)$.
  2. By Lemma 1.1 and Corollary 1.2, vacating both $u_K$ and $u_R$ cannot discover any close-range check onto $s^*$.
  3. Therefore ONLY the rook's landing square $v_R$ could possibly belong to $S_{\text{atk}}(P_T)$: $S_{\text{atk}}(P_T) \subseteq \{v_R\}$, giving $k_{\text{loc}}(P_T) \le 1$. *(In fact, even stronger, $k_{\text{loc}}(P_T) = 0$ always holds for castling: every square of $A_{\text{orth}}(v_R)$ is either $u_K$ [occupied by $C$'s king in $P_{T-1}$], $v_K$ [empty in $P_{T-1}$, destination of $C$'s king], or orthogonally/diagonally adjacent to $u_K$ [forbidden to $s^*$ by `adjK` in $P_{T-1}$], so $s^* \notin A_{\text{orth}}(v_R)$ and any castling check `O-O+`/`O-O-O+` is strictly distant.)*

- **Case (g): En passant capture (pawn of colour $C$ moves from $u$ to empty $v$, removing the captured $\bar{C}$-pawn on $w$).**
  Three squares change: $u$ becomes empty, $w$ becomes empty, and $v$ receives the moved $C$-pawn; all other 61 squares are unchanged.
  1. Vacating **two** squares ($u$ and $w$) can legally discover a *distant* slider check along a rank, file, or diagonal (and can even create a legal double check combining a close-range pawn check from $v$ with a distant discovered check through $w$ or $u$).
  2. However, by Lemma 1.1 and Corollary 1.2, emptying $u$ and $w$ can NEVER activate any close-range attacker on $s^*$ (close-range attacks have zero intervening squares).
  3. Only the single square $v$ receives a $C$-piece, so $S_{\text{atk}}(P_T) \subseteq \{v\}$ and $k_{\text{loc}}(P_T) \le 1$.

- **Case (h): Mover's king move — quiet or capture (non-castling, $C$'s king from $u_K$ to $v_K$).**
  Move $m_T$ empties $u_K$, places $C$'s king on $v_K$, and leaves all other 62 squares unchanged. By FIDE king safety (`adjK`), $C$'s king at $v_K$ cannot attack $s^*$, and by Lemma 1.1 vacating $u_K$ cannot discover any close-range attack (only distant slider checks can be discovered by a king move). Hence $S_{\text{atk}}(P_T) = \emptyset$ and $k_{\text{loc}}(P_T) = 0 \le 1$.

Since Cases (a)–(h) exhaust all reachable games and all FIDE legal move types (Articles 3.1–3.8 of the FIDE Laws of Chess), $k_{\text{loc}}(z) \le 1$ holds for every $z \in L$. $\square$

---

## 2. Exact `flip` Invariance and Proven Containment $L \subseteq R_3 \subseteq R_2$ (`PROVEN`)

### Lemma 2.1 (`flip` Preserves $k_{\text{loc}}$ Identically)
For every $y \in \mathcal{D}_1^{\text{BTM}}$ having exactly one `'K'` and one `'k'`,
$$k_{\text{loc}}^{\text{WTM}}(\text{flip}(y)) = k_{\text{loc}}^{\text{BTM}}(y).$$

*Proof.* Under $x = \text{flip}(y)$, the vertical reflection $(f, r) \mapsto (f, 9 - r)$ combined with colour swap maps:
- Black's king $s_k(y) = (f_k, r_k)$ to White's king $s_K(x) = (f_k, 9 - r_k)$;
- $A_{\text{orth}}(s_k(y))$ bijectively to $W_1(s_K(x))$ with `'Q'/'R' \leftrightarrow 'q'/'r'`;
- $A_{\text{diag}}(s_k(y))$ bijectively to $W_2(s_K(x))$ with `'Q'/'B' \leftrightarrow 'q'/'b'`;
- $A_{\text{knight}}(s_k(y))$ bijectively to $W_3(s_K(x))$ with `'N' \leftrightarrow 'n'`;
- White pawn attack squares $\{(f_k \pm 1, r_k - 1)\} \cap (\{0..7\} \times \{2..7\})$ bijectively to $\{(f_K \pm 1, 9 - (r_k - 1))\} \cap (\{0..7\} \times \{2..7\}) = \{(f_K \pm 1, r_K + 1)\} \cap (\{0..7\} \times \{2..7\}) = W_{\text{pawn}}(s_K(x))$ with `'P' \leftrightarrow 'p'`.

Thus $\alpha_{\text{WTM}}(x, (f, 9 - r)) = \alpha_{\text{BTM}}(y, (f, r))$ for every $(f, r) \in A_{\text{loc}}(s_k(y))$, and summing gives $k_{\text{loc}}^{\text{WTM}}(\text{flip}(y)) = k_{\text{loc}}^{\text{BTM}}(y)$. $\square$

### Theorem 2.2 (Proven Exact Multiplicity-1 Upper Bounds $|L| \le |R_3| \le |R_2|$)
With $R_S := R_S^{\text{WTM}} \sqcup \text{flip}(R_S^{\text{WTM}})$ for $S \in \{0B, 0AB, 1B, 3\}$:
1. Every element $x \in R_S$ is counted with multiplicity identically $m_{R_S}(x) = 1$, and $|R_S| = 2\,|R_S^{\text{WTM}}|$.
2. $L \subseteq R_3 \subseteq R_{1B} \subseteq R_{0B} \subseteq R_0 \subseteq R_{\text{BC}}$, $R_3 \subseteq R_{0AB} \subseteq R_{0B}$, $R_3 \subseteq R_2$, and therefore:
   $$|L| \;\le\; |R_3| = 2\,|R_3^{\text{WTM}}| \;\le\; |R_2|.$$

*Proof.*
1. Identical to `044` `SOUNDNESS_PROOF.md` Theorem 1.1: $\text{stm} = w$ on $R_S^{\text{WTM}}$ and $\text{stm} = b$ on $\text{flip}(R_S^{\text{WTM}})$, so the union is disjoint, and $\text{flip}$ is an involution ($\text{flip}^2 = \text{id}$), giving $|R_S| = 2\,|R_S^{\text{WTM}}|$ and $m_{R_S} \equiv 1$.
2. By `044` `SOUNDNESS_PROOF.md` Theorem 2.1 (`PROVEN`), $L_{\text{WTM}} \subseteq R_2^{\text{WTM}}$ and $\text{flip}(L_{\text{BTM}}) \subseteq R_2^{\text{WTM}}$. By Theorem 1.3, every $z \in L_{\text{WTM}}$ satisfies $k_{\text{loc}}^{\text{WTM}}(z) \le 1$, so $L_{\text{WTM}} \subseteq R_2^{\text{WTM}} \cap \{k_{\text{loc}}^{\text{WTM}} \le 1\} = R_3^{\text{WTM}}$. By Theorem 1.3 and Lemma 2.1, every $y \in L_{\text{BTM}}$ satisfies $k_{\text{loc}}^{\text{WTM}}(\text{flip}(y)) = k_{\text{loc}}^{\text{BTM}}(y) \le 1$, so $\text{flip}(L_{\text{BTM}}) \subseteq R_3^{\text{WTM}}$. Applying $\text{flip}$ gives $L_{\text{BTM}} \subseteq \text{flip}(R_3^{\text{WTM}})$, whence $L = L_{\text{WTM}} \sqcup L_{\text{BTM}} \subseteq R_3^{\text{WTM}} \sqcup \text{flip}(R_3^{\text{WTM}}) = R_3$. All remaining set inclusions follow directly from the definitions in `SPEC_R3.md` §3.3. $\square$

---

## 3. Exactness of Two-King Conditioning, Symmetries, Fixed Attackers, Rays, and `B2` Decompositions (`PROVEN`)

### Lemma 3.1 (Exact Partition Over Valid $(s_k, s_K)$ Pairs and Fixed-Attacker Accounting)
Fix any WTM subcase $(\text{wc}, \text{bc}, \text{fixp})$ and (if $\text{fixp} = 1$) any of the 14 disjoint EP branches (`044` Lemma 3.1).
1. Every position $x \in R_0^{\text{WTM}}$ in this subcase/branch has a unique ordered king-square pair $(s_k(x), s_K(x))$ satisfying conditions 1–4 of `SPEC_R3.md` §4.1. Hence conditioning on $(s_k, s_K)$ partitions $R_S^{\text{WTM}}$ into pairwise-disjoint slices with zero overlap and zero omission.
2. For each valid $(s_k, s_K)$, the fixed Black pieces on $F_{\text{fix}}^B$ contribute exactly
   $$k_{\text{fix}}(s_K) = \mathbf{1}[k \in \text{bc} \land s_K \in \{g8, h7\}] + \mathbf{1}[q \in \text{bc} \land s_K \in \{a7, b8\}] + \mathbf{1}[\text{fixp} = 1 \land s_K \in \{(b_f - 1, 4), (b_f + 1, 4)\}] \in \{0, 1\}$$
   to $k_{\text{loc}}^{\text{WTM}}(x)$, because the only fixed Black pieces are `'k'` on $e8$ (excluded from $W_1 \cup W_2$ by `adjK`), `'r'` on $h8$ ($W_1^{-1}(h8) = \{g8, h7\}$), `'r'` on $a8$ ($W_1^{-1}(a8) = \{a7, b8\}$), and `'p'` on $(b_f, 5)$ ($W_{\text{pawn}}^{-1}((b_f, 5)) = \{(b_f - 1, 4), (b_f + 1, 4)\}$), and these three target sets are pairwise disjoint.
3. Because $F_{\text{occ}} = \{s_k, s_K\} \cup F_{\text{fix}}^W \cup F_{\text{fix}}^B \cup F_{\text{fix}}^{\text{emp}}$ is disjoint from the unfixed squares $\{0..63\} \setminus F_{\text{occ}}$,
   $$k_{\text{loc}}^{\text{WTM}}(x) = k_{\text{fix}}(s_K) + k_{\text{unfix}}(x),$$
   so $k_{\text{loc}}^{\text{WTM}}(x) \le 1 \iff k_{\text{unfix}}(x) \le 1 - k_{\text{fix}}(s_K)$. $\square$

### Lemma 3.2 (Exact L–R Reflection Symmetry on `case 000` — `1,806` Canonical Pairs)
Define left-right board reflection $\mu : \mathcal{D}_1^{\text{WTM}} \to \mathcal{D}_1^{\text{WTM}}$ by $\text{board}'(f, r) = \text{board}(7 - f, r)$ on `case 000` (`wc = -, bc = -, ep = -`). Then:
1. $\mu$ is an involution ($\mu^2 = \text{id}$) mapping $(s_k, s_K) \mapsto (\mu(s_k), \mu(s_K))$ with **zero fixed points** on the `3,612` valid pairs (since $7 - f_k = f_k$ has no integer solution in $\{0..7\}$), partitioning the `3,612` valid pairs into exactly **`1,806` orbits of size 2**, uniquely represented by $\{(s_k, s_K) : f_k \in \{0, 1, 2, 3\},\; \max(|f_K - f_k|, |r_K - r_k|) \ge 2\}$.
2. $\mu$ preserves every defining predicate of $R_{0B}^{\text{WTM}}, R_{0AB}^{\text{WTM}}, R_{1B}^{\text{WTM}}, R_3^{\text{WTM}}$ on `case 000`:
   - `adjK`, $O(x)$, `Mode A` $\text{minK}(x)$, C19 army feasibility (globally swapping light $\leftrightarrow$ dark swaps $w_{LB} \leftrightarrow w_{DB}$ and $b_{LB} \leftrightarrow b_{DB}$, leaving $W', B', c$ invariant), local NTM checks on $s_k$, and exact 8-ray distant NTM check count $K_{\text{far}}(x)$ (preserving $s_K$ ray truncation) are all preserved by `044` `SOUNDNESS_PROOF.md` §3.5;
   - $W_1(s_K) \mapsto W_1(\mu(s_K))$, $W_2(s_K) \mapsto W_2(\mu(s_K))$, $W_3(s_K) \mapsto W_3(\mu(s_K))$, and $W_{\text{pawn}}(s_K) = \{(f_K \pm 1, r_K + 1)\} \mapsto \{(7 - f_K \mp 1, r_K + 1)\} = W_{\text{pawn}}(\mu(s_K))$ with all piece types unchanged, hence $k_{\text{loc}}^{\text{WTM}}(\mu(x)) = k_{\text{loc}}^{\text{WTM}}(x)$.
3. Therefore for every $S \in \{0B, 0AB, 1B, 3\}$,
   $$|R_S^{\text{WTM}}(\text{case 000})| = 2 \sum_{\substack{f_k \in \{0..3\} \\ \max(|f_K - f_k|, |r_K - r_k|) \ge 2}} |R_S^{\text{WTM}}(\text{case 000};\, s_k, s_K)|.$$
   On `(-, -, EP)`, $\mu$ maps the union `Branch L ⊔ Branch R` of $b_f \in \{0..3\}$ bijectively onto `Branch L ⊔ Branch R` of $7 - b_f \in \{4..7\}$. On all 30 castling subcases ($\text{wc} \ne -$ or $\text{bc} \ne -$), no L–R symmetry is assumed. $\square$

### Lemma 3.3 (Exact 8-Ray Truncation by $s_K$ and Ray Inclusion-Exclusion on `case 000`)
Fix `case 000` and any valid pair $(s_k, s_K)$. For each compass ray $\vec{v}_r$ ($r \in \{0..7\}$) from $s_k$, let $L_r(s_k, s_K)$ be the ray length truncated strictly before $s_K$ (i.e., $d_K - 1$ if $s_K = s_k + d_K\vec{v}_r$ for some $d_K \ge 2$, else the board-edge length $L_r(s_k)$).
1. Because $\text{board}[s_K] = \text{'K'}$ is non-empty and not in $\{\text{'Q'}, \text{'R'}, \text{'B'}\}$, the first non-empty square encountered walking along ray $r$ from $s_k$ lies at distance $d \le d_K$, and if $d = d_K$ it is `'K'` (not a distant White checking slider). Thus ray $r$'s distant-check event is the exact disjoint union
   $$E_r = \bigsqcup_{d = 2}^{L_r(s_k, s_K)} \bigl(E_{r, d}^{(Q)} \sqcup E_{r, d}^{(T_r)}\bigr) \qquad (T_r = R \text{ for } r \le 3,\; T_r = B_c \text{ for } r \ge 4),$$
   which is empty whenever $L_r(s_k, s_K) < 2$ (i.e. $d_K = 2$ or $L_r(s_k) < 2$).
2. For any subset $A \subseteq \{0..7\}$ and choice of checking distances $\{d_r \in \{2..L_r(s_k, s_K)\} : r \in A\}$, the union mask $M = \bigsqcup_{r \in A} \{s_k + j\vec{v}_r : 1 \le j \le d_r\}$ is disjoint from $\{s_k, s_K\} \cup Z_3(s_k)$, fixes `'.'` on all interior ray squares and a White slider (`Q`/`R`/`B`) on each endpoint, hence contributes `0` to $k_{\text{loc}}^{\text{WTM}}(x)$ while removing $M$ from the free squares available to pawns and unfixed non-pawn pieces (including any overlap $M \cap A_{\text{loc}}(s_K)$).
3. Summing $\sum_{A \subseteq \{0..7\}} (-1)^{|A|} |U \cap \bigcap_{r \in A} E_r|$ over all $k = |A| \in \{0..8\}$ counts $\{x \in U : K_{\text{far}}(x) = 0\}$ **exactly** (zero Bonferroni overshoot), both for $U = R_{0B}^{\text{WTM}}(000; s_k, s_K)$ (giving $R_{1B}$) and for $U = R_{0AB}^{\text{WTM}}(000; s_k, s_K)$ (or equivalently via exact Mode-A subtraction $c \in \{1..5\}$, giving $R_3$). $\square$

### Theorem 3.4 (Two Orthogonal Exact Decompositions of the `B2` Predicate $k_{\text{loc}} \le 1$)
For any fixed `(subcase, ep_branch, s_k, s_K)`, ray mask $M$, and fixed valid pawn layout $P$ having exact unfixed close-range Black pawn attacker count $k_p(P) \in \{0, 1, 2\}$, let $r := 1 - k_{\text{fix}}(s_K) - k_p(P) \in \{-2, -1, 0, 1\}$ be the remaining close-range budget for unfixed non-pawn Black attackers $k_{\text{np}} = k_{\text{orth}} + k_{\text{diag}} + k_{\text{kn}} \in \{0..16\}$. Then BOTH of the following characterizations are mathematically exact:

1. **Direct Partition (`k_loc = 0` $\sqcup$ `k_loc = 1`):**
   - If $r < 0$: `0` valid completions.
   - If $r = 0$: $\mathbf{1}[k_{\text{np}} = 0]$ (forbid `'q'/'r'` on free $W_1$, `'q'/'b'` on free $W_2$, and `'n'` on free $W_3$).
   - If $r = 1$: $\mathbf{1}[k_{\text{np}} \le 1] = \mathbf{1}[k_{\text{np}} = 0] + \mathbf{1}[k_{\text{np}} = 1]$, where $\mathbf{1}[k_{\text{np}} = 1]$ is the pairwise-disjoint union over placing **exactly one** designated Black attacker (`'q'` or `'r'` on one free square of $W_1$, OR `'q'` or `'b'` on one free square of $W_2$, OR `'n'` on one free square of $W_3$) and forbidding ALL other close-range Black attackers on the remaining free squares of $W_1 \cup W_2 \cup W_3$.

2. **Exact Signed Local Inclusion-Exclusion Identity:**
   For every integer $k_{\text{np}} \ge 0$:
   - If $r = 0$:
     $$\mathbf{1}[k_{\text{np}} = 0] = \sum_{u = 0}^{k_{\text{np}}} (-1)^u \binom{k_{\text{np}}}{u}.$$
   - If $r = 1$:
     $$\mathbf{1}[k_{\text{np}} \le 1] = \sum_{u = 0}^{k_{\text{np}}} (-1)^{u - 1}(u - 1)\binom{k_{\text{np}}}{u} = \binom{k_{\text{np}}}{0} - \binom{k_{\text{np}}}{2} + 2\binom{k_{\text{np}}}{3} - 3\binom{k_{\text{np}}}{4} + \dots$$

*Proof of (2).* The $r = 0$ case is $(1 - 1)^{k_{\text{np}}} = \mathbf{1}[k_{\text{np}} = 0]$. For $r = 1$:
- At $k_{\text{np}} = 0$: $(-1)^{-1}(-1)\binom{0}{0} = 1$.
- At $k_{\text{np}} = 1$: $1 + 0 = 1$.
- For any $n = k_{\text{np}} \ge 2$:
  $$\sum_{u=0}^{n} (-1)^{u-1}(u - 1)\binom{n}{u} = -\sum_{u=1}^{n} (-1)^u u \binom{n}{u} + \sum_{u=0}^{n} (-1)^u \binom{n}{u} = n\sum_{u=1}^{n} (-1)^{u-1}\binom{n-1}{u-1} + (1 - 1)^n = n(1 - 1)^{n-1} + 0 = 0.$$
Summing over all non-pawn placements of any fixed army, $\binom{k_{\text{np}}}{u}$ counts the ways to select $u = u_1 + u_2 + u_3$ distinguished close-range Black attackers ($u_1$ in free $W_1$, $u_2$ in free $W_2$, $u_3$ in free $W_3$) while placing all remaining unfixed Black pieces freely on the remaining non-pawn squares, and simultaneously applying Signed IE (or direct zone placement) on White's $Z_1, Z_2, Z_3$ restrictions (with White's designated forbidden squares disjoint from Black's designated attacker squares on $Z_{\text{loc}}(s_k) \cap W_{\text{loc}}(s_K)$!). Therefore both decompositions evaluate the identical exact integer. $\square$

---

## 4. Exact 256-Bit Integer Arithmetic & Overflow Safety (`PROVEN`)

Zero floating-point arithmetic is permitted in any exact count. Every intermediate and final integer obeys strict power-of-two bounds well inside signed/unsigned 256-bit arithmetic (`u256`/`s256` with non-removable runtime overflow/borrow checks `HARD_CHECK`):
1. **Pawn DP totals:** At most $\sum_{w,b \le 8} \binom{48}{w}\binom{48-w}{b} < 2.9 \times 10^{16} < 2^{55} \ll 2^{64}$ distinct 8-file pawn placements.
2. **Unsigned totals and 8-ray $S_k$ orders:** Since $R_S \subseteq R_{\text{BC}}$ and $|R_{\text{BC}}| < 5.20 \times 10^{45} < 2^{152}$, every ray order satisfies $S_k \le \binom{8}{k} \cdot 5.20 \times 10^{45} \le 70 \times 5.20 \times 10^{45} < 3.65 \times 10^{47} < 2^{159}$.
3. **Signed Local IE worst-case partial magnitude:** Even summing absolute weights $|(-1)^{u-1}(u-1)|\binom{k_{\text{np}}}{u} \le 16 \cdot 2^{16} = 2^{20}$ on Black's 16 local squares and $2^{16}$ on White's 16 local squares (across $2^8$ ray subsets) bounds the worst-case signed intermediate magnitude by $< 2^{152 + 20 + 16 + 8} = 2^{196} \ll 2^{255}$ (leaving $> 59$ bits of signed headroom in `s256` and $> 96$ bits in `u256`). $\square$
