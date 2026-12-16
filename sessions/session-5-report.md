# Session 5 report (2026-12-04/05, Gemini)

Permissions & rules followed: added the "No saved log = not done" rule to `AGENTS.md` (edited only that line and "Likely opportunities"); no third-party installs, nothing on C:, nothing posted or submitted; `D:\tools\src\texel-patched` untouched; big run NOT started. Every new claim was independently verified by a subagent that did not produce it: V-K1 (Task 2 / C23), V-K2 (Task 3 / C24 and C20).

## Plain-English summary
1. **Upper bound proof (C19) is sound and cross-model verified:** our independent audit and 1.26M-ply adversarial search found zero gaps or counterexamples, so `5.2776 × 10^45` stands firmly proven.
2. **All 24 unresolved pilot positions are now settled (23 legal, 1 proven illegal):** 23 of the 24 were caused by a self-inflicted pipeline setting (`TEXEL_PATCH_NFI=1` left on during Stage 2), and the 24th (#13) is mathematically impossible due to a bishop trapped behind pawns.
3. **Our 10-million-draw pilot now has 0 unknowns and matches Österlund:** `4.823004 × 10^44`, 95% CI `[4.810653 × 10^44, 4.835355 × 10^44]` (`±0.256%`, `-0.11 SE` from Österlund's `4.823692 × 10^44`).
4. **The big-run bottleneck is solved automatically:** turning off `TEXEL_PATCH_NFI` for Stage 2 (keeping it on in Stage 1 for soundness, plus a 1-ply fallback for C10 traps) cuts unresolved positions 24×, from `0.84%` to `0.035%`, matching Österlund's `0.017%`.
5. **First genuinely new exact count achieved:** there are **exactly `3,888,250`** legally reachable 3-piece chess positions (`3,895,474` with ≤ 3 pieces), discovering 344 previously missed unreachable positions (including 12 two-ply deadlocks) and independently verified from scratch.

## Recommendation on the Big Run (`experiments/018-big-run`)
**YES — start the big run, *after* applying the small Stage-2 fix to `pipeline.py` (do NOT run `run_big.cmd` as currently packaged).**

- **Why NOT as-is**: `experiments/018-big-run/pipeline.py` + `big_run.json` currently pass `TEXEL_PATCH_NFI=1` and Stage-1's NFI-generated `extKernel` into Stage 2, which would reproduce the `0.84%` unknown rate (~210 artificial unknowns in 25,400 positions) and leave the honest interval wider than Österlund's.
- **Why YES once fixed** (a ~20-line change to `pipeline.py`, no change to `texel-patched` needed):
  1. Keep `TEXEL_PATCH_EP=1` and `TEXEL_PATCH_NFI=1` in **Stage 1** (preserving 100% of C9/C10 Stage-1 soundness).
  2. Feed **bare FENs** (`fen4 + " 0 1"`) into **Stage 2** and retries with `TEXEL_PATCH_EP=1` and **`TEXEL_PATCH_NFI` unset**, never trusting a Stage-2 `illegal:` verdict (treating it as `unknown:` and running a 1-ply `revmoves` predecessor fallback, which solves the C10 witness in 0.57 s).
  3. Re-run a quick smoke + crash test on the updated `pipeline.py`, then launch the `9 × 10^8` run:
     - At **`π = 0.0005`** (~25,400 Stage-2 positions, ~4–5 days): expected ~4–9 genuinely hard/illegal positions → **1.65×–2.13× narrower than Österlund** even if left unresolved, and **2.26×–2.56× narrower** (`±0.031%–0.036%` vs `±0.080%`) once those ~4–9 positions are settled.
     - At **`π = 0.001`** (~50,800 Stage-2 positions, ~5–6 days, recommended if you want maximum tightening): expected ~9–18 hard positions → **2.55×–2.75× narrower** (`±0.029%–0.032%`) once settled.

---

## Status of Session 5 Tasks

| # | Task | Result | Verification & Evidence |
|---|---|---|---|
| 1 | Independent review of C19 (`experiments/019-condition-p`) | **Verdict: SOUND** → C19 marked **cross-model verified**. Audited every step of `proof.md`, `CountChess.hs` (e7882b7), `Chess/Position.hs`, `count_bc.py`; fresh clean-room audit & 10,600-game adversarial search (`1,258,721` plies, `2,724,354` legal-move checks, `19,168` promotions, `15,852` captured promoted pieces, `4,466` strict D1 EP positions incl. `2,061` BTM, `352,586` coverage+flip checks, exhaustive 729 single-file / 6,561 EP-table / 1.20M army checks): **0 violations, 0 counterexamples**. | `experiments/021-c19-independent-review/` (`README.md`, `c19_adversarial_audit.py`, `c19_audit_output.txt`), C19 |
| 2 | Settle all 24 pilot unknowns (`experiments/017`) + automatic big-run method | **23 LEGAL, 1 ILLEGAL (#13), 0 UNKNOWN.** All 23 `"No possible last move"` failures were caused by `TEXEL_PATCH_NFI=1` leaving `rem_caps = 0` in Stage 2; unsetting NFI for Stage 2 solves all 23 automatically (median 11.7 s, max 228.2 s, all replayed in `python-chess`). Position #13 (`4R1b1/.../K5Pq/8 w - -`, `m = 3`) is **PROVEN ILLEGAL** via `bh3`/`Pg2`/`pg4` temporal cycle + local opposing-file potential. Settled `10^7` pilot: **`4.823004e44`**, 95% CI **`[4.810653e44, 4.835355e44]`** (`±0.256%`). Automatic method drops unresolved rate 24× to `0.035%`. | **VERIFIED by V-K1** (`experiments/007-spotchecks/K-session5-unknowns/REPORT.md`: ALL 4 ITEMS PASS; 23/23 replays, NFI A/B, 7.83M-node clean-room DFS for #13, 40/40 estimate/projection lines, C10 fallback replay). `experiments/022-pilot-unknowns/`, C23 |
| 3 | Exact 3-piece count `D1(3)` (`experiments/020`) | **`D1(3) = 3,888,250`** (`3,888,056` no-castling + `194` castling-right; `3,895,474` for `≤ 3` men with `D1(2) = 7,224`). Discovered **344** unreachable 3-man positions missed in Session 4 (`252` edge-blocked bishop checks, `80` opp-king corner retro-stalemates, `12` two-ply unreachable `KBK otm`). Certified by 1-core C++ BFS + 274 replayed full proof games (`proof_games_3man.jsonl`, 25.9 s) + exhaustive retro checks. | **VERIFIED by V-K2** (`experiments/007-spotchecks/L-session5-exact3/REPORT.md`: PASS WITH ZERO DISCREPANCIES; independent C++ BFS, 274/274 replays, 194/194 direct castling proof games, zero-filter `python-chess` 1-ply/2-ply audit of all `3,340` unreachables, 20k-state move-gen audit). `experiments/023-exact-3man-count/`, C24 |
| 4 | Wrap-up | Updated `AGENTS.md` (Integrity rule + Likely opportunities), `HANDOFF.md`, `LOG.md`, `CLAIMS.md` (C19/C20/C21/C22 updates + C23, C24), this report, and committed. | |

## Choices made without the owner (also logged in `LOG.md`)
- Left `experiments/018-big-run/` untouched (did not modify or start the big run) and documented the exact Stage-2 fix required before starting it.
- Left `D:\tools\src\texel-patched` unmodified (verified byte-identical to Session 2b's `texel_session2b_v3.patch`), since the Stage-2 fix requires only changing how `texelutil` is invoked between Stage 1 and Stage 2.
- Built the 274 `D1(3)` proof games with a lightweight 1-core `python-chess` cooperative sweeper + A* steerer (25.9 s total) rather than `texelutil` (which is slow on 29-capture endgames).
