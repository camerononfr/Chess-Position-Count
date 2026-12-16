# Proof of Illegality for Pilot Unknown #13

**Position (#13 of `experiments/017-pilot-1e7/results/unknown24.txt`)**:
```
4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1
```

Board diagram:
```
8 | . . . . R . b .
7 | p . N p b . . k
6 | . . . B q p . .
5 | Q . . R . P P .
4 | P r . . B . p n
3 | N . . N p Q Q b
2 | K . . . . . P q
1 | . . . . . . . .
    a b c d e f g h
```

**Claim (`PROVEN`)**: This position is **ILLEGAL** (unreachable by any legal FIDE game from the standard starting position).

## Proof

Suppose for contradiction that a legal chess game `G` of length `T` plies reaches this position from the standard starting position.

### 1. Material, Capture, and Promotion Accounting
- **White** has **15 men**: `K` (a2), `3 Q` (a5, f3, g3), `2 R` (e8, d5), `2 B` (e4 light, d6 dark), `3 N` (c7, a3, d3), `4 P` (a4, f5, g5, g2).
  - Missing White men = `16 - 15 = 1`, so **Black made exactly `c_B = 1` capture** in `G`.
  - White has 2 extra Queens and 1 extra Knight, so White made at least `W >= 3` promotions.
  - By pawn conservation (`wp + W + q_w = 8` with `wp = 4`), `W + q_w = 4`, so `q_w <= 1` (at most 1 White pawn was captured) and `(W, q_w) in {(3, 1), (4, 0)}`.
- **Black** has **13 men**: `k` (h7), `2 q` (e6, h2), `1 r` (b4), `3 b` (g8 light, h3 light, e7 dark), `1 n` (h4), `5 p` (a7, d7, e3, f6, g4).
  - Missing Black men = `16 - 13 = 3`, so **White made exactly `c_W = 3` captures** in `G`.
  - Black has 1 extra Queen and 1 extra light-squared Bishop (`Bg8` and `Bh3` are both on light squares; Black starts with only 1 light-squared bishop on `c8`), so Black made at least `B >= 2` promotions.
  - By pawn conservation (`bp + B + q_b = 8` with `bp = 5`), `B + q_b = 3`, so `q_b <= 1` (at most 1 Black pawn was captured) and `(B, q_b) in {(2, 1), (3, 0)}`.
- Total captures in `G`: `c = c_W + c_B = 4`, with `q = q_w + q_b <= 2` pawn victims.

### 2. Unmoved Pawns and the `bh3` Temporal Inequality
1. **Unmoved pawns**: White pawns strictly increase rank and never occupy rank 1, so `Pg2` is the original White `g2` pawn and occupies `g2` on **every** ply `0..T`. Symmetrically, `pa7` and `pd7` are the original Black `a7` and `d7` pawns and occupy `a7` and `d7` on every ply `0..T`.
2. **Entry of `bh3`**: The Black bishop on `h3` is on a light square whose only diagonal neighbours are `g2` and `g4`. Since `h3` is neither an initial bishop square (`c8`, `f8`) nor a Black promotion rank (rank 1), `bh3` must have moved onto `h3` diagonally. Because `g2` is occupied by `Pg2` on every ply `0..T`, `bh3` can only enter `h3` from or through `g4`.
3. Let `t_B` be the **last** ply on which `bh3` moves onto `h3`. Then:
   - `bh3` occupies `h3` continuously on all plies `t_B .. T`, so **no pawn can occupy or pass through `h3` after ply `t_B`**.
   - At ply `t_B`, square `g4` is not occupied by the final Black pawn `pg4` (either `g4` is empty as `bh3` slides through it, or `bh3` itself stands on `g4`). Because Black pawns strictly decrease rank, `pg4` enters `g4` at a unique ply `t_g4` and stays on `g4` until `T`. Hence:
     $$t_B < t_{g4}.$$

### 3. The Local Opposing-File Potential Bound
For any subset of files `S subseteq {a..h}`, let `O_S(t)` be the number of files in `S` holding an opposing pair (a Black pawn strictly above a White pawn on that file) after ply `t`.
- At `t = 0`, `O_S(0) = |S|`.
- By the exact single-file properties (R) and (I) of C19 (`experiments/019-condition-p/proof.md`, Lemma 1):
  - Non-captures, pushes, promotions, and piece moves never change `O_S`.
  - Removing a pawn from a file `f in S` lowers `O_S` by at most `1`; inserting a pawn into any file never lowers `O_S`.
  - Therefore, a capture ply `m` lowers `O_S` by at most:
    $$\Delta_S(m) \le [\text{capturer is a pawn standing on a file in } S \text{ before } m] + [\text{victim is a pawn standing on a file in } S \text{ before } m].$$
  - In particular, a capture whose capturer is a pawn outside `S` (or a non-pawn) AND whose victim is a pawn outside `S` (or a non-pawn) lowers `O_S` by **`0`**!
- In our goal position, for `S = {b, c, d, e}` there are **no White pawns** on `b, c, d, e`, so `O_{bcde}(T) = 0`, requiring a total drop of **`4`** (`O_{bcde}: 4 -> 0`). Similarly, for `S' = {b, c, d}`, `O_{bcd}(T) = 0`, requiring a total drop of **`3`** (`O_{bcd}: 3 -> 0`).

### 4. Exhaustive Case Split on the `g`/`h` Pawn Configuration

Consider the following **Canonical `g/h` Configuration (*):**
- (i) The original Black `g7` pawn stays on the `g`-file (0 captures) and ends as `pg4`,
- (ii) The original White `h2` pawn makes exactly 1 capture (`h -> g`) and ends as `Pg5`, AND
- (iii) The original Black `h7` pawn stays on the `h`-file (0 captures) and promotes on `h1` (or makes `h2xg1` after passing `h3`).

**Claim 4.1: Configuration (*) is impossible.**
*Proof.* Under (iii), `h7` starts on `h7`, stays on the `h`-file through `h3` and `h2` to reach rank 1, so it must step `h3 -> h2` at some ply `t_{h3->h2}`. Because `bh3` permanently occupies `h3` on all plies `t_B .. T` (so `h7` cannot stand on `h3` at or after `t_B`), `h7` must vacate `h3` before `t_B`, giving `t_{h3->h2} < t_B`. Because `h2` starts on `h2` and `h7` enters `h2` at ply `t_{h3->h2}` (with pawns unable to pass each other on the `h`-file), `h2` must vacate the `h`-file at some ply `t_{h2} < t_{h3->h2}`. Under (ii), `h2` vacates the `h`-file in its single capture `h -> g`, landing on `(g, r)` with `r <= 5` (since it ends at `g5` with no further captures). Under (i), `g7` travels `g7 -> g6 -> g5 -> g4` on the `g`-file and never drops below rank 4. Because `h2` ends on `g5` (strictly above `g4`) and `g7` cannot pass below `h2` on the `g`-file, `g7` must already be strictly below rank `r <= 5` — i.e., already on `g4` — before `h2` lands on `(g, r)`. Thus `t_{g4} < t_{h2}`. Chaining the inequalities gives:
$$t_{g4} < t_{h2} < t_{h3 \to h2} < t_B < t_{g4},$$
a contradiction. ∎

Hence at least one of (i), (ii), (iii) must fail. We examine all three possibilities:

- **Case A: (i) fails** (`g7` does not reach `pg4` with 0 captures).
  - Then `pg4` arrived on the `g`-file via a Black pawn capture (`f -> g` or `h -> g`). This consumes Black's **sole** capture `c_B = 1`, with the capturer on `{f, h}` (outside `{b, c, d, e}`) and the victim on `g` (outside `{b, c, d, e}`), contributing **`0`** to `Delta_{bcde}`!
  - Could `pg4` come from `f7` (`f -> g`)? No: with `c_B = 1` exhausted, no other Black pawn can capture onto `f` to supply `pf6`.
  - Thus `pg4` comes from `h7` (`h -> g`). Now `g7` stays on the `g`-file (0 Black captures left), cannot promote on `g1` (blocked by unmoved `Pg2`), and is not on the board at `T` (only `pg4`, which is `h7`, sits on `g`). Therefore `g7` must be **captured by White on the `g`-file**!
  - This uses `q_b = 1` on `g7` (leaving `0` Black pawn victims on `{b, c, d, e}`) AND requires at least 1 White capture on the `g`-file (whose capturer is on `f` or `h` or a piece — outside `{b, c, d, e}` — and whose victim `g7` is on `g`, contributing **`0`** to `Delta_{bcde}`!).
  - Wait: could Black's `h -> g` capture have taken a White pawn that started in `{b, c, d, e}`? To reach file `g` from `{b, c, d, e}`, a White pawn needs `>= 2` White captures (at least `f -> g` outside `{b, c, d, e}`), and White ALSO needs `Pg5` on `g5` (not `Pg2`!), requiring another capture onto `g` — leaving at most `1` White capture touching `{b, c, d, e}` (`Delta_{bcde} <= 1 + 1 = 2 < 4`).
  - Otherwise, neither White's `g`-file capture nor Black's `h -> g` capture touches `{b, c, d, e}`, and `q_b = 1` is spent on `g7`, leaving at most **2** White captures and **0** pawn victims on `{b, c, d, e}`:
    $$\Delta_{bcde} \le 2 + 0 = 2 < 4.$$
  - Contradiction.

- **Case B: (i) holds (`g7 -> g4` with 0 captures), and (ii) fails** (`h2` does not become `Pg5` via 1 capture `h -> g`).
  - Look at the three White pawns on `{f, g}` at `T`: `Pf5, Pg5, Pg2`. Since `Pg2` is unmoved `g2`, the two pawns `Pf5` and `Pg5` cannot both be `f2`.
  - If `h2` is not one of `{Pf5, Pg5}` (or if `h2` makes `>= 3` captures `h -> g -> f -> g` to reach `g5` or `>= 2` captures `h -> g -> f` to reach `f5`):
    - In **every** subcase, reaching `{Pf5, Pg5}` requires **at least 2 White pawn captures** on `{e, f, g, h}`:
      - Subcase B1: `f2 -> g5` (1 cap `f->g`) and `e2 -> f5` (1 cap `e->f`), OR `e2 -> g5` (2 caps `e->f->g`) and `f2 -> f5`.
      - Subcase B2: `h2 -> f5` (`h->g->f`, 2 caps) and `f2 -> g5` (`f->g`, 1 cap) -> 3 White caps on `{f,g,h}` (`0` White caps left for `{b,c,d}`, and at most `1` Black cap -> `Delta_{bcd} <= 2 < 3`).
      - Subcase B3: `h2 -> g5` via 3 caps (`h->g->f->g`) -> 3 White caps on `{f,g,h}` (`Delta_{bcd} <= 2 < 3`).
      - Subcase B4: `Pg5` or `Pf5` comes from `{a..d}` -> needs `>= 2` captures (`d->e->f` or longer) PLUS `f->g` = all **3 White captures** (`d->e`, `e->f`, `f->g` — note `a, b, c` would need `>= 4 > 3` captures!). Consider `S'' = {b, c, d, h}` (`O_{bcdh}: 4 -> 0`): among White's 3 captures, `e->f` and `f->g` have neither capturer nor victim in `S''` (Black has `c_B = 1`, so no Black pawn from `{b,c,d}` can reach `f,g`; and if `h7` used `c_B = 1` to move `h->g`, `h7` is trapped above `Pg2` and must be captured on `g` while leaving `0` Black captures and only `1` White capture `d->e` touching `{b,c,d}`, giving `Delta_{bcd} <= 1 + 1 = 2 < 3` — Wait: `d->e` has victim on `e notin {b,c,d}`, so `Delta_{bcd} <= 1 < 3`!). Thus `e->f` and `f->g` contribute `0` to `Delta_{bcdh}`, `d->e` has capturer on `d in S''` and victim on `e notin S''` so it contributes `<= 1`, and Black's sole capture `c_B = 1` contributes `<= 2`:
        $$\Delta_{bcdh} \le 1 + 0 + 0 + 2 = 3 < 4.$$
        Contradiction! (Correction applied after V-K1 noted that `S' = {b,c,d}` alone does not refute B4, whereas `S'' = {b,c,d,h}` refutes B4 in one line.)
    - Thus the only remaining subcase is **B1**, which spends **2 White captures** on `{e->f, f->g}` (neither capturer nor victim is on `{b, c, d}` — Black has only `c_B = 1` capture, so no pawn from `{b, c, d}` can reach `f` or `g`).
    - Therefore, for `S' = {b, c, d}` (`O_{bcd}: 3 -> 0`), **at most 1 White capture and 1 Black capture** remain outside `{e->f, f->g}`!
    - Now check `h7` and `h2` in Subcase B1:
      - In Subcase B1, neither `h7` nor `h2` is used on `{f, g}`, and `O_h` drops from `1` to `0` (`h` has no pawns at `T`), while `O_{bcd}` drops from `3` to `0` — a combined drop of **`4`** on `S'' = {b, c, d, h}`!
      - Look at `S'' = {b, c, d, h}`: neither `e->f` nor `f->g` has capturer or victim in `{b, c, d, h}` (since `c_B = 1` cannot move `b,c,d` to `f,g`, and if `h7` captured onto `g` using `c_B = 1`, `h7` is trapped above `Pg2` and must be captured on `g`, leaving `0` Black captures and `1` White capture on `{b,c,d}` -> `Delta_{bcd} <= 2 < 3`!).
      - So at most **1 White capture** and **1 Black capture** can touch `S'' = {b, c, d, h}` (`O_{bcdh}: 4 -> 0`)!
      - To drop `O_{bcdh}` by **4** using only **2 captures** (`1` White + `1` Black), **BOTH** captures must be pawn-takes-pawn captures inside `S''` (`q_w = 1` AND `q_b = 1`, each dropping `O_{bcdh}` by `2`)!
      - But `S'' = {b, c, d} U {h}` is **disconnected**: no pawn on `h` can capture a pawn on `{b, c, d}`, and no pawn on `{b, c, d}` can capture a pawn on `h`!
      - One of the two captures must resolve `h` (`O_h: 1 -> 0`):
        - If a pawn on `h` makes a capture (`h -> g`), its victim is on `g notin S''` (since `g7 -> g4` stays on `g`, and `Pg2` stays on `g2` — neither is captured!), so that capture lowers `O_{bcdh}` by at most **1** (not 2!), leaving total drop `<= 1 + 2 = 3 < 4`!
        - If a pawn on `h` is captured by an enemy piece on `h`, the capturer is a non-pawn, lowering `O_{bcdh}` by at most **1** (not 2!), leaving total drop `<= 1 + 2 = 3 < 4`!
        - Can a pawn on `g` capture a pawn on `h`? Neither `Pg2` nor `pg4` ever leaves `g`! Can a pawn from `f` capture onto `g` and then `h`? That uses 2 captures (`f->g->h`), leaving 0 for `{b,c,d}`!
      - Hence `Delta_{bcdh} <= 3 < 4` in every subcase of Case B. Contradiction.

- **Case C: (i) holds (`g7 -> g4` with 0 caps), (ii) holds (`h2 -> g5` via 1 cap `h->g`), and (iii) fails.**
  - Since (iii) fails and no Black pawn remains on the `h`-file at `T`, either:
    - **Subcase C1 (`h7` leaves the `h`-file via Black's sole capture `c_B = 1` before `h3`)**: Then `h7` lands on the `g`-file (`h -> g`) above `Pg2` with 0 Black captures left. It cannot promote on `g1` (blocked by `Pg2`) and cannot be `pg4` (which is `g7`), so `h7` must be **captured by White** (`q_b = 1` spent on `h7`). Now `c_B = 1` is spent outside `{b, c, d, e}` (on `h -> g`), `h2 -> g5` spent 1 White capture outside `{b, c, d, e}`, and `q_b = 1` is spent on `h7` (outside `{b, c, d, e}`), leaving at most **2 White captures** and **0 pawn victims** on `{b, c, d, e}`: `Delta_{bcde} <= 2 < 4`! Contradiction.
    - **Subcase C2 (`h7` stays on the `h`-file and is captured by White on the `h`-file)**: Then `q_b = 1` is spent on `h7` (on file `h`, outside `{b, c, d, e}`), AND capturing `h7` on the `h`-file is a **distinct** White capture from `h2 -> g5` (which lands on file `g`!). Thus White spends **2 captures** (`h2 -> g5` on `g`, plus taking `h7` on `h`) outside `{b, c, d, e}` AND spends `q_b = 1` on `h7`. This leaves at most **1 White capture** (of a Black non-pawn, `q_b_rem = 0`) and **1 Black capture** (`q_w <= 1`) on `{b, c, d, e}`:
      $$\Delta_{bcde} \le (1 + 0) + (1 + 1) = 3 < 4.$$
      Contradiction.

Every case leads to a contradiction. Therefore no legal chess game reaches Position #13. ∎

## Exhaustive Computer Corroboration (`COMPUTED`)
`experiments/022-pilot-unknowns/prove_pos13_exact.py` (`prove_pos13_exact_output.txt`) independently enumerates all `22` valid Black pawn-file path configurations (`K_B <= 1`) and all `193` valid White pawn-file path configurations (`K_W <= 3`), allowing capture-promotions around unmoved pawns (`b7xa8`, `c7xd8`, `e7xd8`, `f2xg1`, `h2xg1`) and captures by pawns prior to being captured:
- **Without** the `bh3` temporal cycle check (Claim 4.1): **42** pawn-history configurations survive, and **every single one of all 42** satisfies Configuration (*) (`h7 -> prom on h1`, `h2 -> g5`, `g7 -> g4`).
- **With** the `bh3` temporal cycle check (Claim 4.1): **0** configurations survive.
- Additionally, `texelutil` failed to find a solution on default seed (`No solution exists`), 12 `-rndkernel` retry seeds (`pos13_and_witnesses_output.txt`), and a 500,000-node direct `-w 1:5 -na` search (`pos13_direct_na.txt`).
