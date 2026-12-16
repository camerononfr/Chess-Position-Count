# Experiment 021: Independent Cross-Model Review of Condition P (C19) — Session 5, Task 1

## Verdict
**SOUND** (zero logical gaps, zero counterexamples). Condition P (`CLAIMS.md` C19, `experiments/019-condition-p/proof.md`) and its consequences (`#legal <= 8727878536878208144190883427864082859392620550` for `CountChess.hs` e7882b7 and `#legal <= 5277601197936340248908216947114238374379880006` for the bishop-colour refinement C16) are **cross-model verified**.

## Scope of independent audit
Written and executed from scratch without reusing `experiments/019-condition-p/invariant_test.py` or `experiments/007-spotchecks/I-session4/`.
Primary sources read directly:
- `experiments/019-condition-p/proof.md`
- `external/ChessPositionRanking/src/CountChess.hs` (e7882b7)
- `external/ChessPositionRanking/src/Chess/Position.hs` (`mkOpps`, lines 117–120)
- `experiments/015-bishop-colour-count/count_bc.py`

## Step-by-step adversarial check of `proof.md`

1. **Definition of `O(x)` and `mkOpps`**:
   - `Chess/Position.hs:117-120` scans each file top-to-bottom (`rank 7` down to `rank 2`), discards non-pawns, and emits every consecutive `('p', 'P')` pair.
   - Independently verified across all `3^6 = 729` single-file pawn patterns (`c19_adversarial_audit.py` Part 1): a file contains a consecutive `('p', 'P')` pair **iff** it contains *some* black pawn strictly above *some* white pawn (discrete intermediate value theorem). This makes Property (I) (insertion never lowers `O`) immediate, and confirms that non-pawn pieces sitting on the `s` sandwiched squares between an opposing pair are allowed in both `CountChess.hs` (line 85 does not subtract `s` from `space`) and `count_bc.py` (line 122 excludes `ls` from `Lp`, leaving sandwiched squares available in `FL`/`FD`).
2. **Lemma 1 (`O(x) >= 8 - c - q`) and exhaustive move-type case analysis**:
   - Every legal FIDE move falls into exactly one of Cases 1–8 of `proof.md`:
     - Non-pawn quiet / castling (Case 1, `Delta O = 0 <= 0`), non-pawn takes non-pawn (Case 4, `0 <= 1`), non-pawn takes pawn (Case 5, drop `<= 1 <= 2`).
     - Pawn quiet push without promotion (Case 2, `0 <= 0`; double push crosses only empty squares, preserving file pawn order).
     - Push-promotion (Case 3, `0 <= 0`) and capture-promotion (Case 7, `0 <= 1`): a white pawn on rank 7 (black pawn on rank 2) is strictly topmost (bottommost) on its file because no pawn can ever stand on rank 8 or 1, so removing it never removes any `('p', 'P')` adjacency; the victim on rank 8/1 cannot be a pawn.
     - Pawn takes non-pawn without promotion (Case 6): removal on `f` lowers `I_f` by `<= 1`, insertion on `f +- 1` lowers `I_{f+-1}` by `0` (Property I); total drop `<= 1 <= 1`.
     - Pawn takes pawn, normal or en passant (Case 8): only two files (`f` and `f +- 1`) change, and `O = sum_f I_f` with `I_f in {0, 1}`, so drop `<= 2 = 1 + 1`. (En passant lands on rank 6/3 instead of 5/4 on `f +- 1`, still modifying only files `f` and `f +- 1`.)
   - **Edge case: captured promoted pieces.** At promotion, `wp` drops by 1, `W` rises by 1, `q_w` unchanged (`wp + W + q_w = 8` preserved). When that promoted piece is later captured, the victim is a non-pawn, so `c` rises by 1 while `q`, `W`, `wp` are unchanged; both Lemma 1 and Lemma 2 hold identically, and the material lower bound `W'(x)` only becomes looser (`W'(x) <= #(surviving promoted) <= W`).
3. **Lemma 2 (bookkeeping) & Theorem (`(F_true)`, `(O_true)`, `(G_true)`)**:
   - `wp + W + q_w = 8`, `bp + B + q_b = 8`, `c = 32 - men` are exact invariants along every legal game.
   - `(O_true)` follows from `8 - c - q_w - q_b = (wp + W) + (bp + B) - 8 - c`.
   - `(G_true)` follows from `O(x) <= min(wp, bp)` combined with `(O_true)`, yielding `maxuwp(W, B) = q_b + c - W >= 0` and `maxubp(W, B) = q_w + c - B >= 0`.
   - **Minor editorial remark (not a logical gap)**: `proof.md` defines `minopp = max(0, ...)` at lines 25 and 40, while lines 106 and 119 write `(wp + W) + (bp + B) - 8 - c = minopp(W, B)` dropping the `max(0, .)`. Because `O(x) >= 0` unconditionally, `O(x) >= a` and `a' <= a` still strictly imply `O(x) >= max(0, a) >= max(0, a')`, so the logical deduction is completely sound.
4. **Corollary (valid lower bounds & castling/bishop-colour monotonicity)**:
   - Replacing `(W, B)` by any lower bounds `W' <= W, B' <= B` monotonically weakens `(F)`, `(G)`, and `(O)`.
   - Tromp's rook term `max(r_unfixed - (2 - fixr), 0)` equals `max(r_total - 2, 0)` identically; bishop-colour term `max(lb - 1, 0) + max(db - 1, 0)` holds because bishops never change square colour and each side starts with 1 light and 1 dark bishop.
5. **Side-to-move flip (`proof.md` lines 44–48)**:
   - Vertical mirror + colour swap + castling/EP mapping is an involution on Black-to-move positions, preserves `O(x)` (reversing pawn ranks on each file while swapping colours maps consecutive `('p','P')` bijectively to `('p','P')`), preserves `c`, swaps `(wp, W) <-> (bp, B)`, swaps light/dark square colours (preserving the symmetric bishop-colour bound), and maps Black-to-move D1 EP structure onto White-to-move EP structure. Lemma 1 is applied to `x` itself, so legality of `flip(x)` is not needed.
6. **Code-to-proof bridge (`CountChess.hs` e7882b7 & `count_bc.py`)**:
   - Checked array bounds of `CountChess.hs` (`fp_` max `k = 28`): algebraically, `total_pieces <= 28 - (3/4)(wp + bp) <= 28` for every army pair passing `maxuwp >= 0, maxubp >= 0`; corroborated exhaustively across all `1,195,447` surviving army summaries (`Part 3`).
   - Checked `epWxBw` / `epWxBb` and `count_bc.py` `ep_extras(..., 'head')`: exhaustively verified across all `243` `wf` patterns, `27` `bf` patterns, and all `6,561` joint EP-file patterns for both `wf` parities (`Part 2`: exact joint `(dop, wp, bp, Lp)` match).
   - Checked `count_bc.py` `7 * count(wf=0) + 7 * count(wf=1)` and square-colour parity of castling/EP fixed squares (`a1/e1/h8` dark, `h1/a8/e8` light; `lp0 = 1`, `ep_empty_light = 1`).

## Independent computational audit & counterexample search (`COMPUTED`)
Script: `c19_adversarial_audit.py` (python-chess 1.11.2, fresh seed `2026120501`).
Command:
`D:\tools\venv\Scripts\python.exe -I experiments/021-c19-independent-review/c19_adversarial_audit.py | Tee-Object -FilePath experiments/021-c19-independent-review/c19_audit_output.txt`
Saved log: `experiments/021-c19-independent-review/c19_audit_output.txt` (249.1 s).

Summary of results:
- **Part 1** (exhaustive `3^6 = 729` single-file pawn patterns): `0` failures for equivalence, (R), (I), rank-7 white promotion, rank-2 black promotion.
- **Part 2** (exhaustive EP-file tables, `243` wf + `27` bf + `6,561` joint patterns × 2 parities): exact match to `CountChess.hs` e7882b7 and `count_bc.py`.
- **Part 3** (exhaustive `1,195,447` surviving army summaries): `caps >= 0`, `max_total_pcs = 28 <= 28`, `minopp <= 8`.
- **Part 4** (10,600 fresh games across 4 policies: `prom_and_cap_prom` [4,000], `ep_stress` [4,000], `adversarial_delta_o` [600 — checks every legal move and greedily minimizes slack], `uniform` [2,000]):
  - **1,258,721 plies**, **2,724,354** all-legal-move checks
  - **19,168 promotions** (7,308 bishop promotions)
  - **15,852 captured promoted pieces** (135 captured by pawns)
  - **4,466 strict D1 en passant positions** (2,061 Black-to-move, 3,204 with castling rights intact) and **3,051 en passant captures**
  - **211,272 zero-slack positions** (`O == 8 - c - q`), `4,458` sharp drop-1 captures, `24,238` sharp drop-2 captures
  - **352,586 full coverage + `flip(x)` checks** (both true `(W, B)` and bishop-colour lower bounds)
  - **VIOLATIONS: 0. COUNTEREXAMPLES: 0.**
