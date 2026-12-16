# Experiment 045 — Milestone 1 Independent Mathematical Verification Report (`REPORT_M1.md`)

- **Verifier:** `@verifier-math` (Independent Verifier #1; strictly independent of `@theorist`, `@builder`, and `@verifier-exact`)
- **Audited Targets:**
  - [run_capped.ps1](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/run_capped.ps1) & [run_capped_selftest.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/run_capped_selftest.txt)
  - [SPEC_R3.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SPEC_R3.md)
  - [SOUNDNESS_PROOF.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SOUNDNESS_PROOF.md)
  - [m1_theory/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/) (`stress_test_b2.py`, `audit_and_proj_b2.cpp`, outputs, `cpu_cap_verification.log`)
- **Date:** 2026-12-09
- **Overall Milestone 1 Verdict:** **PASS (UNCONDITIONAL)** — Zero mathematical gaps, zero spec ambiguities, zero false exclusions across `216,321` known-legal corpus FENs + `397` proof-game intermediate plies + `189,684` independent biased adversarial legal plies (`0 / 406,402` total legal positions evaluated by `@verifier-math`, plus `165,476` plies by `@theorist`), `100%` digit-for-digit agreement on all shared legal corpora and 1M Tromp HT projections, and both minor editorial typos caught in our initial audit (`#8`) were cleanly fixed and re-verified (`#11`).

Every claim below carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`) per [AGENTS.md](file:///c:/Users/eljay/Music/Chess%20Positions/AGENTS.md).

---

## 1. Audit of `run_capped.ps1` CPU-Cap & Slot-Mutex Launcher (`PASS`)

Line-by-line inspection of [run_capped.ps1](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/run_capped.ps1) (466 lines) and [run_capped_selftest.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/run_capped_selftest.txt) confirms (`PROVEN` from source + `COMPUTED` from live logs):

1. **Truly Started Capped (0 Uncapped Instructions):** `CappedLauncher.Start` invokes Win32 `CreateProcessW` with `BELOW_NORMAL_PRIORITY_CLASS (0x4000) | CREATE_SUSPENDED (0x4) | CREATE_NO_WINDOW`. Before calling `ResumeThread`, it calls `SetProcessAffinityMask` (`1` for Slot A / CPU 0; `2` for Slot B / CPU 1), `SetPriorityClass(BELOW_NORMAL_PRIORITY_CLASS)`, and explicitly verifies `GetProcessAffinityMask == affinityMask && GetPriorityClass == 0x4000` — terminating the suspended child immediately on any mismatch.
2. **Wrapper & Grandchild Inheritance:** Lines 61–67 cap the PowerShell launcher process itself to `BelowNormal` and `$affMask` before `Add-Type` (capping even `csc.exe`), and force single-threaded environment variables (`OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`, `PYTHONDONTWRITEBYTECODE=1`). Live selftest output confirms grandchild `python.exe` processes inherit `prio=0x4000` and `aff=1/2`.
3. **Strict `<= 2`-Thread Swarm Ceiling & Deadlock-Free I/O:** Per-slot OS mutexes (`Local\ChessPos045_SlotA`, `Local\ChessPos045_SlotB`, released in `finally` with `AbandonedMutexException` handling) serialize each slot across all swarm agents (empirically exercised when our `verify_theorist_m1` queued cleanly behind `@verifier-exact` on Slot B!). Async `Task.Run` stdout/stderr pipe readers start before `ResumeThread` (200 KB pipe selftest passes with 0 deadlock), and live `Get-Process` snapshots are appended to `-LogFile`.
4. **Live Cap Compliance:** Every single run in [m1_theory/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/cpu_cap_verification.log) (12 entries) and [verify_theory/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/cpu_cap_verification.log) (6 entries) shows `PriorityClass=BelowNormal`, `prePriority=BelowNormal(0x4000)`, and `ProcessorAffinity=1` (Slot A) or `2` (Slot B).

---

## 2. Line-by-Line Mathematical Audit of `SPEC_R3.md` & `SOUNDNESS_PROOF.md` (`PASS`)

### 2.1 Audit of `SPEC_R3.md` (`PROVEN` unambiguous)
1. **Close-Range Attacker Definition (§3.1–3.2):** `W_1 = A_orth(s_K)`, `W_2 = A_diag(s_K)`, `W_3 = A_knight(s_K)` are pairwise disjoint, with `W_pawn(s_K) = {(f_K ± 1, r_K + 1)} ∩ ({0..7} × {2..7}) ⊆ W_2(s_K)`. Because each square holds at most one piece, `k_loc = k_p + k_orth + k_diag + k_kn` has zero double counting on `W_pawn`. Rank-1 king (`W_pawn` on rank 2), rank-6 king (`W_pawn` on rank 7), and rank-7/8 king (`W_pawn = ∅`) boundaries are exact. Non-attacking adjacent pieces (`b`/`p` orth, `r` diag, `p` behind king, `k`) contribute `0`.
2. **Fixed Black Close-Range Attackers (`k_fix`, §4.2):**
   - Fixed castling rook `h8` (`k ∈ bc`) attacks `s_K ∈ {g8, h7}` (`k_fix = 1`, forcing `k_unfix = 0`), NOT `g7` (diagonal) or `f8/h6` (distant).
   - Fixed castling rook `a8` (`q ∈ bc`) attacks `s_K ∈ {a7, b8}` (`k_fix = 1`).
   - Fixed EP pawn `(b_f, 5)` (`ep = (b_f, 6)`) attacks `s_K ∈ {(b_f - 1, 4), (b_f + 1, 4)}` (`k_fix = 1`). Confirmed both theoretically and via constructive legal games (`ep_fixed_pawn_checks_stm_king_WTM/BTM`) and real legal corpora (`8` hits across Tromp 1M #1/#2 & C6 `deltaU`) that a strictly legal EP capture CAN resolve check from the checking EP pawn, so `k_fix = 1` positions ARE legally reachable and MUST survive `B2` with `k_unfix = 0`! *(Remark: by contrast, an unmoved castling rook on `a8`/`h8` can never legally deliver a close-range check because close-range attacks cannot be discovered, though it CAN deliver a distant discovered check — witnessed in `independent_b2_attack_output.txt:15-16`. Nevertheless, `R_3 = R_2 ∩ {k_loc <= 1}` must count `rh8`/`ra8` as `k_fix = 1` on `{g8,h7,a7,b8}` for exact spec fidelity.)*
   - Pairwise disjointness of `{g8, h7}`, `{a7, b8}`, and rank-4 `{(b_f ± 1, 4)}` guarantees `k_fix ∈ {0, 1}` identically.
3. **EP Branch-R & Overlapping Local Zones (§4.1, §4.3):**
   - Branch R (`b_f ∈ {1..6}`, `w_f = b_f + 1`) forbids `'P'` only on `(b_f - 1, 5)`; `SPEC_R3.md:56,161` explicitly states `s_k`, `s_K`, and unfixed `'p'` remain permitted on `(b_f - 1, 5)`.
   - On any overlapping square `s ∈ Z_loc(s_k) ∩ W_loc(s_K)`, White pieces obey `Z_loc(s_k)` exclusions, Black pieces obey `W_loc(s_K)` attacker counting, and single-piece occupancy makes them mutually exclusive. Knight-jump kings (`s_K ∈ Z_3(s_k) ⇔ s_k ∈ W_3(s_K)`) are explicitly deducted from both `Z_3` and `W_3` (`SPEC_R3.md:202`).
4. **8-Ray Truncation & Overlap (§4.4):** When `s_K` lies along ray `r` of `s_k` at distance `d_K >= 2`, `board[s_K] = 'K'` permanently truncates ray `r` to `d <= d_K - 1` (0 checking events when `d_K = 2`). Active ray mask squares `M` hold `'.'` or White sliders, contributing `0` to `k_loc` while being deducted from any intersected `W_1, W_2, W_3, W_pawn` and colour pools.
5. **Exact Symmetries & Subcase Pair Counts (§4.1, §4.5):**
   - `case 000`: `4×60 + 24×58 + 36×55 = 3,612` valid ordered pairs. L–R reflection `μ(f, r) = (7 - f, r)` is fixed-point-free (`7 - f != f`) and preserves every predicate of `R_0B, R_0AB, R_1B, R_3`, yielding exactly `1,806` canonical pairs (`f_k ∈ {0..3}`) with weight `2`.
   - `(-, -, EP)`: only the union `Branch L ⊔ Branch R` mirrors across `b_f ↔ 7 - b_f`.
   - All 30 castling subcases (`wc != -` or `bc != -`): NO L–R symmetry assumed; verified exact `noEP` pair counts (`1` when both castling, `55/55/52` for `K/Q/KQ` alone, `57/57/56` for `k/q/kq` alone).
6. **Exact `044` Reference Constant Audit (§5.1):** Every single 37..46-digit reference integer in `SPEC_R3.md:147,226-236` was independently verified digit-for-digit against `experiments/044-hybrid-bound/m2_exact/` (`m2_exact_counts.json`, `out_d1_local.txt`, `out_d1_local_modea.txt`, `out_d1_r1_r2_case000.txt`) — `0` discrepancies.
7. **Editorial Defect Caught & Verified Fixed:** Initial audit (`#8`) caught a comment typo at `SPEC_R3.md:250` calling `(a7, h2)` "opposite colour" (`a7=(0,7)` and `h2=(7,2)` are both dark, i.e. same colour). Fixed by `@theorist` (`#11`) and re-verified at `SPEC_R3.md:250`.

### 2.2 Audit of `SOUNDNESS_PROOF.md` (`PROVEN` sound)
1. **Lemma 1.1 (Unblockability) & Corollary 1.2:** Every close-range attack (`W_1, W_2, W_3, W_pawn`) has zero intervening squares, so it cannot be blocked or discovered; since the opponent's king stands on the same square `s*` in `P_{T-1}` and `P_T` and cannot be in check in `P_{T-1}`, every square in `S_atk(P_T)` must be a landing square of a newly placed non-king piece of the moving colour `C`. Airtight (`PROVEN`).
2. **Theorem 1.3 (Exhaustive 8-Case FIDE Analysis):** Checked every FIDE move type (Articles 3.1–3.8):
   - **(a) `T = 0` (`S_0`):** Initial audit (`#8`) caught a factual typo in `SOUNDNESS_PROOF.md:54` listing 11 squares including `c1, g1` and calling `c2, g2` empty. Fixed by `@theorist` (`#11`) and re-verified at `SOUNDNESS_PROOF.md:54` to the exact 9 squares `W_1(e1)={d1,f1,e2}`, `W_2(e1)={d2,f2}`, `W_3(e1)={c2,g2,d3,f3}` (7 White pieces, 2 empty `d3,f3`, `k_loc = 0`).
   - **(b)–(e) Quiet, normal capture, pawn single/double push, promotion/underpromotion (`Q/R/B/N`):** At most 1 square gains a `C`-piece -> `|S_atk| <= 1`. Sound.
   - **(f) Castling (`O-O`, `O-O-O`):** Two squares gain `C`-pieces (`v_K` gets king, `v_R` gets rook); king cannot attack `s*` (`adjK`), and vacating `u_K, u_R` cannot discover close-range checks -> `|S_atk| <= 1`. Moreover, verified the sharpened remark (`k_loc = 0` identically after castling, since every square of `A_orth(v_R)` is `u_K`, `v_K`, or adjacent to `u_K`). Sound.
   - **(g) En passant capture:** Empties `u` and `w`, places pawn only on `v`; vacating two squares cannot discover close-range attacks -> `S_atk ⊆ {v}` -> `k_loc <= 1`. Sound.
   - **(h) Non-castling king move:** Places king only (`adjK`), vacates `u_K` -> `k_loc = 0 <= 1`. Sound.
3. **Lemma 2.1 & Theorem 2.2 (`flip` Invariance & Exact Doubling):** Exact bijection on all 4 close-range sets (`(f_k ± 1, r_k - 1) <-> (f_K ± 1, r_K + 1)`), proving `L ⊆ R_3 ⊆ R_2` and `|L| <= |R_3| = 2|R_3^WTM|` with `m_{R_3} ≡ 1` and zero assumption that `|L_WTM| = |L_BTM|`. Sound.
4. **Lemmas 3.1–3.3, Theorem 3.4 & §4 (Decompositions & 256-Bit Safety):** Independently verified the exact Signed Local IE identity $\sum_{u=0}^n (-1)^{u-1}(u-1)\binom{n}{u} = \mathbf{1}[n \le 1]$ for $n = 0, 1$ and $n \ge 2$, mutual disjointness of White/Black designated squares on `Z_loc ∩ W_loc`, and the 256-bit headroom bounds ($\sum_{u=0}^{16}|u-1|\binom{16}{u} = 7\cdot 2^{16}+2 < 2^{19} < 2^{20}$, worst-case signed intermediate $< 2^{196} \ll 2^{255}$). Sound.

---

## 3. Independent Adversarial Counterexample Search & Boundary Replays (`COMPUTED` — `PASS`)

All verifier scripts were written strictly from FIDE rules and `SPEC_R3.md` without sharing code with `@theorist`:

1. **Independent Constructive Boundary Witnesses & Controls ([independent_b2_attack.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_b2_attack.py) → [independent_b2_attack_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_b2_attack_output.txt)):**
   - **`15 / 15` PASS** independent FIDE-legal games replayed strictly from `S_0` (`0` null moves): close-N + far-Q double check, close-B + far-R, close-P + far-R, ALL 4 promotion double checks (`=Q`, `=R`, `=B`, `=N`), EP close-pawn + far-rook double check, **EP double-discovered far+far double check (`k_loc=0, k_all=2` via `exd6 e.p.++`)**, WTM & BTM strictly-legal EP where the fixed EP pawn checks the STM king (`k_loc=1, k_fix=1`), `O-O+` & `O-O-O+` (`k_loc=0, k_all=1`), and unmoved castling rook (`k ∈ bc`) distant discovered check (`k_loc=0`) + close-N double check (`k_loc=1, k_all=2`).
   - **`14 / 14` PASS** positive illegal controls (`k_loc = 2` and `3`, covering `p+p`, `p+n`, `p+q`, `n+n`, `n+r`, `r+b`, fixed `rh8+n`, fixed `ra8+b`, fixed `ep+n`, BTM mirrors) + negative controls (`k_loc = 0` non-attacking surrounding pieces, `k_loc = 1` fixed `ra8` + non-attacking pawn).
2. **Independent Adversarial Biased Legal-Game Fuzzer ([independent_b2_attack_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_b2_attack_output.txt)):**
   - `1,650` adversarial legal games across 5 strategies (`check_storm`, `king_swarm`, `promo_ep_chaos`, `castle_attack`, `deep_random_mix`, seeds `2026120901..2026120905`), totaling **`189,684` legal plies** (`94,749` WTM, `94,935` BTM).
   - **Result:** **`0 / 189,684` B2 counterexamples (`k_loc >= 2`)**, **`0 / 189,684` evaluator mismatches** (`python-chess` `attackers()` vs raw coordinate evaluator), **`0 / 37,879` `flip` invariance mismatches**.
   - Coverage: `15,580` legal `k_loc == 1` positions hitting every attacking piece class (`knight:n=4,166`, `orth:r=3,035`, `pawn:p=2,916`, `diag:b=2,450`, `orth:q=1,538`, `diag:q=1,475`) and every non-king/non-castle move type (`piece_quiet=8,986`, `piece_capture=3,284`, `pawn_push=2,123`, `pawn_capture=486`, `pawn_double_push=290`, `promo_Q=168`, `promo_N=93`, `promo_R=90`, `promo_B=43`, `ep_capture=17`; `castle=0`, `king_move=0` confirming Theorem 1.3(f,h)!); **`83` legal double checks** (`81` with `k_loc=1`, `2` with `k_loc=0`, `0` with `k_loc>=2`); **`875` legal EP positions** including **`20` fixed-EP-pawn close checks**; **`6` unmoved castling rook distant checks** and **`0` close checks**.
3. **Independent Replay of `@theorist`'s M1 Games & Proof-Game Intermediate Plies ([verify_theorist_m1.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/verify_theorist_m1.py) → [verify_theorist_m1_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/verify_theorist_m1_output.txt)):**
   - Replayed all **`16 / 16`** constructive games in `m1_theory/stress_test_b2.py` (`348` total plies, `0` null moves) from `S_0` in `python-chess`: every intermediate ply passes `k_loc <= 1` and `flip` invariance, and every final 4-field D1 FEN, `k_loc`, `k_all`, and `k_fix` matches `m1_theory/stress_test_b2_output.txt` character-for-character.
   - Independently verified all **`24 / 24`** controls in `m1_theory/stress_test_b2.py` and all **`397 / 397`** intermediate plies of `003-hypotheses-verification/proof_games.json` + C6 witness (`0` B2 violations).

---

## 4. Independent 10-Corpus Legal Sweep & 1M Tromp HT Cross-Check (`COMPUTED` + `ESTIMATED` — `PASS`)

Compiled and ran independent C++20 tool [independent_audit_and_ht.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_audit_and_ht.cpp) (`-Wall -Wextra`, `0` warnings; binary out-of-tree at `D:\tools\tmp\045\v_math\independent_audit_and_ht.exe`) → [independent_audit_and_ht_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_audit_and_ht_output.txt), programmatically reconciled against [m1_theory/audit_and_proj_b2_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/audit_and_proj_b2_output.txt) in [verify_theorist_m1_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/verify_theorist_m1_output.txt):

1. **10-Corpus Known-Legal Audit (`COMPUTED`):**
   - Swept **`216,321` legal FENs** (all 9 corpora audited by `@theorist` [`216,271`] + `pilot1k_002_50` [`50`]): **`0 / 216,321` false exclusions** across `R_2, B2, R_0B, R_0AB, R_1B, R_3`, and `R_3_all32_rays`; **`0` parse errors, `0` raw-vs-`flip` `k_loc` mismatches, `0` EP branch uniqueness errors (`470 / 470` unique branch), `0` `k_fix` invariant errors**.
   - Legal check anatomy: `k_loc = (0: 170,929, 1: 45,392, 2+: 0)`; **`3,807` real legal double checks** (`3,566` with `k_loc = 1`, `241` with `k_loc = 0`, `0` with `k_loc >= 2`); **`8` real legal `k_fix = 1` fixed-EP-pawn checks** (`4` Tromp 1M #1, `2` Tromp 1M #2, `2` C6 `deltaU`); `0` legal `k_fix_rook = 1`.
   - **Exact 9-corpus reconciliation with `@theorist`:** `9 / 9` corpora match identically on `N`, `kloc(0/1/2+)`, and `kfix1`.
2. **1,000,000-Draw Tromp Horvitz–Thompson Projection (`ESTIMATED`, `sortedRnd1mFENs`, `N = 1,000,000`, `bad_m = 0`, `flip_err = 0`, `kfix_err = 0`):**
   - Every shared metric (`23 / 23` full/subtotal/`k_loc` rows + `6 / 6` WTM/2×WTM slice rows + `2 / 2` pooled `{a1,h1}/{d4,e4}` sums) matches `@theorist`'s `audit_and_proj_b2_output.txt` identically (`0` discrepancies):

| Set (`2 × WTM` D1) | Raw Hits (1M) | Direct HT Estimate (`ESTIMATED`) | HT SE | Ratio-Anchored onto Exact `044` (`ESTIMATED`) | B2 Cut vs `044` |
|---|---:|---:|---:|---:|---:|
| **`R_0B`** (`all 32` / `000` / `other31`) | `186,082` (`183,898` / `2,184`) | `1.588985e45` (`1.570987e45` / `1.799768e43`) | `3.3475e42` | `1.592789e45` | `-20.293%` vs `R_0` |
| **`R_0AB`** (`all 32` / `000` / `other31`) | `151,731` (`150,031` / `1,700`) | `1.295160e45` (`1.281173e45` / `1.398674e43`) | `3.0838e42` | `1.299642e45` | `-20.477%` vs `R_0A` |
| **`R_1B`** (`all 32` / `000` / `other31`) | `113,169` (`110,985` / `2,184`) | `9.644266e44` (`9.464289e44` / `1.799768e43`) | `2.7196e42` | `9.680667e44` | `-20.361%` vs `R_1` |
| **`R_3`** (**`all 32`** / `000` / `other31`) | **`91,489`** (`89,789` / `1,700`) | **`7.793339e44`** (`7.653471e44` / `1.398674e43`) | **`2.4735e42`** | **`7.825150e44`** (**`1.6222×` Öst.**) | **`-20.579%` vs `R_2`** |
| `R_3_000only` / `R_3_all32_rays` | `91,886` / `90,855` | `7.826515e44` / `7.741553e44` | `2.4782e42` / `2.4662e42` | — | — |

   - Empirical `k_fix` sanity check on 1M Tromp draws: `50` positions in `R_2` have `k_fix = 1`, of which `23` survive `R_3` (`k_unfix = 0`) and `27` are excluded by B2 (`k_loc >= 2`), confirming empirically why exact `k_fix` accounting is essential in `counter/` and `verify_exact/`.

---

## 5. Hygiene & Safety Compliance Check (`PASS`)

- **Zero contact** with `D:\tools\runs\big9e8` or `experiments/018-big-run`.
- **Zero repo binaries/caches:** Recursive scan confirms `0` `.exe`, `.o`, `.obj`, `.pyc`, `.pyo`, or `__pycache__` files under `experiments/045-two-king/`. Out-of-tree binary placed strictly in `D:\tools\tmp\045\v_math\`.
- **Saved evidence under `experiments/045-two-king/verify_theory/`:**
  - [independent_b2_attack.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_b2_attack.py) → [independent_b2_attack_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_b2_attack_output.txt)
  - [independent_audit_and_ht.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_audit_and_ht.cpp) → [compile_audit_ht.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/compile_audit_ht.txt) (`0` warnings) & [independent_audit_and_ht_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/independent_audit_and_ht_output.txt)
  - [verify_theorist_m1.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/verify_theorist_m1.py) → [verify_theorist_m1_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/verify_theorist_m1_output.txt)
  - [cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/cpu_cap_verification.log)

**Milestone 1 Verdict: UNCONDITIONAL PASS.** Standing by for Phase 2 (Milestone 5 final `SUMMARY.md` / hygiene / draft-`CLAIMS` audit).
