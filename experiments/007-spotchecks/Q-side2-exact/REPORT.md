# Combined Independent Clean-Room Verification Report V-Q (Missions A & B)

- **Verifier:** V-Q (`verifier-exact`)
- **Date:** 2026-12-07
- **Scope:** Independent clean-room verification of BOTH exact-count milestones:
  - **Mission A (Task 4):** Exact 32-man "Pawns-at-Home" reachable count `D1_home(32)` in `experiments/034-pawns-at-home-32man/` — full details in [`REPORT_pawns32.md`](REPORT_pawns32.md).
  - **Mission B (Task 5):** Exact 4-man reachable count `D1(4)` (all 7 verification layers from `experiments/031-exact-4man-design/README.md` §5) in `experiments/035-exact-4man-count/` — full details in [`REPORT_d1_4.md`](REPORT_d1_4.md).
- **Overall Verdict:** **BOTH MISSIONS PASS WITH ZERO DISCREPANCIES.**

---

## Executive Summary Table (`PROVEN` + `COMPUTED`)

| Mission | Target Quantity | Verified Exact Count | Critical Catches & Independent Checks | Detailed Report | Verdict |
|---|---|---:|---|---|---|
| **Mission A (Task 4)** | `D1_home(32)` (32-man pawns-at-home, D1) | **`25,452,174`** (`12,727,457` WTM + `12,724,717` BTM; `25,452,225 - 51` retro-stalemate traps; max depth `29`; `202,339,241` directed edges) | Clean-room formula + exhaustive 1-ply retro solver + bitboard C++ forward BFS + `50,000`-state `python-chess` move-gen audit (`397,978` moves, `0` mismatch) + line-by-line audit of `proof.md`, `162/162` replayed hubs, `51/51` zero-filter `python-chess` retro-0 witnesses, `648/648` rook cells, `16/16` castling masks, `30/30` depth layers, `14/14` SHA-256 checksums (`0` discrepancies) | [`REPORT_pawns32.md`](REPORT_pawns32.md) | **PASS** |
| **Mission B (Task 5)** | `D1(4)` & `D1(<= 4)` (all 4-man positions, D1) | **`D1(4) = 1,027,108,846`** (`WTM = BTM = 513,554,423`; `NC = 1,026,864,320`, `C = 159,794`, `EP = 84,732`; `U_4 = 8,379,682`; `GAP_FINAL = 0`) and **`D1(<= 4) = 1,031,004,320`** | **Caught & fixed 2 pre-fix defects:** (1) Clean-room Layer 3 Arch A ($\Phi$-only, `3,612` kk) discovered & proved the **40-position $\Psi$-asymmetry theorem** (`KRPvK, KRRvK, KQRvK, KRvKN`, `10` full each, refuting `031` §2.1 / `C30`'s `4×` symmetry claim and reducing `035`'s initial `Arch A-LR` `1,027,108,886` by `-40` to **`1,027,108,846`**); (2) `manifest.json` `finalize_output.txt` SHA mismatch. After `@exact4` upgraded `035` to full Arch A (`3,612` kk) and clean `70/70` manifest, all 7 layers passed with **0 discrepancies**, including **100% state-by-state set identity** across all `1,035,488,528` states (`|VQ \ 035| = 0`, `|035 \ VQ| = 0`), `4,137,088/4,137,088` C++ zero-filter `U_1`, `50,000` stratified `python-chess` `U_1`, `100%` of `U_2+` (incl. unique depth-3 `8/8/1Pk5/8/B7/1K6/8/8 b - -`), `100%` of `226,316` castling & `87,572` EP, `28/28` Lippold monotonicity, and `70/70` SHA-256 hashes | [`REPORT_d1_4.md`](REPORT_d1_4.md) | **PASS** |

---

## Governance, Hygiene & Integrity Checks
- **Clean-room independence:** All verification solvers, BFS engines, retro engines, and formula checks in `experiments/007-spotchecks/Q-side2-exact/` were written from first principles without copying code from `experiments/034-pawns-at-home-32man/` or `experiments/035-exact-4man-count/`.
- **Big-run protection & compute discipline:** Strictly `<= 2` threads at `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`) under coordinator compute grants; zero files modified outside `experiments/007-spotchecks/Q-side2-exact/` and `D:\tools\tmp\vq_exact\`.
- **Repo hygiene:** Confirmed **0 `.exe` files** in `experiments/034-pawns-at-home-32man/`, `experiments/035-exact-4man-count/`, and `experiments/007-spotchecks/Q-side2-exact/` (all compiled binaries stored out-of-tree under `D:\tools\tmp\vq_exact\`).
- **Saved logs:** Every single computation, audit, and reconciliation cited in `REPORT_pawns32.md` and `REPORT_d1_4.md` has its corresponding raw UTF-8 output log saved directly in `experiments/007-spotchecks/Q-side2-exact/`.
