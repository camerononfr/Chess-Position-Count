# Independent Verification Report V-Q (Mission A): Exact 32-Man "Pawns-at-Home" Count (`experiments/034-pawns-at-home-32man/`)

- **Verifier:** V-Q (`verifier-exact`) — strictly clean-room verification. Both the independent combinatorial formula (`vq_formula_pawns32.py`), the exhaustive 1-ply retro-stalemate solver (`vq_pawns32_exact_formula.py`), the full-board C++ forward BFS (`vq_bfs_pawns32.cpp`), and the 50,000-state `python-chess` move-gen audit (`vq_audit_pawns32_movegen.py`) were designed, implemented, compiled, and executed **before reading a single file** inside `experiments/034-pawns-at-home-32man/`.
- **Date:** 2026-12-06
- **Overall Verdict:** **PASS — `D1_home(32) = 25,452,174` (`PROVEN` + `COMPUTED`) IS INDEPENDENTLY VERIFIED WITH ZERO DISCREPANCIES.**
- **Environment:** Windows x64, strictly 1 thread at `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`); MinGW `g++ 16.2.0` (`-O3 -std=c++20 -static -Wall -Wextra`, 0 warnings; compiled binary stored out-of-tree at `D:\tools\tmp\vq_exact\vq_bfs_pawns32.exe`); Python `D:\tools\venv\Scripts\python.exe -I` with `python-chess 1.11.2`. Zero `.exe` files in repo.

---

## Summary of Verdicts

| # | Verification Item | Clean-Room Method & Scope | Saved Output Log | Verdict |
|---|---|---|---|---|
| 1 | Clean-room combinatorial formula & retro-stalemate enumeration | Independent 4-bucket `(A, B, L_safe, D_safe)` multinomial enumeration (`vq_formula_pawns32.py`) + exhaustive `81 × C(36,2) × 2` pair retro-stalemate solver without hardcoded templates (`vq_pawns32_exact_formula.py`): `28,627,830` parity $\to$ `25,452,225` candidates $-$ `51` (`24` WTM + `27` BTM) = **`25,452,174`** | `vq_formula_pawns32_output.txt`, `vq_pawns32_exact_formula_output.txt` | **PASS** |
| 2 | Clean-room C++ forward BFS from $S_0$ | Independent pure-bitboard `uint64_t bb[2][6]` 64-square FIDE move generator (all non-pawn pieces + castling checks, dynamically asserting frozen core & rook corridors) + little-endian radix-3 rook encoding (`1 = corner lost, 2 = inner square`, distinct from `034`'s big-endian `1 = inner, 2 = corner lost`): **`25,452,174`** states (`12,727,457` WTM, `12,724,717` BTM), `202,339,241` directed edges, max depth `29`, `0` check-leaf outgoing moves (`25.462 s`) | `vq_bfs_pawns32_output.txt`, `vq_bfs_pawns32.json` | **PASS** |
| 3 | Independent `python-chess` 50,000-state move-gen audit | Reservoir-sampled `50,000` random visited states (`5,395` in-check, `397,978` legal staying transitions: `319,107` knight + `78,871` rook; seed `2026120601`) compared against `python-chess 1.11.2` `board.legal_moves` + exact 4-field FEN roundtrip: **`0` invalid boards, `0` mismatches** (`36.20 s`) | `vq_audit_pawns32_movegen_output.txt` | **PASS** |
| 4 | Cell-by-cell reconciliation vs `experiments/034/` | Programmatic comparison across **all `648/648` rook-state cells** (`81 × 8`: reachable + candidate), **all `16/16` castling masks** (`WTM, BTM, total`), **all `30/30` BFS depth-histogram layers** (`ply 0..29`), total directed edges (`202,339,241`), and all `14/14` README SHA-256 hashes (plus `formula_subtables.tsv == bfs_subtables.tsv` byte-identical): **`0` discrepancies** | `vq_compare_pawns32_output.txt` | **PASS** |
| 5 | Zero-filter `python-chess` audit of all `51/51` unreachable traps | Confirmed exact `51/51` set identity between `034/unreachable_51_witnesses.tsv` and V-Q's clean-room enumeration (including the unique unreachable `KQkq` state `r1bqkbNr/pppppppp/7N/5n2/6n1/8/PPPPPPPP/R1BQKB1R b KQkq -`); ran **zero-filter** `python-chess` 1-ply retro (all 16 pieces of `mover` × all empty squares × all superset castling masks) on all `51/51` witnesses: **`0` predecessors found** | `vq_compare_pawns32_output.txt` | **PASS** |
| 6 | Line-by-line audit of `proof.md`, `formula_count.py`, and finite lemmas | Audited every lemma and equation in `proof.md` (§1–§6) and `formula_count.py`; independently verified `M_0` 2-connectivity, min degree `2`, exact `6` two-vertex cuts, exact `8` non-free pairs, `MID_5` / `S_B` / `S_W` / `H_B` properties, `4,544 + 6 = 4,550` bad-pair escapes, and independently constructed & replayed all **`162/162` canonical hubs** from $S_0$ in `python-chess 1.11.2` (`max ply = 18`): **`0` gaps or errors** | `vq_compare_pawns32_output.txt` | **PASS** |

---

## Detailed Findings & Proof Audit Notes

### 1. Clean-Room Independence
Before opening any file in `experiments/034-pawns-at-home-32man/`, V-Q derived and executed:
- **`vq_formula_pawns32.py`**: 4-bucket exact multinomial placement over `A = {d3, f3}` (2 light), `B = {d6, f6}` (2 dark), `L_safe`, `D_safe` across all 81 rook states $\to$ `28,627,830` parity-valid (`14,315,382` WTM + `14,312,448` BTM, matching C29 item 4) and `25,452,225` check-valid candidates (`11,356,313` WTM none + `11,353,576` BTM none + `1,371,168` `w_in_check` + `1,371,168` `b_in_check`).
- **`vq_bfs_pawns32.cpp`**: Pure-bitboard 64-square FIDE move generator (no mailbox `sq[64]` array, little-endian radix-3 rook index with `1 = corner lost, 2 = inner square`, testing all 5 non-pawn piece types + castling) $\to$ **`25,452,174`** reachable positions (`25,452,225 - 51`).
- **`vq_pawns32_exact_formula.py`**: Independently discovered all **`51`** unreachable non-check 1-ply retro-stalemates (`24` WTM + `27` BTM) without templates by testing every pair in `V(R)` across all 81 rook states, matching the clean-room BFS delta across all `81 × 2 = 162` `(rook_state, stm)` slices with `0` mismatches.

### 2. Line-by-Line Audit of `experiments/034-pawns-at-home-32man/proof.md` & `formula_count.py`
- **Lemmas 1–2 (Subspace Closure & Rigid Geometry):** Sound. Zero captures/promotions/pawn moves force `ep = -`, 8 frozen pieces (`Bc1, Qd1, Ke1, Bf1, bc8, qd8, ke8, bf8`), 0 castling moves, 81 rook-castling states, and 36 vacant squares $V(R)$.
- **Lemma 3 (Bipartite Parity):** Sound. $\Phi_W \oplus \Phi_B = \text{stm}$ and $L_R = 18 + (d_1 + d_2) - (d_0 + d_3)$ verified algebraically and computationally.
- **Lemma 4 (Check Leaves & Exact `wchk == bchk` Identity):** Sound. Expanded all 4 `(w0, b0) ∈ {0,1}^2` terms identically (`3, 2, 2, 2` coefficients) confirming `N_cand^{wchk}(R) == N_cand^{bchk}(R)` for every $R$, with grand total `1,371,168` each and `0` outgoing staying moves.
- **Lemma 5a & Theorem 5 (Exact 51 Retro-Blocked Traps $\mathcal{B}_{51}$):** Sound. Verified that every single-check candidate has a legal non-check 1-ply predecessor outside $\mathcal{B}_{51}$, and that the 22 analytical templates (`20` non-empty) partition the exact `51`-element solution set of $(\star)$ (`27` BTM + `24` WTM) with `0` omissions. Also verified the WTM/BTM asymmetry explanation (`WTM - BTM = +2,740 = +2,737 candidates + 3 fewer retro-traps`) due to $S_0$ being WTM and vertical colour-swap preserving $\Phi_W \oplus \Phi_B$.
- **Lemmas 6.1–6.4 (Constructive Reachability & Connectivity Sufficiency):** Sound. Verified Lemma 6.1 (`162/162` canonical hubs replayed from $S_0$ in `python-chess`, max 18 plies), Lemma 6.2 (2-token spanning-tree distance-minimality argument checked across all degenerate cases), Lemma 6.3 (independently recomputed $K(M_0)$ 2-connectivity, 6 cut-pairs, 8 non-free pairs, `MID_5` / sanctuaries, and `4,544 + 6 = 4,550` bad-pair escapes), and Lemma 6.4 (evacuation induction $O(P) \in \{4,3,2,1\} \to 0$ with anti-trap avoidance of $\mathcal{B}_{51}$, corroborated exhaustively across all `25,452,174` states by both independent BFS implementations).
- **Hygiene:** Confirmed zero `.exe` files inside `experiments/034-pawns-at-home-32man/` and `14/14` SHA-256 file checksums match `034/README.md`.

---

## Saved Verification Files (`experiments/007-spotchecks/Q-side2-exact/`)
- Clean-room code: `vq_formula_pawns32.py`, `vq_bfs_pawns32.cpp`, `vq_audit_pawns32_movegen.py`, `vq_pawns32_exact_formula.py`, `vq_compare_pawns32.py`
- Raw logs & JSONs: `vq_formula_pawns32_output.txt`, `vq_formula_pawns32.json`, `vq_bfs_pawns32_output.txt`, `vq_bfs_pawns32.json`, `vq_audit_pawns32_movegen_output.txt`, `vq_pawns32_exact_formula_output.txt`, `vq_compare_pawns32_output.txt`
- Out-of-tree artifacts: `D:\tools\tmp\vq_exact\vq_bfs_pawns32.exe`, `D:\tools\tmp\vq_exact\pawns32_movegen_50k.tsv`
