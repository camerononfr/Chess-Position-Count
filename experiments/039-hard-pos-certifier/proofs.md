# Formal Soundness Proofs — Hard-Position Illegality Certifier (Experiment 039)

All claims in this document are explicitly labeled **PROVEN**, **COMPUTED**, **ESTIMATED**, or **CONJECTURED** per `AGENTS.md`. Every rule implemented in [cert_engine.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/cert_engine.cpp) and independently re-checked in [verify_cert.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_cert.py) is a **general, position-independent theorem** under the exact D1 reachability definition (`DECISIONS.md`). Zero FENs or position-specific special cases exist anywhere in the tool.

---

## 0. Preliminaries, Notation & One-Sided Soundness Contract

### Definition (D1 Reachability — `DECISIONS.md`)
A 4-field FEN position $P = (B, \text{stm}, \text{castle}, \text{ep})$ is **legal (reachable)** iff there exists a finite sequence of legal chess moves (a *proof game*)
$$S_0 = P_0 \xrightarrow{m_1} P_1 \xrightarrow{m_2} \cdots \xrightarrow{m_T} P_T = P \qquad (T \ge 0)$$
starting from the standard initial position $S_0$, where:
- $B : \{0,\dots,63\} \to \{\varnothing\} \cup \{P,N,B,R,Q,K,p,n,b,r,q,k\}$ is the piece placement;
- $\text{stm} \in \{W, B\}$ is the side to move;
- $\text{castle} \subseteq \{K, Q, k, q\}$ encodes historical castling rights (a right holds iff the corresponding king and rook have never moved and the rook has never been captured);
- $\text{ep} \in \{\varnothing\} \cup \{a3,\dots,h3,a6,\dots,h6\}$ is non-empty iff the last move $m_T$ was a two-square pawn advance across square $\text{ep}$ **and** side $\text{stm}$ has at least one strictly legal en passant capture onto $\text{ep}$ (does not leave its own king in check).

We index squares by $(x, y) \in \{0,\dots,7\}^2$ where $x=0\dots 7$ corresponds to files $a\dots h$ and $y=0\dots 7$ corresponds to ranks $1\dots 8$. A square $(x,y)$ is **light** iff $(x+y) \equiv 1 \pmod 2$ and **dark** iff $(x+y) \equiv 0 \pmod 2$.

### Theorem 0.1 (One-Sided Soundness Contract) — **PROVEN**
*If `cert_engine` outputs verdict `ILLEGAL` for a 4-field FEN $P$, then $P$ is unreachable from $S_0$ under D1. Whenever any search budget (`maxNodes`, `maxKernels`, `maxRankBranches`, `maxRetroBranch`) is exceeded, or a surviving abstract witness is found, or $P = S_0$, the engine strictly outputs `UNKNOWN`.*

*Proof:* Follows directly from the conjunction of Theorems 0.2 through 7.1 below: Layers 0, 1, 2, and 3 only emit `ILLEGAL` when a complete refutation of all possible legal proof games $S_0 \to \dots \to P$ is constructed, and every budget truncation or surviving leaf returns `UNKNOWN` immediately (`cert_engine.cpp:2956-2961, 3359`). $\square$

### Theorem 0.2 (Permanent Obstacles `BLOCKED` and Dead Trapped Original Bishops) — **PROVEN**
In any legal proof game $S_0 = P_0 \to \dots \to P_T = P$:
1. **Unmoved pawns:** If $P$ has a White pawn on $(f, 1)$ (rank 2), that pawn MUST be the original White $f$-pawn and NEVER moved during $[0, T]$ (since pawns cannot move backward or sideways onto rank 2). Symmetrically, any Black pawn on $(f, 6)$ (rank 7) is the original Black $f$-pawn and occupies $(f, 6)$ for all $t \in [0, T]$. Define $\text{unmoved}[W][f] \iff B(f,1) = P$ and $\text{unmoved}[B][f] \iff B(f,6) = p$.
2. **Trapped original bishops:** The original White dark-squared bishop starts on $c1=(2,0)$ with sole legal move squares $\{b2, d2\}$. If both $\text{unmoved}[W][1]$ and $\text{unmoved}[W][3]$ hold, then $b2$ and $d2$ are occupied by White pawns for all $t \in [0, T]$, so the original $c1$ bishop can NEVER leave $c1$:
   - If $B(c1) = B$, then $c1$ is permanently occupied by that original bishop on $[0, T]$; we include $c1 \in \text{BLOCKED}$.
   - If $B(c1) \ne B$, then the original $c1$ bishop MUST have been captured on $c1$ by a Black **non-pawn** piece (no Black pawn can capture onto $c1$ since $b2, d2$ are permanently occupied by White pawns). We mark $\text{deadTrapB}[W][\text{DB}] = \text{true}$ and increment $\text{deadTrapCnt}[W]$.
   - Symmetrically for White's original $f1$ bishop (sealed by $e2, g2$), Black's $c8$ bishop (sealed by $b7, d7$), and Black's $f8$ bishop (sealed by $e7, g7$).
3. **Permanent `BLOCKED` set:** Every square $s \in \text{BLOCKED}$ (all unmoved pawns plus all surviving trapped original bishops) is occupied by the exact same unit for every ply $t \in \{0, \dots, T\}$. No other piece or pawn may ever occupy, land on, capture on, or slide through any $s \in \text{BLOCKED}$ at any ply.
4. **Pawn-capture budget:** For each color $c \in \{W, B\}$, at most $\text{maxCapsPawn}[c] = (16 - \text{tot}[c]) - \text{deadTrapCnt}[c]$ missing units of color $c$ can be captured by enemy **pawns** (since each dead trapped original bishop consumed a non-pawn capture of $c$).

*Proof:* Identical to `experiments/029-sound-prefilters/proofs.md` §1, verified against `cert_engine.cpp:365-410`. $\square$

### Definition (Sealed Promotion Squares `sealedPromSq`)
For $c = W$ and file $f \in \{0,\dots,7\}$, define
$$\text{sealedPromSq}[W][f] \iff \bigl(f = 0 \lor \text{unmoved}[B][f-1]\bigr) \land \bigl(f = 7 \lor \text{unmoved}[B][f+1]\bigr).$$
Symmetrically for $c = B$:
$$\text{sealedPromSq}[B][f] \iff \bigl(f = 0 \lor \text{unmoved}[W][f-1]\bigr) \land \bigl(f = 7 \lor \text{unmoved}[W][f+1]\bigr).$$

### Lemma 0.3 (Forced Straight Promotion for Sealed Rank-8/1 Bishops) — **PROVEN**
*Suppose $\text{sealedPromSq}[W][f]$ holds and $B(f, 7) = B$ (a surviving White bishop on rank 8). Then in every legal proof game reaching $P$:*
1. *No bishop can ever enter or leave $(f, 7)$ by moving (all diagonal neighbors $(f\pm 1, 6)$ are in $\text{BLOCKED}$).*
2. *White has no original bishop on rank 8, and no White pawn can capture-promote onto $(f, 7)$ (all capture-predecessor squares $(f\pm 1, 6)$ are in $\text{BLOCKED}$).*
3. *Therefore, the surviving White bishop on $(f, 7)$ MUST be created by a **straight pawn advance promotion** $(f, 6) \to (f, 7)=B$ at some ply $t_{\text{prom}} \in \{1,\dots,T\}$, occupies $(f, 7)$ for all $t \in [t_{\text{prom}}, T]$, and the promoting White pawn occupies $(f, 6)$ at ply $t_{\text{prom}} - 1$.*
4. *Furthermore, on any square $s = (f, 7)$ with $\text{sealedPromSq}[W][f]$, the number of **surviving** promoted White bishops originating on $s$ is at most $1$ if $B(s) = B$, and $0$ if $B(s) \ne B$.*

*Symmetrically for $c = B$ on rank 1 $(f, 0)$.*

*Proof:* Any bishop promoted on $s$ cannot leave $s$ because every diagonal neighbor of $s$ is in $\text{BLOCKED}$. Thus it either survives on $s$ at ply $T$ (yielding $B(s) = B$, at most 1 survivor) or is captured on $s$ before ply $T$ (0 survivors from that pawn). If $B(s) = B$, since $s$ is not an original White bishop square and cannot be entered diagonally or via capture-promotion from $(f\pm 1, 6) \in \text{BLOCKED}$, the sole remaining legal creation mechanism in chess is a quiet straight push $(f, 6) \to (f, 7)=B$. $\square$

---

## 1. Layer 0 — Static D1, N1, and N2 Invariants (`STATIC_D1`)

Implemented in `cert_engine.cpp:467-609` and independently re-implemented in `verify_cert.py:249-380`.

### Theorem 1.1 (Basic D1 Legality & N1 Bounds) — **PROVEN**
Every reachable position $P$ satisfies:
1. **D1 basic rules:** Exactly one White and one Black king (`D1_KING_COUNT`); no pawns on ranks 1 or 8 (`D1_PAWN_BACK_RANK`); castling rights require king and corresponding rook on home squares (`D1_CASTLE_PIECE`); Chebyshev king distance $\ge 2$ (`D1_ADJACENT_KINGS`); side not to move is not in check (`D1_NTM_IN_CHECK`); side to move is in at most double check (`D1_TRIPLE_CHECK`, since a single move can deliver at most one direct check and one discovered check); any non-empty $\text{ep}$ square satisfies exact D1 geometry and has at least one strictly legal EP capture (`D1_ILLEGAL_EP`).
2. **N1 Material, Promotion & Dead-Bishop Budget (`N1_MATERIAL_BUDGET`):** For each color $c$, $\text{tot}[c] \le 16$, $\text{maxCapsPawn}[c] \ge 0$, and the minimum required surviving promotions
   $$\text{minProm}_B[c][p] = \max\bigl(\text{reqSealedB}[c][p],\; \max(0, \text{cnt}[c][p] - o_p)\bigr) \quad (p \in \{\text{DB}, \text{LB}\}, \; o_p = 1 - [\text{deadTrapB}[c][p]])$$
   plus $\text{minProm}_{\text{other}}[c] = \max(0, Q_c-1) + \max(0, R_c-2) + \max(0, N_c-2)$ satisfies $\text{px}[c] = 8 - P_c - \text{minPromTot}[c] \ge 0$.
3. **N1 Sealed Home Bishop (`N1_SEALED_HOME_BISHOP`):** If $f \notin \{2, 5\}$ and $B(f, 0) = B$ while $\text{sealedPromSq}[B][f]$ holds, then a White bishop sits on a non-original rank-1 square whose diagonal neighbors $(f\pm 1, 1)$ are in $\text{BLOCKED}$ — impossible since White cannot promote on rank 1 and cannot move diagonally into $(f, 0)$. Symmetrically for Black bishops on $(f, 7)$ ($f \notin \{2,5\}$) when $\text{sealedPromSq}[W][f]$ holds.
4. **N1 C19 Opposing-File Event Bound (`N1_OPPOSING_EVENT_BOUND`):** By `CLAIMS.md` C19 (independently audited in `experiments/021-c19-independent-review`), letting $n_{\text{opp}}$ be the number of files in $P$ containing a White pawn strictly below a Black pawn,
   $$8 - n_{\text{opp}} \le \min(\text{px}[W], \text{maxCapsPawn}[W]) + \min(\text{px}[B], \text{maxCapsPawn}[B]) + \text{maxCapsPawn}[W] + \text{maxCapsPawn}[B].$$

*Proof:* Direct from Theorem 0.2, Lemma 0.3, and C19 (each missing pawn of color $c$ that does not promote is captured, at most $\min(\text{px}[c], \text{maxCapsPawn}[c])$ captured pawns plus $\text{maxCapsPawn}[c]$ pawn-captures). $\square$

### Theorem 1.2 (N2 Per-Color Static-Blocked Minimum-Capture Assignment `N2_PAWN_PROM_ASSIGN`) — **PROVEN**
For color $c \in \{W, B\}$, let $d_c(s, x, y)$ be the minimum number of diagonal steps (captures) needed for a pawn of color $c$ starting on $(s, y_{\text{start}})$ to reach $(x, y)$ without stepping on any square in $\text{BLOCKED}$ (computed by exact rank-by-rank DP, `cert_engine.cpp:526-552`). Form the demand items for color $c$:
- Each surviving pawn on $(x, y)$: cost $d_c(s, x, y)$ (or $0$ iff $s=x$, $\infty$ otherwise, when $y = y_{\text{start}}$).
- Each required sealed rank-8/1 bishop on $(f, y_{\text{prom}})$: cost $d_c(s, f, y_{\text{prom}})$ (by Lemma 0.3, it MUST promote on $(f, y_{\text{prom}})$).
- Each of the remaining $\text{minProm}_B[c][\text{DB}] - \text{reqSealedB}[c][\text{DB}]$ dark-squared bishops: cost $\min_{f : \neg\text{sealedPromSq}[c][f],\, \text{dark}(f,y_{\text{prom}})} d_c(s, f, y_{\text{prom}})$ (by Lemma 0.3(4), no extra surviving promoted bishop beyond `reqSealedB` can come from a sealed promotion square!).
- Symmetrically for remaining light-squared bishops and $\text{minProm}_{\text{other}}[c]$ non-bishop promotions (any non-`BLOCKED` $(f, y_{\text{prom}})$).

In any legal proof game, distinct surviving pawns and distinct surviving promoted pieces originate from **distinct** initial pawns $s \in \{0,\dots,7\}$, and each diagonal step consumes a distinct enemy unit captured by a pawn of color $c$. Hence the minimum-weight injective assignment (exact bitmask DP over $2^8$ subsets of $\{0,\dots,7\}$) MUST satisfy $\text{best} \le \text{maxCapsPawn}[1-c]$.

*Proof:* Each pawn trajectory in a legal game avoids all squares in $\text{BLOCKED}$ (Theorem 0.2) and cannot promote to a surviving unsealed bishop on a sealed promotion square (Lemma 0.3(4)), so its capture count is $\ge d_c(s, \cdot)$. Since the 8 initial pawns are distinct, the sum of their diagonal captures is bounded below by the minimum injective matching and bounded above by $\text{maxCapsPawn}[1-c]$. $\square$

---

## 2. Layer 1 — Direct Static Forced-Sealed-Promotion Routing (`FORCED_SEALED_PROM_ROUTING`)

Implemented in `cert_engine.cpp:614-705`, independently verified in `verify_cert.py:386-413`. Directly certifies `O4`, `O5`, and `O11` in $< 0.05\text{ ms}$.

### Theorem 2.1 (Sealed Promotion + Pre-Promotion Square Entry Obstruction) — **PROVEN**
*Let $c \in \{W, B\}$, $\bar c = 1-c$, $y_{\text{prom}} = 7$ (if $c=W$) or $0$ (if $c=B$), $y_{\text{pre}} = 6$ (resp. $1$), $y_{\text{step}} = 5$ (resp. $2$). Suppose for some file $f \in \{0,\dots,7\}$:*
1. $\text{sealedPromSq}[c][f]$ holds and $B(f, y_{\text{prom}})$ is a bishop of color $c$.
2. $\text{preSq} = (f, y_{\text{pre}})$ holds a surviving non-pawn piece $X$ (of either color, type $t_X \in \{Q,R,B,N,K\}$).
3. *For EVERY single-move neighbor $v \in N(t_X, \text{preSq})$ (the set of squares from which a piece of type $t_X$ can legally move to $\text{preSq}$ in one ply, i.e., adjacent orthogonal/diagonal squares for $R,B,Q,K$ or knight-jump squares for $N$), at least one of the following holds:*
   - **(a) `BLOCKED`:** $v \in \text{BLOCKED}$;
   - **(b) `SEALED_PROM_SQUARE`:** $v = \text{psq} = (f, y_{\text{prom}})$;
   - **(c) `ONE_STEP_HOME_PAWN_BEFORE_PROM`:** $v = (v_x, y_{\text{step}})$ holds a surviving pawn of color $\bar c$, AND $\text{preSq}$ is the **unique** home-rank square $(u_x, y_{\text{pre}})$ with $|u_x - v_x| \le 1$ that is NOT in $\text{unmoved}[\bar c]$.

*Then $P$ is unreachable from $S_0$ under D1.*

*Proof:*
- By Lemma 0.3, the bishop on $\text{psq}$ was created by a straight pawn promotion $\text{preSq} \to \text{psq}$ at some ply $t_{\text{prom}} \ge 1$. Hence the promoting pawn occupied $\text{preSq}$ at ply $t_{\text{prom}} - 1$, and the bishop occupies $\text{psq}$ for all $t \in [t_{\text{prom}}, T]$.
- Because $X$ is a surviving **non-pawn** piece occupying $\text{preSq}$ at ply $T$ and $\text{preSq}$ was occupied by a pawn at ply $t_{\text{prom}} - 1$, $X$ could not have remained on $\text{preSq}$ from ply $0$, nor could $X$ be created by promotion on $\text{preSq}$ (since $y_{\text{pre}} \in \{1, 6\}$ is never a promotion rank for either color). Nor can castling move a piece onto rank 2 or rank 7. Therefore $X$ MUST enter $\text{preSq}$ via a standard legal move of type $t_X$ at some ply $t_{\text{arr}} \in (t_{\text{prom}}, T]$.
- The final step of that move into $\text{preSq}$ must originate from or pass through some $v \in N(t_X, \text{preSq})$ at ply $t_{\text{arr}} - 1 \in [t_{\text{prom}}, T-1]$ (for sliding pieces $R,B,Q$, any move from a distant square along a ray into $\text{preSq}$ requires the adjacent square $v \in N(t_X, \text{preSq})$ along that ray to be empty at ply $t_{\text{arr}} - 1$; for $N, K$, $v$ is the departure square itself, which must contain $X$ at $t_{\text{arr}} - 1$). Thus $v$ cannot be occupied by any unit other than $X$ at ply $t_{\text{arr}} - 1 \in [t_{\text{prom}}, T-1]$.
- We show every $v \in N(t_X, \text{preSq})$ IS occupied by a non-$X$ unit throughout $[t_{\text{prom}}, T]$:
  - Case (a): $v \in \text{BLOCKED}$ is occupied by an unmoved pawn or trapped original bishop throughout $[0, T] \supseteq [t_{\text{prom}}, T]$.
  - Case (b): $v = \text{psq}$ is occupied by the sealed promoted bishop throughout $[t_{\text{prom}}, T]$.
  - Case (c): Any pawn of color $\bar c$ reaching rank $y_{\text{step}}$ (1 rank from its home rank $y_{\text{pre}}$) MUST arrive directly from $(u_x, y_{\text{pre}})$ with $|u_x - v_x| \le 1$ in a single ply $t_v$ (either a 1-step push or a 1-step capture from its home rank), and since it survives on $v$ at ply $T$ and pawns cannot move backward, it occupies $(u_x, y_{\text{pre}})$ on $[0, t_v - 1]$ and occupies $v$ permanently on $[t_v, T]$. Because every other $(u_x, y_{\text{pre}})$ with $|u_x - v_x| \le 1$ is permanently occupied by an unmoved pawn of color $\bar c$, the pawn on $v$ MUST be the original $\bar c$-pawn from $\text{preSq}$. Therefore $\text{preSq}$ is occupied by this $\bar c$-pawn on $[0, t_v - 1]$. Since the $c$-pawn occupies $\text{preSq}$ at ply $t_{\text{prom}} - 1$, we must have $t_v \le t_{\text{prom}} - 1 < t_{\text{prom}}$. Hence $v$ is permanently occupied by this $\bar c$-pawn throughout $[t_v, T] \supseteq [t_{\text{prom}}, T]$.
- Thus no $v \in N(t_X, \text{preSq})$ is available at ply $t_{\text{arr}} - 1$, contradicting the entry of $X$ into $\text{preSq}$. $\square$

---

## 3. Layer 2A — Clean-Room Exhaustive Proof-Kernel Enumeration

Implemented in `cert_engine.cpp:2170-2951` and independently re-implemented in `verify_cert.py:772-1834`.

### 3.1 Exact Abstraction Map $\Phi$ from Legal Games to ProofKernel Leaves
Consider any legal proof game $G = (P_0 \xrightarrow{m_1} \dots \xrightarrow{m_T} P_T = P)$ with exact total captures $\text{caps} = (16 - \text{tot}[W]) + (16 - \text{tot}[B])$. We track the exact identity of all 16 initial pawns $\text{pid} \in \{0,\dots,7\}$ ($W_a\dots W_h$) and $\{8,\dots,15\}$ ($B_a\dots B_h$) in bottom-to-top rank order on each file $f \in \{0,\dots,7\}$ (`ColState cols[8]`, capacity `ids[16]` with 17-bit `uint32_t colorCode()` so up to all 16 pawns can occupy a single column without truncation), together with per-color non-pawn and pawn piece counts `pieceCnt[c][0..5]`.

### Theorem 3.1 (Soundness & Completeness of the 7-Move ProofKernel Generator) — **PROVEN**
*Every legal proof game $G : S_0 \to P$ maps to at least one complete leaf enumerated by `PKSearchState::dfs()` (assuming search does not hit `maxNodes`/`maxKernels`).*

*Proof:* Starting from the chronological sequence of all `caps` capture moves in $G$, classify every capture move $m$ as follows:
1. **Forced dead-trapped original bishop captures:** By Theorem 0.2, each `deadTrapB[c][b]` bishop is captured by an enemy non-pawn piece (`PK_PCXPC`); we deduct these captures up front (`cert_engine.cpp:2255-2266`) and record them in `forcedDeadMoves`.
2. **All remaining `PK_PCXPC` (non-pawn piece captures non-pawn piece, where the victim is NOT a forward-promoted pawn):** These moves do not alter any pawn column `cols[0..7]`. Moving all such `PK_PCXPC` events to the end of the abstract move list in canonical non-decreasing order of `color * 5 + taken` preserves the exact final `pieceCnt` and every non-`PK_PCXPC` column transition, PROVIDED that:
   - Any piece created by a capture-promotion (`PXPC_PROM`/`PXPROMP_PROM`) and later captured by `PK_PCXPC` is counted in `pieceCnt[c][prom]` before `PK_PCXPC` executes — true because `PK_PCXPC` is placed AFTER all non-`PK_PCXPC` moves!
   - Any piece created by a **forward promotion** and later captured by a **non-pawn piece** is NOT placed in `PK_PCXPC`, because a forward promotion is not executed until the leaf — instead, it is represented by `PK_PCXP` (item 6 below)!
   - Downstream leaf checks (`checkSpaceTimeOnDomains`) NEVER assume that `PK_PCXPC` occurred chronologically after non-`PK_PCXPC` moves (verified explicitly in §5 and §6: `kl.pxpCount` is used ONLY as an upper bound `remCaps` on captures of type `pt`, or for `== 0` in Lemma L6!).
3. **Pawn captures pawn (`PK_PXP`):** Removes victim `vpid` from `cols[toFile][toIdx]` and replaces it with mover `mpid` from `cols[fromFile][fromIdx]`, where $| \text{toFile} - \text{fromFile} | = 1$. Valid for BOTH regular pawn captures and **en passant captures**: in an EP capture on rank 5/4, the mover lands immediately ahead of the captured pawn's square, occupying the exact same relative column slot `toIdx` that the captured pawn vacated (no other pawn can stand between the captured pawn's rank 5/4 and the landing rank 6/3, because the landing square is empty!).
4. **Pawn captures non-pawn piece (`PK_PXPC` & `PK_PXPC_PROM`):**
   - Non-promoting (`PK_PXPC`): removes `mpid` from `cols[fromFile]` and inserts it into `cols[toFile]` (capacity `< 16`) at any slot `ins` not violating unmoved pawns (`canInsertColIdx`).
   - Capture-promoting (`PK_PXPC_PROM`): requires `(fromFile, preY) \notin \text{BLOCKED}`, `canPromCap[c][toFile]` (`(toFile, promY) \notin \text{BLOCKED}`), victim bishop color matching `promSq` parity, and promoted bishop color matching `promSq` parity (all 5 piece types `Q,R,DB,LB,N` enumerated, covering all underpromotions!).
   - **Pre-promotions (`nPreProms`) kept in `cols[fromFile]`:** At the ply of `PK_PXPC_PROM`, mover `mpid` must stand on `(fromFile, preY)` (rank 7 for $W$, rank 2 for $B$). Therefore NO other pawn may stand strictly ahead of `mpid` on `fromFile` at that ply! Any pawn ahead of `mpid` in `cols[fromFile]` that was already captured earlier was already removed by an earlier capture event in the chronological non-`PK_PCXPC` list. Thus every pawn still ahead of `mpid` in `cols[fromFile]` MUST be a same-color pawn that forward-promoted on `fromFile` BEFORE this capture-promotion (requiring `canPromFwd[c][fromFile]`). Crucially, we **keep** those `nPreProms` pawns at the tip of `cols[fromFile]` (we remove ONLY `mpid`) so that (a) if any such pre-promoted pawn is captured at a later chronological step by `PK_PXPROMP`, `PK_PXPROMP_PROM`, or `PK_PCXP`, it remains in `cols[fromFile]` ready to be popped at its exact capture step, AND (b) if it survives to the leaf, it is counted as a normal leaf forward promotion and receives the exact precedence edge `L2_PREPROM_BEFORE_CAP` ($\text{prom} < \text{cap}_i$) plus rank fixation $y(\text{pre}_i) = y_{\text{prom}}$!
5. **Pawn captures forward-promoted enemy pawn (`PK_PXPROMP` & `PK_PXPROMP_PROM`):**
   - If a pawn captures an enemy piece that originated from a **forward promotion** on some file `pf` (with `canPromFwd[oc][pf]`), that enemy pawn MUST belong to the extreme same-color `oc` run of `cols[pf]` (i.e., `oidx` is a movable `oc` pawn such that every pawn strictly ahead of `oidx` on `cols[pf]` is also of color `oc`): no enemy pawn can stand ahead of a forward-promoted `oc` pawn on `pf`, whereas multiple same-color `oc` pawns can forward-promote on `pf` in different orders and share rank 8/1 (`y1 == y2 == 7` or `0`), allowing a later-entering `oc` pawn (below an earlier surviving `oc` promoter in `cols[pf]`) to be the one captured!
   - **No C12 tie bug & full `otherPromIdx` enumeration:** Unlike `texel`'s `proofkernel.cpp` (which caused `CLAIMS.md` C12), we enumerate **every** valid file `pf` in `0..7` AND **every** movable `oidx` in the extreme `oc` run of `cols[pf]` (recording `otherPromIdx` in `PkMove` and adjusting `effIdx = idx - [pf == f && oidx < idx]` and `effNN = ncol.n - [pf == nf]` with capacity `< 16`). Note this incurs zero extra branching whenever only one `oc` pawn sits at the tip of `cols[pf]`.
   - Note: if the enemy pawn instead promoted via capture-promotion, it already entered `pieceCnt[oc][prom]` via `PXPC_PROM`/`PXPROMP_PROM`, so capturing it is already covered by `PK_PXPC`/`PK_PXPC_PROM`!
6. **Non-pawn piece captures pawn OR forward-promoted pawn (`PK_PCXP`):**
   - Removes any movable pawn `vpid` from `cols[f][idx]` (`canMoveColIdx(f, idx)`), decrementing `pieceCnt[oc][PT_P]`.
   - Soundly covers **both** (i) a piece capturing a pawn on ranks 2–7 AND (ii) a pawn forward-promoting on file `f` and later being captured by a piece! Because `PK_PCXP` does NOT restrict the victim to remain below rank 8/1 (`baseDomForPawn` explicitly adds the promotion rank bit `1 << 7` / `1 << 0` whenever `canPromFwd[oc][f]` holds), any forward-promoted-then-piece-captured pawn is faithfully represented in the exact chronological slot of its capture!
   - Even if $p_1$ forward-promotes on file `f` at $t_1$ and another pawn enters `f` below $p_1$ before $p_1$ is captured at $t_2 > t_1$, `p_1` stays strictly above any unpromoted enemy pawn (`y_enemy <= 6 < 7 = y(p_1)` for $W$) and shares rank 8/1 with same-color promoters (`colOrders` allows $y_1 = y_2 = 7/0$), and `PK_PCXP` allows popping ANY movable `idx` in `cols[f]`.
7. **Unmoved pawns never move or get displaced (`canMoveColIdx`, `canInsertColIdx`):** By Theorem 0.2, an unmoved White pawn on `(f, 1)` remains at index `0` of `cols[f]` forever, and an unmoved Black pawn on `(f, 6)` remains at index `n-1` of `cols[f]` forever; no other pawn can ever occupy a rank below rank 2 (resp. above rank 7) on `f` while it stays unmoved.
8. **Leaf completeness (`evaluateLeaf`):** When `remainingMoves == 0`, all remaining pawns in `cols[f]` (including any surviving `nPreProms` pawns, which stayed at the tip of `cols[f]`) either match the goal pawns `gColColor[f]` in exact order (`offs[f] .. offs[f]+gn-1`) or forward-promote off the bottom (`0..offs[f]-1`, all movable Black pawns, requiring `canPromFwd[B][f]`) or top (`offs[f]+gn..n-1`, all movable White pawns, requiring `canPromFwd[W][f]`). Total surviving forward promotions must equal exact missing non-pawns `needTot`, dark/light bishop promotion capacities (capped by Lemma 0.3(4) on `sealedPromSq`) must meet `needDB`/`needLB`, and every `sealedPromSq[c][f]` holding a bishop of color `c` must receive $\ge 1$ forward promotion (Lemma 0.3(3)).

Therefore every legal proof game $G$ maps to a valid leaf evaluated by `evaluateLeaf()`. $\square$

### Theorem 3.2 (Soundness of Every Mid-Search Pruning Rule in `goalPossible()` & `htNoKernel`) — **PROVEN**
Every pruning check in `goalPossible()` and `htNoKernel` is a necessary condition for the subtree to contain a valid ProofKernel leaf:

1. **Greedy adjacent-pair incomplete-file cover (`minM <= remainingMoves`):**
   Let $I = \{f \in \{0,\dots,7\} : \text{findCompleteOffset}(f) < 0\}$ be the set of currently incomplete files.
   - *Claim:* Removing ANY movable `oc` pawn `oidx` in the extreme `oc` run of `cols[pf]` (all pawns ahead of `oidx` on `pf` are of color `oc`, with `canPromFwd[oc][pf]` and `canMoveColIdx(pf, oidx)`) during `PK_PXPROMP`/`PK_PXPROMP_PROM` can **never** turn an incomplete file `pf` into a complete file!
   - *Proof:* Suppose $oc = W$, so `col[oidx .. n-1]` are ALL White, `canPromFwd[W][pf]` is true, and `canMoveColIdx(pf, oidx)` is true. Suppose after deleting `col[oidx]`, the shortened column `col'` has a valid `complete_offset` $o' \ge 0$, matching `goalCol[pf]` at `col'[o' .. o'+gn-1]` with only movable White pawns in `col'[o'+gn .. n-2]`.
     - If $o' + gn \le \text{oidx}$: in the original `col`, offset $o = o'$ matches `goalCol[pf]` at `col[o..o+gn-1]`, has the identical Black prefix, and adds movable White pawn `col[oidx]` to the White suffix — so `col` was ALREADY complete!
     - If $o' \le \text{oidx} < o' + gn$: every element of `col[oidx .. n-1]` is White, so the suffix of `goalCol[pf]` from index `oidx` onward consists exclusively of White pawns (`k` White pawns), followed by White pawns in `col'[o'+gn .. n-2]`. In the original `col`, `col[oidx .. n-1]` is simply `k+1` White pawns, so offset $o = o'$ STILL matches `goalCol[pf]` identically at `col[o'..o'+gn-1]` and its White suffix `col[o'+gn .. n-1]` consists only of movable White pawns (since $o'+gn > \text{oidx} \ge 0 \implies o'+gn \ge 1$, never index `0`) — so `col` was ALREADY complete!
     - Finally, $\text{oidx} < o'$ is impossible because $o' > \text{oidx}$ would place White pawn `col[oidx+1]` inside the all-Black prefix `col'[0 .. o'-1]`!
     - Symmetrically for $oc = B$ (`col[0..oidx]` all Black; shift $o = o' + 1$).
   - Consequently, any single ProofKernel move changes the completeness of AT MOST two **adjacent** files (`fromFile` and `toFile = fromFile ± 1`). Therefore any sequence completing all files in $I$ requires at least the greedy adjacent-pair cover size `minM` moves! (And when `onlyPxP` is true, `PK_PCXPC` modifies 0 files, so `minM == 0` is required.)

2. **Spare pawns & excess non-pawns:** For each color $c$, surviving missing non-pawns `sum max(0, goalCnt[c][t] - pieceCnt[c][t])` must be supplied by current pawns `pieceCnt[c][PT_P] - goalCnt[c][PT_P]`, so `spare[c] >= 0`. Excess non-pawns `excNonP[c] = sum max(0, pieceCnt[c][t] - goalCnt[c][t])` must be captured within `remainingCaps[c]`, so `excNonP[c] <= remainingCaps[c]`, and at most `dRem[c] = min(spare[c], remainingCaps[c] - excNonP[c])` remaining pawns of color $c$ can still be captured (as pawns or promoted-then-captured pawns).

3. **Mid-search C19 opposing-file potential bound (`oMustDrop <= remainingMoves + dRem[W] + dRem[B]`):**
   Let $S = \{f : \neg\text{goalHasOpp}[f]\}$ and $O_S$ be the number of files $f \in S$ currently containing a White pawn below a Black pawn. At any valid leaf, $O_S = 0$ (since forward promotions only pop bottom Black pawns and top White pawns, which can never eliminate a White-below-Black pair!). In any remaining move:
   - `PK_PCXPC` changes $O_S$ by $0$.
   - `PK_PCXP` removes 1 pawn (consuming 1 unit of $d_{\text{rem}}$) and drops $O_S$ by $\le 1$.
   - `PK_PXPC` / `PK_PXPC_PROM` moves 1 pawn off `fromFile` (dropping $O_S$ by $\le 1$) and consumes 1 of `remainingMoves`.
   - `PK_PXP` / `PK_PXPROMP` / `PK_PXPROMP_PROM` moves 1 pawn off `fromFile` AND removes 1 enemy pawn (consuming 1 of `remainingMoves` AND 1 unit of $d_{\text{rem}}$), dropping $O_S$ by $\le 2$.
   Summing over all remaining moves gives $O_S \le \text{remainingMoves} + d_{\text{rem}}[W] + d_{\text{rem}}[B]$ (and $O_S = 0$ if `onlyPxP`).

4. **Per-color file-distance and bishop-color bound:**
   - For each file $f$ with deficit $\text{diff}[f] = \text{gColCnt}[c][f] - \text{cols}[f].\text{countColor}(c) > 0$, each deficit unit must travel from some surplus file $f'$ ($\text{diff}[f'] < 0$), costing $\ge \min_{f':\text{diff}[f']<0} |f - f'|$ captures of $\bar c$; summing over deficit files lower-bounds `remainingCaps[1-c]`.
   - For bishop square parity $b \in \{\text{DB}, \text{LB}\}$, let $\text{need}_b = \max(0, \text{goalCnt}[c][b] - \text{pieceCnt}[c][b])$. Every needed surviving bishop of parity $b$ arises either from a future capture-promotion (costing $\ge 1$ capture of $\bar c$) or from a forward promotion on a file $f$ with `canPromFwd[c][f]` and prom-square parity $b$ (recall all uncaptured forward-promoting pawns remain in `cols[f]`). On each such file $f$, let $S_{\text{fwd}}(f)$ be the surviving bishops forward-promoted on $f$ and $m_f$ be the total leaf forward-promotions on $f$. By Lemma 0.3(4), $S_{\text{fwd}}(f) \le \text{cap}_f$ ($\text{cap}_f \in \{0,1\}$ if `sealedPromSq[c][f]`, else $\infty$), and $S_{\text{fwd}}(f) \le m_f$. Moreover, file $f$ needs at least $\max(0, m_f + \text{diff}[f])$ pawns of color $c$ to enter $f$ via distinct captures of $\bar c$. Since $\max(0, m_f + \text{diff}[f]) \ge S_{\text{fwd}}(f) - \min(\text{cap}_f, \max(0, -\text{diff}[f]))$, summing over files of parity $b$ proves:
     $$\text{remainingCaps}[1-c] \ge \text{need}_b - \sum_{f \in F_b} \min\bigl(\text{cap}_f,\; \max(0, -\text{diff}[f])\bigr).$$

5. **Soundness of exact collision-free `htNoKernel` memoization:**
   A search state is inserted into `htNoKernel` **ONLY** when its entire subtree yields `0` valid ProofKernel leaves (`anyValidKernel == false`). Because all uncaptured pawns remain in `cols[0..7]`, whether a state can reach ANY valid ProofKernel leaf depends **solely** on the exact tuple `(colCode[0..7], pieceCnt[0..1][0..5], onlyPxP, lastPxPKey, remainingMoves)` (note `remainingCaps[c]` is uniquely determined by $\sum_t \text{pieceCnt}[c][t]$). Both C++ (`ExactStateKey` with zero-padded `memcmp` equality) and `verify_cert.py` (exact Python tuple key) use **100% collision-free exact state equality**. **Crucially**, states that yield $\ge 1$ refuted leaf are NEVER memoized, because Space-Time refutation depends on specific pawn IDs and prior move history! $\square$

---

## 4. Layer 2B — Exact 8-Bit Bitmask Rank-CSP & Selective Case Splitting

Implemented in `cert_engine.cpp:816-1084, 2087-2165`, independently verified in `verify_cert.py:882-1034, 1525-1565`.

### Theorem 4.1 (Rank-CSP Soundness `RANK_CSP_UNSAT` & `CASE_SPLIT_RANKS`) — **PROVEN**
For a fixed ProofKernel leaf with chronological non-`PK_PCXPC` events $i = 0,\dots,E-1$:
- For every pawn $\text{pid}$ present on a touched file (`fromFile`, `toFile`, `otherPromFile`) immediately before event $i$, let $y(\text{pid}, \text{pre}_i) \in \{0,\dots,7\}$ denote its exact rank immediately before ply $t_i$ (using $y=7$ for $W$ / $y=0$ for $B$ if it has already forward-promoted). Similarly, let $y(\text{pid}, \text{post}_i)$ denote the mover's exact rank immediately after ply $t_i$.
- Every legal realization of the leaf satisfies:
  1. **Start & Goal:** $y(\text{pid}, \text{start}) = 1$ ($W$) or $6$ ($B$); unmoved pawns are fixed to home rank forever; surviving goal pawns satisfy $y(\text{pid}, \text{end}) = y_{\text{goal}}(\text{pid})$; leaf forward-promoting pawns satisfy $y(\text{pid}, \text{end}) = 7$ ($W$) or $0$ ($B$).
  2. **Monotonicity (`monoCons`):** Along each pawn's variable chain, ranks are non-decreasing for White ($y_1 \le y_2$) and non-increasing for Black ($y_1 \ge y_2$).
  3. **Diagonal capture step (`eqSteps`):** For every pawn capture event $i$, $y(\text{mover}, \text{post}_i) = y(\text{mover}, \text{pre}_i) \pm 1$. Non-promoting captures land on ranks $2\dots 7$ ($W$: $y \in \{2..6\}$, $B$: $y \in \{1..5\}$) avoiding `BLOCKED`; bishop-victim `PK_PXPC` captures land ONLY on squares of the captured bishop's exact square color; capture-promotions leave from rank $7$ ($W$) / $2$ ($B$) and land on rank $8$ / $1$; `otherPromId` and `nPreProms` pawns ahead of the mover on `fromFile` must already be on rank $8$/$1$.
  4. **EP-safe `PK_PXP` relation (`pxpCons`):** For `PK_PXP`, either $y_{\text{to}} = y_{\text{vic}}$ (standard capture) **or** en passant: `priorCaps[victim] == 0` AND $(c = W, y_{\text{to}} = 5, y_{\text{vic}} = 4)$ OR $(c = B, y_{\text{to}} = 2, y_{\text{vic}} = 3)$. (A pawn captured en passant must just have double-pushed from its home rank, hence can have made 0 prior captures!)
  5. **Column ordering (`colOrders`):** Adjacent pawns $(p_1, p_2)$ on any touched file immediately before step $i$ (and immediately after step $i$ on `toFile`, where bystanders did not move on ply $t_i$ so they share `preVar[i]`) satisfy either $y(p_1) < y(p_2)$, OR both are same-color pawns already promoted on rank $8$ ($y_1=y_2=7$, both $W$) or rank $1$ ($y_1=y_2=0$, both $B$).
  6. **Soundness for `PK_PCXP` & `PK_PXPROMP`/`PK_PXPROMP_PROM` victims:** Whenever a pawn `pid` is captured by `PK_PCXP` on `toFile == fileNow` OR captured as a forward-promoted piece (`isOtherPromVictim`) on `otherPromFile == fileNow` with `canFwdPromFile(c, fileNow)`, its domain at all earlier bystander events (`allowPromState == true`) explicitly includes the promotion rank `1 << 7` ($W$) or `1 << 0` ($B$) (`baseDomForPawn`), covering pawns that forward-promoted before later events on that file!

Fixed-point arc consistency (`propagate`) removes only domain values with zero support in some constraint; thus an empty domain proves the kernel leaf has NO realization (`RANK_CSP_UNSAT`). Likewise, selective case splitting (`checkLeafWithRankSplit`) partitions a variable's domain $D(v) = \{y_1,\dots,y_k\}$ into the exact disjunction $\bigvee_{j=1}^k (v = y_j)$ and returns `CASE_SPLIT_RANKS` ONLY when **every** branch is refuted. $\square$

---

## 5. Layer 2C — Space-Time Precedence DAG (`L1–L7`, `TEMPORAL_CYCLE`)

Implemented in `cert_engine.cpp:1089-1726`, independently verified in `verify_cert.py:1037-1305`.

### Formal Model
Given a ProofKernel leaf and propagated rank domains $D(\cdot)$, assign every event $e \in V$ an integer ply timestamp $\tau(e) \in \{0, 1, \dots, T\}$ in any legal realization $G$. A directed edge $(u, v, w)$ represents $\tau(u) \le \tau(v)$ ($w=0$) or $\tau(u) < \tau(v)$ ($w=1$).

### Theorem 5.1 (Soundness of Precedence Lemmas L1–L7 and Cycle Refutation) — **PROVEN**
Every edge inserted into `SpaceTimeDAG` holds in every legal realization $G$ consistent with the leaf and domains $D(\cdot)$:

- **L1 (Game Endpoints & Kernel Order):** $\tau(\text{START}) = 0 \le \tau(\text{END}) = T$, and $0 < \tau(\text{cap}_0) < \tau(\text{cap}_1) < \dots < \tau(\text{cap}_{E-1}) \le T$ (the non-`PK_PCXPC` events are distinct plies in chronological order).
- **L2 (Pawn Departure, Arrival, Promotion & Occupancy Tables):**
  For every non-unmoved pawn $\text{pid}$ on home square $h = (f_0, y_h)$:
  - $\text{leave}(\text{pid})$ is the exact ply when $\text{pid}$ first vacates $h$. Thus $h$ is occupied by $\text{pid}$ on $[0, \text{leave}(\text{pid}) - 1]$ (`occUntil[h]`).
  - If $\text{pid}$ survives on goal square $g$, $\text{arrive}(\text{pid})$ is the exact ply when $\text{pid}$ enters $g$ (pawns cannot revisit a rank). Thus $g$ is occupied by $\text{pid}$ on $[\text{arrive}(\text{pid}), T]$ (`occFrom[g]`).
  - If `firstEv` is the first non-`PK_PCXPC` event involving $\text{pid}$: if $D(\text{pre}) = \{y_h\}$ then $\text{leave} = \text{cap}_{\text{first}}$; if strictly beyond $y_h$ then $\text{leave} < \text{cap}_{\text{first}}$; else $\text{leave} \le \text{cap}_{\text{first}}$.
  - If $\text{pid}$ reaches goal square $g$: if $|y_g - y_h| = 1$ (1-step pawn), $\text{leave} = \text{arrive}$ (exact equality!); if $|y_g - y_h| = 2$ with 0 pawn captures, $\text{leave} \le \text{arrive}$ (**double-push safe**!); otherwise $\text{leave} < \text{arrive}$.
  - If $\text{pid}$ promotes: $\text{leave} < \text{prom}$; for leaf/pre forward promotions, $\text{cap}_e < \text{prom}$ for every capture $e$ made by $\text{pid}$; for `preProms`, $\text{prom} < \text{cap}_{\text{beforeEventIdx}}$.
  - Linking `arrive(pid)` to its last capture `lastEv`: if $D(\text{post}) = \{y_g\}$ then $\text{cap}_{\text{last}} = \text{arrive}$; if strictly before $y_g$ then $\text{cap}_{\text{last}} < \text{arrive}$; else $\text{cap}_{\text{last}} \le \text{arrive}$.
- **L3 (Same-File Bystander Status at Touched Events):**
  At step $i$, if bystander $\text{pid}$ has $D(\text{pre}_i) = \{y_h\}$ with no prior captures before $i$, then $\text{pid}$ is still on $h$ at ply $\text{cap}_i$, forcing $\text{cap}_i < \text{leave}(\text{pid})$. If $D(\text{pre}_i) = \{y_g\}$ with no captures after $i$, then $\text{pid}$ already reached $g$ before ply $\text{cap}_i$, forcing $\text{arrive}(\text{pid}) < \text{cap}_i$. Similarly for forward-promoting bystanders: $D(\text{pre}_i) = \{y_{\text{prom}}\}$ forces $\text{prom} < \text{cap}_i$, while $D(\text{pre}_i)$ strictly before $y_{\text{prom}}$ forces $\text{cap}_i < \text{prom}$.
- **L4 (Pawn Passage & Double-Push Safety):**
  Along any contiguous same-file segment of $\text{pid}$ between anchor $A$ and anchor $B$, $\text{pid}$ must traverse every intermediate square $s = (f, y)$ strictly between $A$'s furthest possible rank and $B$'s earliest possible rank:
  - **Double-push skippable square** ($y = 2$ for $W$ or $y = 5$ for $B$ on the pawn's home file $f = \text{pid} \bmod 8$ whenever anchor $A$'s domain still permits the home rank $y_h$): Even if $\text{pid}$ double-pushes over $s$ after anchor $A$, chess rules require $s$ to be **empty** at the ply $\text{pass}(\text{pid}, s)$ of crossing! Thus every initial occupant of $s$ (`occUntil[s]`) must vacate strictly before $\text{pass}$, and every permanent occupant (`occFrom[s]`) can arrive only strictly after $\text{pass}$.
  - **Non-skippable square $s$** with next square $s' = (f, y+\text{dir})$: Because double pushes only occur from home rank, $\text{pid}$ MUST physically stand on $s$ and step $s \to s'$ at a single ply $\text{step}(\text{pid}, s \to s')$ with $\tau(A) < \text{step} \le \tau(B)$ (with $\le$ whenever $s'$ reaches the end-anchor rank of `arrive(pid)` OR `prom(pid)`, since `step(f7->f8)` IS the promotion ply `evProm[pid]`, and strict $<$ otherwise). Hence every `occUntil[s]` AND every `occUntil[s']` must vacate strictly before $\text{step}$, and every `occFrom[s]` can arrive only strictly after $\text{step}$.
- **L5 (Capture/Pre-Promotion/Promotion Square Occupancy):**
  For any surviving non-pawn, non-`BLOCKED` piece $X$ on $s$, let $\text{arr}(X, s)$ be the ply of $X$'s final arrival onto $s$ ($0$ if original and unmoved, $\text{prom}$ if promoted directly onto $s$). Whenever a pawn provably occupies $s$ at some ply $t$ (at $\text{cap}_i - 1$ on fixed `fromSq`, at $\text{cap}_i$ on fixed `toSq` unless created by that capture-promotion, at $\text{prom} - 1$ on `preSq` for forward promotion, or at $\text{prom}$ on `psq` when $X$ is an enemy piece or a king), $X$ CANNOT yet permanently occupy $s$ at ply $t$, forcing $t < \text{arr}(X, s)$ and clearing `canBeOrigOnSq[s] = false`.
- **L6 (Original Bishop Occupancy Before Exit Opens — 0 `PK_PCXPC` Condition):**
  For each original bishop $B_0$ on home square $h \in \{c1, f1, c8, f8\}$ of color $c$ and bishop type $pt$: suppose `kl.pxpCount[1-c][pt] == 0` AND one of its two diagonal pawn squares is in `BLOCKED` while the other holds non-unmoved pawn `openPid`. Then:
  - $B_0$ cannot move off $h$ until strictly after $\text{leave}(\text{openPid})$.
  - No enemy pawn can capture $B_0$ on $h$ until strictly after $\text{leave}(\text{openPid})$ (the only capture squares onto $h$ are the two diagonal pawn squares, one in `BLOCKED` and one occupied by `openPid` on $[0, \text{leave}(\text{openPid}) - 1]$!).
  - No enemy non-pawn piece can capture $B_0$ at all, because `kl.pxpCount[1-c][pt] == 0`!
  - Therefore $B_0$ remains on $h$ at ply $\text{leave}(\text{openPid})$, so its departure/capture time $\text{leaveOrigB}(h)$ strictly satisfies $\text{leave}(\text{openPid}) < \text{leaveOrigB}(h) \le T$, $h$ belongs to `occUntil[h]` until $\text{leaveOrigB}(h)$, and any promotion onto $h$ satisfies $\text{leaveOrigB}(h) \le \text{prom}$ ($w=0$) when the promotion is a capture-promotion taking a bishop of type $pt$ (which could capture $B_0$ directly on $h$), or strictly $\text{leaveOrigB}(h) < \text{prom}$ ($w=1$) otherwise!
- **L7 (Entry-Before-Seal for Surviving Non-Original, Non-Promoted-Here Pieces):**
  If a surviving non-pawn piece $X$ on $s$ has `canBeOrigOnSq[s] == false` and `canBePromOnSq[s] == false`, then $X$ must enter $s$ from some move-neighbor $v \in N(t_X, s)$ at ply $\text{arr}(X, s)$ (so $v$ cannot be occupied by a non-$X$ pawn at ply $\text{arr}(X, s) - 1$; note pawns never participate in castling!).
  - Pass 1: If 0 neighbors of $s$ are non-`BLOCKED`, immediate contradiction (`SPACE_TIME_CAGE_ENTRY`). If exactly 1 neighbor $v$ is non-`BLOCKED` and carries a surviving pawn `occFrom[v]` at event $e_v$, then $\text{arr}(X, s) < e_v$.
  - Pass 2 (after transitive closure): If EVERY neighbor $v \in N(t_X, s)$ is either `BLOCKED` ($e_v = \text{START}$) or carries a surviving pawn `occFrom[v]` at event $e_v$, and there exists a dominating maximum $e^*$ with $e_v \le e^*$ for all $v$, then every neighbor is permanently sealed on $[e^*, T]$, forcing $\text{arr}(X, s) < e^*$.

**Cycle Refutation:** Any directed cycle containing at least one strict edge ($w=1$) implies $\tau(x) < \tau(x)$, a contradiction (`TEMPORAL_CYCLE`). Bellman-Ford on longest-path relaxation detects a positive-weight cycle iff one exists and extracts an explicit elementary cycle witness. $\square$

---

## 6. Layer 2D — Space-Time Cage BFS & Exact Max-Flow Promotion-Type Matching (`L8a`, `L8b`)

Implemented in `cert_engine.cpp:1730-2081`, independently verified in `verify_cert.py:1307-1522`.

### Lemma 6.1 (Soundness of `edgeBlockReason(a, b, t0, t1)`) — **PROVEN**
*Let $X$ be a piece of type $t_X \in \{Q,R,B,N,K\}$ (with obstacle exclusions `selfOwnerId` so $X$ never blocks itself), and let $(a, b)$ be an undirected single-step edge of $t_X$ (i.e., $b \in N(t_X, a)$). In any time interval $[t_0, t_1]$ (where $t_0, t_1$ are DAG events with $\tau(t_0) \le \tau(t_1)$), $X$ can **NEVER** cross edge $(a, b)$ (from $a$ to $b$ or $b$ to $a$, including as part of a multi-square slide or castling move) at any ply $t \in [t_0, t_1]$ if ANY of the following four conditions holds (using ONLY `BLOCKED`, surviving pawns `ownerId < 16`, and L6 trapped original bishops `ownerId >= 200` as non-$X$ obstacles):*
1. `BLOCKED`: $b \in \text{BLOCKED}$, or ($a \in \text{BLOCKED}$ and $\neg\text{allowOrigOnA}$).
2. `PERM_FROM_BEFORE_T0`: $b$ has a non-$X$ obstacle in `occFrom[b]` with $e_b \le t_0$ (occupying $b$ on $[t_0, T] \supseteq [t_0, t_1]$).
3. `INIT_UNTIL_AFTER_T1`: $b$ has a non-$X$ obstacle in `occUntil[b]` with $t_1 < e_b$ (occupying $b$ on $[0, t_1]$).
4. `OVERLAP_BARRIER`: $a$ has a non-$X$ obstacle in `occUntil[a]` (occupying $a$ on $[0, t_a - 1]$) AND $b$ has a non-$X$ obstacle in `occFrom[b]` (occupying $b$ on $[t_b, T]$) with $t_b \le t_a$ (or symmetrically swapping $a$ and $b$).

*Proof:*
- To cross edge $(a, b)$ at ply $t \in [t_0, t_1]$ (either moving $a \to b$ or $b \to a$, or sliding across both $a$ and $b$), BOTH squares $a$ and $b$ must be free of all non-$X$ obstacles simultaneously at ply $t - 1$ (Wait: what if $X$ *captures* the obstacle on $b$ at ply $t$?! Look carefully: every obstacle used in `edgeBlockReason` is EITHER (i) in `BLOCKED` [never captured], (ii) in `occFrom` for a **surviving pawn** `ownerId < 16` [survives on that square to ply $T$, hence is NEVER captured after arriving at $t_b$!], OR (iii) in `occUntil` for a home pawn or L6 original bishop: wait — could $X$ **CAPTURE** a pawn on its home square $a$ at ply $t = t_a = \text{leave}(\text{pid})$?!
  - **CRITICAL CHECK ON CASE 4 (`OVERLAP_BARRIER`)!**
  - Suppose $X$ moves $b \to a$ at ply $t$ and CAPTURES pawn $\text{pid}$ sitting on its home square $a$ (so $t = t_a = \text{leave}(\text{pid})$)! At ply $t - 1$: $X$ stands on $b$ (so $b$ CANNOT be occupied by a non-$X$ obstacle at ply $t - 1$!).
  - Now check Case 4 when $t_b \le t_a$:
    - If $t \ge t_b + 1$, then at ply $t - 1 \ge t_b$, square $b$ IS occupied by the surviving pawn on $[t_b, T]$, so $X$ CANNOT stand on or slide through $b$ at ply $t - 1$!
    - What if $t = t_b$? Then $t = t_b \le t_a$. Could $X$ move $b \to a$ at the EXACT ply $t = t_b$ when a different surviving pawn moves onto $b$? NO — only ONE move happens per chess ply! At ply $t = t_b$, it is the surviving pawn that moves onto $b$, NOT $X$!
    - What if $t < t_b$? Then $t \le t_b - 1 \le t_a - 1$, so at ply $t \le t_a - 1$, the home pawn STILL occupies $a$ AFTER ply $t$ (since it leaves/is captured at ply $t_a > t$), so $X$ CANNOT move to $a$ at ply $t$!
    - What about moving $a \to b$ at ply $t$? If $t \le t_a$, at ply $t - 1 \le t_a - 1$ the home pawn occupies $a$ (so $X$ cannot stand on or slide through $a$ at ply $t - 1$!). If $t > t_a \ge t_b$, then at ply $t$, the surviving pawn already occupies $b$ on $[t_b, T]$ and survives to $T$ (cannot be captured by $X$)!
  - **Check Case 3 (`INIT_UNTIL_AFTER_T1`):** We require **strict** $t_1 < e_b$, so for every $t \le t_1$, $t \le e_b - 1$, meaning the initial obstacle on $b$ is NOT vacated or captured at ply $t$ (it survives on $b$ until $e_b > t$)!
  - **Check Castling:** A castling king moves 2 squares (`e1 -> g1` or `c1`) and a castling rook jumps over the king (`h1 -> f1` or `a1 -> d1`), ALWAYS requiring the intermediate square (`f1`/`d1`) AND destination square to be empty of all pawns/bishops! Since every intermediate square is a single-step edge along the king/rook path, castling CANNOT cross any blocked edge $(a, b)$ either!
- Thus in all 4 cases, $X$ cannot cross $(a, b)$ at any ply $t \in [t_0, t_1]$. $\square$

### Theorem 6.2 (L8a Space-Time Entry Cages `SPACE_TIME_CAGE_ENTRY`) — **PROVEN**
1. **Full-game Entry Cage (`[START, END]`):** For any surviving non-pawn piece $X$ of color $c$ and type $pt$ on square $sq$, let $R \subseteq \{0,\dots,63\}$ be the connected component of $sq$ under edges not blocked by `edgeBlockReason` on `[START, END]`. By Lemma 6.1, no piece of type $pt$ can ever cross the boundary of $R$ during $[0, T]$. Therefore, every surviving piece of color $c$ and type $pt$ located in $R$ at ply $T$ must either have started in $R$ at ply $0$ (`origInR`) or have been promoted onto a square in $R$ (`promInR`, respecting `promFixedType` and bishop color parity). Hence $\text{goalInR} \le \text{origInR} + \text{promInR}$; violation proves $P$ illegal. (Handles `O1`, `O10`, `O12`, `O13`, `O14`.)
2. **Captured Non-Pawn Victim Single-Square Sealed Entry (`[t0, cap_i]`):** For any `PK_PXPC`/`PK_PXPC_PROM` capture $i$ taking victim $(v_c, v_{pt})$ on fixed target square `tsq`, suppose `tsq` is neither an original square of $(v_c, v_{pt})$ nor on $v_c$'s promotion rank, AND `tsq` has an initial occupant in `occUntil[tsq]` leaving at $t_0 \le \text{cap}_i$. Then the victim cannot stand on `tsq` before ply $t_0$ and must stand on `tsq` at ply $\text{cap}_i - 1$, so it MUST enter `tsq` during $[t_0, \text{cap}_i - 1] \subseteq [t_0, \text{cap}_i]$ from some $v \in N(v_{pt}, \text{tsq})$. If every $v \in N(v_{pt}, \text{tsq})$ is blocked on $[t_0, \text{cap}_i]$ by Lemma 6.1, no victim can reach `tsq` — contradiction! (Handles `O7`!) $\square$

### Theorem 6.3 (L8b Post-Promotion Exit Cages, Exit-Cycle & Exact Max-Flow Matching) — **PROVEN**
1. **Capture-Promotion Post-Promotion Cage (`POST_PROM_TRAPPED`):** When capture-promotion $i$ creates a piece of color $c$, type $pt$ on `psq` at ply $\text{cap}_i$, let $R_{\text{exit}}$ be its reachable BFS component over $[\text{cap}_i, \text{END}]$ via Lemma 6.1. That piece must either survive in $R_{\text{exit}}$ at ply $T$ (at most `goalInR` surviving pieces of $(c, pt)$ in $R_{\text{exit}}$) or be captured at some later ply (at most `remCaps` remaining captures of $(c, pt)$ after step $i$ plus all `pxpCount[1-c][pt]`). Thus $\text{goalInR} + \text{remCaps} \ge 1$.
2. **Forward-Promotion Exit-Cycle & Exact Max-Flow Matching (`PROM_TYPE_MATCHING_UNSAT`):**
   For color $c$, by Theorem 3.1, EVERY surviving forward-promoting pawn in `slotPids` (the leaf forward promotions remaining at the tips of `cols[0..7]`) **survives** to ply $T$ (all promoted-then-captured pawns were already removed by `PK_PXPROMP`, `PK_PXPROMP_PROM`, or `PK_PCXP`), and the exact multiset of piece types they must become is `needFwd[c][0..4]` (summing to $m = \text{totalNeedFwd}[c]$).
   - **Exit-Cycle check (`cert_engine.cpp:1987-2018`):** Suppose slot `pid` promotes on `psq` to type $t$, and `goal[psq]` holds a surviving non-pawn piece $X \ne (c, t)$. Then the promoted piece MUST vacate `psq` at some ply $t_{\text{exit}} > t_{\text{prom}}$, BEFORE $X$ permanently arrives on `psq` at $\text{arr}(X, \text{psq})$ (so $t_{\text{exit}} < \text{arr}(X, \text{psq})$). If every non-`BLOCKED` move-neighbor $v \in N(t, \text{psq})$ is occupied by an initial occupant until $\text{vac}(v)$ (and there is either 0 such neighbors, or 1 such neighbor with $\text{arr}(X, \text{psq}) \le \text{vac}(v)$), then $\text{vac}(v) < t_{\text{exit}} < \text{arr}(X, \text{psq}) \le \text{vac}(v)$ — impossible! (Wait: could the newly promoted piece *capture* the initial occupant on $v$ at ply $t_{\text{exit}} = \text{vac}(v)$?! Let's check! If it captures on $v$ at ply $t_{\text{exit}} = \text{vac}(v)$, we STILL have $\text{vac}(v) = t_{\text{exit}} < \text{arr}(X, \text{psq})$! Because $\text{vac}(v) \le t_{\text{exit}}$ and $t_{\text{exit}} < \text{arr}(X, \text{psq})$ STILL implies $\text{vac}(v) < \text{arr}(X, \text{psq})$, which STILL strictly contradicts $\text{arr}(X, \text{psq}) \le \text{vac}(v)$!! **100% IRONCLAD even under captures!!**)
   - **Exit-Cage Reachability & Max-Flow:** Otherwise, compute $R_{\text{exit}}(\text{psq}, t)$ over $[t_{\text{prom}}, \text{END}]$ via Lemma 6.1. Slot $j$ can supply surviving goal piece $(t, k)$ on square $g_k$ ONLY if $g_k \in R_{\text{exit}}(\text{psq}, t)$ (and $t$ matches `psq`'s square color for bishops). Since distinct surviving promoted pawns must end on **distinct** goal squares matching the exact demand `needFwd[c][t]`, the maximum flow in the bipartite/type-demand network
     $$S \xrightarrow{1} \text{slot}_j \xrightarrow{1} \text{goalSq}_{t,k} \xrightarrow{1} \text{type}_t \xrightarrow{\text{needFwd}[c][t]} T$$
     MUST equal $m = \text{totalNeedFwd}[c]$. If $\text{maxFlow} < m$, no valid promotion-type assignment exists! (Handles `O2`, `O3`, `O6`.) $\square$

---

## 7. Layer 3 — C9-Safe 1-Ply Retrograde Branching (`RETRO_1PLY`)

Implemented in `cert_engine.cpp:3010-3385`, independently verified in `verify_cert.py:419-610, 1883-1906`. Directly certifies `O17` (unique forced predecessor `g5-g4+`).

### Theorem 7.1 (Complete C9-Safe 1-Ply Predecessor Exhaustion) — **PROVEN**
*Let $P \ne S_0$ be a 4-field FEN. Let $\mathcal{U}(P)$ be the set of predecessor 4-field positions $Q$ produced by `genRetroPredecessors(P)` (with `pred.castle = P.castle` and `pred.ep = -1` for non-EP unmoves, or `pred.ep = toSq` for EP capture unmoves). If `genRetroPredecessors` completes without hitting $S_0$ and without exceeding `maxRetroBranch`, and EVERY $Q \in \mathcal{U}(P)$ is proven `ILLEGAL` by Layers 0–2, then $P$ is unreachable from $S_0$ under D1.*

*Proof:*
Suppose for contradiction a legal game $S_0 \to \dots \to Q^* \xrightarrow{m_T} P$ exists. We verify $Q^*$ (with possibly relaxed castling/EP fields) is covered by `genRetroPredecessors(P)`:
1. **All legal chess move types inverted:**
   - If $P.\text{ep} \ne \varnothing$: $m_T$ MUST be the double push of color $\neg\text{stm}$ across $P.\text{ep}$ (lines 3184–3195).
   - If $P.\text{ep} = \varnothing$: we enumerate every piece of color $\neg\text{stm}$ not locked by $P.\text{castle}$: quiet moves and captures (restoring `Q,R,B,N`, plus `P` on ranks 2–7 when $\text{stmP} < 8$); pawn single pushes, promotions (quiet & capturing), double pushes (ONLY when `!hasStrictlyLegalEP_sq(P, mid)` — exact D1 rule!), EP captures (setting `pe.ep = toSq` and `epKnown = true`), king moves, and kingside/queenside castling (verifying king/rook/transit squares empty and unattacked by $\text{stm}$).
2. **Castling-right relaxation monotonicity:** In $Q^*$, side $\neg\text{stm}$ (or $\text{stm}$ if a home rook was captured) may have held a superset $Q^*.\text{castle} \supseteq P.\text{castle}$. Replacing $Q^*.\text{castle}$ with $P.\text{castle}$ ONLY relaxes constraints in Layer 0 (`D1_CASTLE_PIECE`, `minRooks`), Layer 1 (independent of `castle`), Layer 2 (`minRooks`), and `hasAnySimpleLastMove` (`locked[]` and `lastKingLocked` are smaller!). Moreover, no ply-1 move from $S_0$ can revoke any castling right, so $Q^* = S_0 \implies P.\text{castle} = \text{KQkq} \implies Q = S_0$ (`hitStartPos = true`). Hence proving `ILLEGAL(Q)` with $Q.\text{castle} = P.\text{castle}$ strictly implies $Q^*$ is unreachable!
3. **C9-safe EP relaxation:** For non-EP unmoves, $Q^*$ may have had ANY $Q^*.\text{ep}$ (a double push two plies ago that was declined on ply $T$). Setting $Q.\text{ep} = \varnothing$ strictly relaxes Layer 0/1/2 (which only reject invalid EP squares), and passing `epUnknown = true` to `hasAnySimpleLastMove(Q, true)` does NOT restrict the $(T-1)$-th move to an EP double push — completely avoiding the C9 false-illegal trap (`CLAIMS.md` C9)! For EP unmoves, $Q^*.\text{ep}$ MUST equal `toSq`, so passing `epKnown = true` is exact!
4. **Predecessor pruning soundness:** A candidate $Q$ is pruned inside `pushPred` ONLY if it fails Layer 0 (`checkLayer0(Q)`) OR has zero simple legal last moves (`!hasAnySimpleLastMove(Q, !epKnown)`), both of which are proven impossible for any reachable position (using dummy knight for uncaptures and checking all move types including promotions, EP, and castling).
5. Therefore some $Q \in \mathcal{U}(P)$ is a relaxation of $Q^*$, so proving every $Q \in \mathcal{U}(P)$ `ILLEGAL` proves $Q^*$ unreachable — contradiction! $\square$

---

## 8. Independent Verification & Scope Boundaries

- **Clean-room replay (`verify_cert.py`):** Independently parses each FEN4 via `python-chess 1.11.2`, rejects $S_0$, re-runs every Layer 0 / Layer 1 / Layer 2 / Layer 3 proof from scratch in pure Python, verifies exact `C++ == Python` ProofKernel leaf counts on `KERNEL_EXHAUSTION` certificates, checks witness graph structure (closed strict cycles, non-empty components, valid flow deficits), and checks full predecessor completeness on `RETRO_1PLY` certificates.
- **Explicit scope boundaries (honestly returning `UNKNOWN`):** The tool makes no claim of completeness on arbitrary illegal chess positions. Positions whose sole obstruction is a multi-ply tempo/zugzwang parity trap (beyond 1-ply retro), a pawnless/open-board retrograde check sequence, or a ProofKernel search exceeding `--max-nodes` cleanly return `UNKNOWN`.
