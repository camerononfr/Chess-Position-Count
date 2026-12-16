# Project Log

Append-only dated log. Never rewrite past entries; append corrections if needed.

---

## 2026-12-03 — Session 1 (Level 1 Groundwork)

1. **Environment audit**:
   - Windows 11 Home 10.0.26300; Intel Core i5-12400F (6 physical cores / 12 logical); 31.83 GB RAM (~17.1 GB free).
   - Disk: `C:` 8.78 GB free (after cloning repos), `D:` 1,720.22 GB free, `E:` 305.01 GB free.
   - Installed: Git 2.56.1 (plus Git's `bash`/`perl`/`awk`), Node.js v26.12.1 (`npm` 11.20.0), PowerShell 5.1, .NET Framework 4 `csc.exe`, `winget`, full HTTPS/GitHub network access.
   - Missing: GHC/Cabal/Stack, C/C++ compilers (`g++`/`clang++`/`cl`), CMake/Make, Python 3, Rust, WSL. Deferred installing heavy toolchains onto `C:` due to low free space (`8.78 GB`).

2. **Existing work cloned & studied** (`notes/existing-work.md`, `DECISIONS.md`):
   - Cloned `external/ChessPositionRanking` (HEAD `e7882b7`, 281.85 MB) and `external/texel` (HEAD `b1883f8`, 20.89 MB).
   - Fixed exact position definition in `DECISIONS.md` (D1): 4-field FEN with historical castling rights and **strictly legal** en passant rights (`TextIO::fixupEPSquare` / `Lossy FEN conversion`), matching both Österlund's estimate and Tromp's published 1M/2M estimates.
   - Verified `AGENTS.md` benchmarks directly against primary sources and recomputed estimator arithmetic locally (Perl `estimate.pl` on Tromp's 100 / 10k / 1M#1 files; Node.js recomputation of Österlund's `sample_estimate.py` matching `4.823692e44`, 95% CI `[4.819822e44, 4.827561e44]` to all printed digits).
   - **Key strategic finding (challenges `AGENTS.md` Opportunity #1)**: In Österlund's 2026 two-stage estimator, **98.99%** of variance (`a/(a+b) = 0.98985`) comes from Stage 1 raw sampling ($N_1 = 2.746\times 10^{15}$ in a $2.20\times 10^{53}$ space), while only **1.01%** comes from Stage 2 ($N_2 = 100\text{k}$, 17 manual proofs). Also noted 3 Stage 1 soundness caveats in `texel` (`proofgamefilter.cpp:279` `useNonForcedIrreversible=true`, `proofkernel.cpp:737` `nAllowedPromotions`, `proofgame.cpp:149,180` `includeAllEpSquares=false`).

3. **Experiment 001 — Exact reproduction of Tromp's rankable count & bijection** (`experiments/001-tromp-reproduction/`):
   - Native Haskell build blocked (no GHC). Implemented full zero-dependency Node.js (`BigInt`) port (`tromp_cpr.mjs`) of `CountChess.hs`, `CountNoProms.hs`, `Chess/Position/Ranking.hs`, `Data/Ranking.hs`, and `Legality.hs`.
   - Reproduced `cpr` total `8726713169886222032347729969256422370854716254` (18/18 sub-counts exact match), `CountChess.hs` HEAD `e7882b7` total `8727878536878208144190883427864082859392620550` (`+0.013354%`), and `CountNoProms.hs` `2891398339895958031893456691621753206624`.
   - Passed 100% of golden tests (`sortedRnd100`, `sortedRnd1k`, `sortedRnd10k` rank & unrank; 5,000 `sortedRnd100kLegalFENs` round-trips; `sortedRnd100Research` & `sortedRnd1kResearch`).
   - Confirmed `Ranking.hs` EP multiplicity bug (`sortedRnd1mFENs:495150`) and verified 10-ply unrankable legal EP witness (`1. d4 e5 2. Nf3 Nc6 3. Ng1 e4 4. Nf3 Nce5 5. dxe5 d5`, `ep=d6`, multiplicity 0 in `cpr`).

4. **Experiment 002 — 1,000-position fixed-seed pilot pipeline** (`experiments/002-pilot-pipeline/`):
   - Built FIDE legal move engine & proof-game verifier (`chess_rules.mjs`; `perft(1..4) = [20, 400, 8902, 197281]`, `3/3` `Texel.out.5` proof replays, 5-ply beam prover smoke test) and sound static + 1-ply retrograde illegality classifier (`classifier.mjs`; validated `0 / 112,754` false negatives on Tromp's 2M legal corpus, catching `24,500 / 77,693 = 31.53%` of `Legality.hs`-surviving illegals).
   - Sampled 1,000 uniform ranks with fixed seed `chess-positions-session1-pilot-1000-v1` (SHA-256 rejection sampling): `0` legal, `921` illegal (`92.1%`), `79` unknown (`7.9%`).
   - Honest 95% partial-identification interval for $L$: `[0, 8.3034e+44]` (estimated upper bound from `legal + unknown`: `6.8505e+44 ± 1.4529e+44`).

5. **Experiment 003 — Hypotheses 5(a) & 5(b) + Independent Verification** (`experiments/003-hypotheses-verification/`, `CLAIMS.md`):
   - Proved 5(a) (`bBh8` with `bPg7` + 4 symmetries; 13-ply contrast game `wBh8 + bPg7`; catches `1,833 / 77,693` `Legality.hs`-surviving illegals with `0 / 112,754` FN).
   - Formalized 5(b) into 5 crisp claims (C2–C5): refuted general enemy-half, inverted-file, 4-file flank, and single-file one-colour $\le 4$ caps with machine-verified legal proof games (all 8 on rank 7 & rank 2 in 159 plies; 7 per colour in `a..d` in 132 plies; 6 White on `d2..d7` in 67 plies); proved the exact capture-parametrized crossing bound $W_{>r} + B_{\le r} \le 8 + c_p$ ($\min \le 4$ when $c_p = 0$, sharp in 16 plies), $k_{\text{inv}} \le c_p$, and impossibility of 8 per colour simultaneously in `a..d`.
   - All 6 claims (C1–C6) independently verified from scratch by subagent `7596e8d3-80b2-4d95-ad0f-eff25f1b766f` and recorded in `CLAIMS.md`.

---

## 2026-12-03 — Session 2 (Gemini in Antigravity), reconstructed in session 2b

Session 2 hit a usage limit before writing to LOG/HANDOFF/CLAIMS. This entry was written by session 2b
(Claude) from the files it left (mtimes 18:55–20:35), its status messages (pasted by the user, treated
as unverified) and checks run in session 2b. Its state was committed as `124212c` ("Session 2, interrupted").
- Installed toolchains under `D:\tools` (see HANDOFF) and built texel and Tromp's code natively.
- `experiments/003…`: replayed the 5 hypothesis games + the 10-ply C6 game in python-chess (all pass).
- `experiments/002…`: resolved the 79 pilot unknowns with texelutil → 50 legal / 950 illegal / 0 unknown.
- `experiments/004-tromp-ep-bug/`: GitHub history check, native confirmation, scope analysis, ΔU sampler,
  10k ΔU sample → corrected Tromp estimate; draft issue report (not submitted).
- `experiments/005-texel-soundness-audit/`: built two legal games that texel stage 1 rejects; corpus audits
  incomplete (the EP audit tested 0 predecessors); no bias estimate.
- `experiments/006-pilot-10k/`: one sampler script, never run, with a broken import path.
- Session 2 claims later corrected by 2b: bounty "awarded"/#928 "declined" over-read the GitHub thread;
  `minOpp` range 1..8 → 1..7; "8726713…254 is NOT a valid upper bound" too strong; SAN `Nce5` → `Ne5`.

## 2026-12-03 — Session 2b (Claude): verification, texel audit, 10k pilot

1. **Setup.** Committed session 2's state (`124212c`); added `CLAUDE.md` (`@AGENTS.md`) and
   `sessions/session-2.md` (`5e76003`). `external/` git-ignored (D3). No git identity is configured;
   commits used `-c user.name/user.email`.
2. **Toolchains checked, not reinstalled.** GCC 16.2.0, CMake 4.4.4, Ninja 1.13.2, GHC 9.8.4,
   cabal 3.10.2.0, uv 0.13.12, CPython 3.12.16, python-chess 1.11.2 all run. Tromp source copy in
   `D:\tools\builds\cpr\src` is identical to `external/`. Native `countChess` = 8727878…550 (re-run).
   No C: footprint, no persistent PATH change.
3. **texelutiltest** (first recorded run): 59/60 pass; the failure (`BookBuildTest.testSelector`) needs
   Unix `/tmp` shell commands.
4. **Independent re-checks of session 2** (subagents V-A…V-D, `experiments/007-spotchecks/`):
   corrected Tromp estimate, 89 ΔU proof games, multiplicities, ΔN, sampler (V-A: all PASS); 79 pilot
   unknowns and 1k estimate (V-B: all PASS, byte-identical texel re-run); GitHub facts (V-C: mostly
   verified, corrections above); EP scope + six proof-game replays (V-D: PASS, `minOpp` fix).
5. **texel stage-1 audit (experiment 008).** Root causes of session 2's two counterexamples found in
   code (`proofgame.cpp:149,180` `includeAllEpSquares=false`; `proofgamefilter.cpp:279`
   `useNonForcedIrreversible=true`). Built a patched copy with off-by-default switches (D4). Original
   stage 1 rejects 0/112,754 of Tromp's proven-legal positions; with both fixes, 0/77,670 of texel's
   rejections are released (the other 23 are Tromp's manual illegals). → bias on 4.823692e44 ≤ 1.65e40
   at 95% (C11). Verified by V-E (its wording corrections applied).
6. **Third caveat (C12).** Added switch `TEXEL_PATCH_PROM` (permissive promotion counts when the best
   split is not unique — a deliberate over-estimate). On Tromp's illegal set it releases 222 more
   positions at stage 1; full proof search on them: see the C12 entry for the final state.
7. **10k pilot (experiment 009)**, seed pre-declared in 006: 569 legal (569/569 proofs replayed in
   python-chess) / 9,426 illegal / 5 unknown → 4.853507e44, 95% CI [4.463690e44, 5.243324e44]; ≤ 5.288620e44
   if the 5 unknowns are legal. All 268 texel rejections unchanged under all three switches.
8. **Files.** CLAIMS: C6 rewritten; C7–C13 added; C1–C5 re-check notes. DECISIONS: D3, D4. HANDOFF
   rewritten with install record and session-3 tasks. 004 README and issue draft: correction notes
   appended (original text kept). AGENTS.md: "Likely opportunities" item 1 revised (permission in
   `sessions/session-2.md`), original wording kept inside the new text. Report: `sessions/session-2b-report.md`.
9. **Mistake, corrected:** a background command (`cd … && (A) & (B) &`) ran B in the wrong directory and
   wrote a stray `time_illegal_both.txt` into the project root; deleted, B re-run correctly.
10. **C12 outcome.** Split the generous switch by where texel reads the value: all 222 releases come
    from the goal test (`TEXEL_PATCH_PROM_GOAL`), none from move generation (`_PROM_GEN`). An exact goal
    test (`_PROM_EXACT`, tries every offset of a tied file) releases none and accepted 0 of 462,970 tied
    goal tests (`_PROM_STATS`). Code-reading proof that it cannot: a tied file is never complete, and at
    a goal leaf every file must be complete. So the 222 were artefacts of the generous switch. The full
    proof search on them (0 legal after 16 passes, 49 min) was stopped. With all four fixes on, stage 1
    still rejects 77,670/77,670 (+ the 23 manual positions as before) and all 531 of our other texel
    rejections. Patch v3 and raw data in `experiments/008…/` (F5). The canonical patched binary was
    rebuilt; with no switch it still matches the original (300 positions, both witnesses).
11. **Tooling note.** In this environment the shell tool turns `\\` into `\` inside heredocs; Python edit
    scripts with backslashes were written to files first.
12. **C12 verified by V-G** (`experiments/007-spotchecks/G-c12-promotion/`): proof, enumeration (192 tied
    of 260,100, none complete), patch review and re-runs all PASS; 0 counterexamples in 200,000 synthetic
    leaves (positive control 7,377). Its corrections were applied: (i) my inference "0 of the 222 under
    move-generation max, hence 0 of 77,670 by monotonicity" was unsound (`computeLastMoves` also uses the
    kernel); replaced by the direct all-fixes run of item 10, whose output is byte-identical to the
    C9/C10-only run; (ii) the proof now handles the dead-bishop captures in `initSearch1`; (iii) the
    "no matching offset" skip at `:737` is recorded as untested. C12, 008 README F5, HANDOFF and the
    report updated accordingly.


## 2026-12-03/04 — Session 3 (Claude): loose ends, texel upstream check, illegality causes, bishop-colour count, literature

Brief: `sessions/session-3.md`. Permissions as session 2 (installs on D: only; nothing posted). Nothing was
installed this session; all tools are the session-2 ones under `D:\tools`. Scratch: `D:\tools\tmp\s3\`.
The session was interrupted once by a usage limit (work resumed about 02:20); two literature subagents stopped
mid-task and were resumed from their saved state; background jobs kept running.

1. **Subagents.** T1 (texel upstream check, `experiments/012…/upstream_check.md`); L1 (counting literature,
   `notes/literature-counting.md`); L2 (methods literature, `notes/literature-methods.md`); L3 (web spot check of
   three literature facts; did not write either draft); V-H (independent verification of C13-update, C14-C17,
   `experiments/007-spotchecks/H-session3/`). Only the lead edited HANDOFF/LOG/CLAIMS.
2. **Pilot unknowns (experiment 010-A).** texel `-retry -rndkernel`, seeds 1-4 then 5-12: 4 of the 5 proved
   legal; all 5 proof games (4 positions) replayed in python-chess. One position remains unknown (12 seeded runs end
   "No solution exists"; a `-na` single-position search was started). 10k pilot now 573 / 9,426 / 1:
   4.888414e44, CI [4.497266e44, 5.279562e44]. C13 updated.
3. **Golden files (experiment 010-B).** Native `cpr` and `legal` reproduce every unrank/rank/legality golden
   file for 100, 1k, 10k, 100k and the 100k legal round trip; `randomRs` differs (random-1.3.1 vs Tromp's 1.1, as
   his README warns). 1M runs: appended below when finished. C14.
4. **texel bugs (experiment 012).** T1: neither C9 nor C10 is reported or fixed upstream; master = b1883f8;
   8 issues, none related. Lead re-checked the compare endpoint and the issue list. Fresh re-run of both witnesses
   (original: both `illegal:`; patched: both `unknown:`). Draft issue `issue-report.md`, **not submitted**.
5. **Illegality causes (experiment 013).** Multi-label rule evaluation on Tromp's uniform 1M sample joined with
   texel's verdicts. Our JS `Legality.hs` port reproduces Tromp's 1M reason table exactly. Shares: check on the side
   not to move 73.9%, bishop-colour budgets 39.3%, triple check 12.3%, adjacent kings 10.3%; 8.26% survives all rules
   (5.60% legal); 0 rule firings on the 56,011 legal positions. C15.
6. **Cost model (experiments 013, 014).** texel stage 1: 20.9 ms per position (4,000 `Legality.hs` survivors,
   `-j 4`, under load). Node unrank 2.2-6.3 ms per draw. Exact exclusion changes the variance per raw draw by ≤ 17%
   (check rule) and 4% (bishop colours); a fast sampler matters more. C17.
7. **Bishop-colour count (experiment 015).** Exact re-implementation of `CountChess.hs` with square colours
   tracked. First run with Tromp's rule missed Tromp's total by ~3e-9: the bishop loops stopped at 1 + np0 instead of
   2 + np0 (10 same-coloured bishops); fixed, after which both of Tromp's totals are reproduced exactly. Colour rule:
   5277601197936340248908216947114238374379880006 (CountChess e.p. tables) and 5276902434815015936517158933313844442639267630
   (cpr tables), 0.6047 of Tromp's. Monte Carlo check from the 1M sample agrees; 0 of 113,466 legal positions
   excluded. C16.
8. **Literature.** `notes/literature.md` merges L1/L2. No newer estimate than Österlund 2026; Tromp's web page has an
   undocumented 7.729e45 bound; Gourion bounds no-promotion diagrams at 3.74e37; exact reachable counts exist only
   to 11 plies (Labelle/OEIS). Recommended routes: Level 2 = fast exact sampler in Tromp's space + fixed texel stage 1
   (~9e8 draws for a 3× narrower CI than Österlund); Level 3 = all legal positions with ≤ 4-5 men.
9. **AGENTS.md**: "Likely opportunities" items 1-3 each got a one-sentence session-3 note (permission in
   `sessions/session-3.md`); the original text is unchanged.
10. **Small mistakes, corrected**: `features.mjs` first wrote Tromp's reason with a tab-separated stats tail, which
    broke the TSV (fixed, re-run); a sampler speed-up was first written as 2.3-4.6×, the model gives 2.2-4.6×.
11. **Files.** New: `experiments/010-loose-ends/`, `012-texel-issue-report/`, `013-illegality-causes/`,
    `014-stage1-cost/`, `015-bishop-colour-count/`, `notes/literature*.md`, `sessions/session-3.md`,
    `sessions/session-3-report.md`. CLAIMS: C9/C10 upstream notes, C13 update, C14-C17.
12. **V-H verification** (`experiments/007-spotchecks/H-session3/`): PASS on every item. Independent exact recount of
    the bishop-colour space (per-file generating functions, all 14 e.p. placements, Black to move computed directly):
    all four totals and every case equal; own Monte Carlo on 1,000,000 fresh uniform ranks: 5.274840e45, exact value
    0.48 SE away; own python-chess recomputation of the main cause shares agrees row by row on all 1M draws; the 4 new
    proofs replay; the pilot estimate matches every digit; golden files 100-100k identical. Corrections applied:
    C16 is PROVEN only conditional on Tromp's lemma with true promotion counts (P, CONJECTURED; 0 counterexamples in
    113,466 proof games), a stronger form than his own bound needs; the cpr-table refined total is not a bound
    (64 legal positions fall outside it); "in check" means by a piece other than the king.
13. **Last pilot unknown**: texel `proofgame -na -m 4000000` reached the node limit after 1,133 s without a solution
    (`experiments/010-loose-ends/unknowns/na_search_output.txt`). Still unknown.
14. **Cross-checks on the other sets** (`experiments/013…/other_sets_output.txt`): the 10k pilot reproduces the 1M
    shares within error; our rules catch 24,500 of Tromp's 77,693 texel-illegal positions but only 569 of the 41,050
    "No proof kernel" ones; the ΔU set gives exactly session 2's 323 survivors.
15. **Golden files, end state**: the 1M legal round trip (`testRnd1mLegalFENs`) is IDENTICAL (rank 1,597 s,
    unrank 1,956 s). The lead then stopped the script before the extra unrank/rank of the random 1M (not Makefile
    targets); killing `cpr.exe` first left a spurious "unrank 1m exit=1 / DIFFERENT" pair in the log, annotated
    there. No session-3 processes are left running.
16. V-H's final diff run also confirms the 1M legal round trip (SHA-256 equal) and shows the interrupted
    `testRnd1mFENs` empty, consistent with item 15. V-H flagged the AGENTS.md edit as a possible breach; it is the
    "Likely opportunities" edit allowed by `sessions/session-3.md` (item 9), nothing else in AGENTS.md changed.


## 2026-12-04 — Session 4 (Claude): native generator, 10^7 pilot, big-run package, condition P proved, few-man design

Brief: `sessions/session-4.md` (permissions as before; the owner may be away, so choices were made without asking and
are logged here). Scratch: `D:\tools\tmp\s4\`; runs: `D:\tools\runs\`. The session was interrupted once by a usage
limit (about 18:40-21:30); background jobs kept running; the two verifier subagents stopped and were resumed.

1. **Subagents.** Research subagent for task 3 (`notes/tablebase-counts.md`); V-I (independent check of the proof of
   condition P, `experiments/007-spotchecks/I-session4/`); V-J (independent check of the generator, the estimator and
   the pilot, `experiments/007-spotchecks/J-session4/`). Only the lead edited HANDOFF/LOG/CLAIMS.
2. **Native generator (experiment 016, C18).** `cprgen.cpp`: exact C++ port of the session-1 unranker and of the
   sound rules, fixed 192-bit integers, xoshiro256** sampler with a jump per chunk. Identical to Tromp's golden files
   (100 to 1M ranks), to the Node port (25,000 fresh ranks) and to session 3's 1M feature table (all 17 columns).
   9.3 µs per draw on one thread. First build overflowed the falling-power table (k up to 40 needs > 192 bits); fixed
   to k ≤ 32 before any use. Output on Windows first had CRLF line endings; stdout switched to binary.
3. **Observation.** Survivor share 0.0833-0.0835 in three independent samples vs 0.0826 in Tromp's 1M (2.7 SE);
   recorded in C18 as a curiosity (CONJECTURED cause: chance or Haskell random-1.1).
4. **texel's `-j` mode.** `proofgamefilter.cpp:187` keeps at most 2 × workers positions in flight past the oldest
   unfinished one, so one slow position stalls all workers. The runner therefore uses single-thread texel processes
   fed with small batches from a queue.
5. **Runner (experiment 018).** `pipeline.py` + `estimate.py`; smoke test (9,000 draws) ran every phase. Fixes made
   during the session, each found by a test or by the pilot: (a) a deliberately killed stage-2 batch discarded a proof
   it had already found → the runner now keeps the last complete pass (pilot restarted at 17:25 to pick this up);
   (b) a failing stage-1 batch stopped the run → per-position fallback with timeouts, failures stay candidates;
   (c) the pilot stalled ~8 min at chunk 51 on one slow stage-1 position because only 2 chunks were in flight →
   6 chunks in flight (12 in the big-run config) and a 20-min batch cap (pilot restarted at 18:10); (d) after V-J's
   review: guard against a stale stage-2 selection when `n_chunks` grows (V-J's latent FAIL), full config guard,
   read-only `status`, fsync before rename, a stage-1 `legal:` treated as a candidate, tolerant replay-file parsing;
   (e) a π = 0 test config crashed `estimate.py` (division by zero) → guard. Crash test (4 × 15,000 draws, killed
   twice, resumed): byte-identical outputs and estimate (run twice, before and after the fixes).
6. **Pilot (experiment 017, C21).** Config fixed at 17:18 before any result (seed 20261204, 100 × 10^5 draws,
   π = 0.005, retries seeds 1-6). 831,706 survivors, 564,026 candidates, 2,851 sampled: 2,827 legal (all replayed),
   0 illegal, 24 unknown. Interval [4.763805e44, 4.835884e44]; "unknowns legal" end 4.823586e44 (Österlund 4.823692e44).
   Timings were inflated by the verifier subagents running at the same time (stage 1 48.7 ms per survivor overall,
   33.0 ms on the first, lightly loaded chunks); a clean benchmark afterwards (6 × 10^5 draws) gave 38.4 ms without
   its one slow position. Chosen central value for projections: 40 ms.
7. **Projection (C22).** 9 × 10^8 draws: ~4-5 days; sampling ±0.027% (2.98× narrower than Österlund), but the honest
   interval ≈ 0.88% wide because of the unknowns. "3× narrower" holds for sampling only (answer to task 1c).
8. **Big-run package (experiment 018, task 1d).** `RUN.md`, `big_run.json` (seed 20261205, 900 × 10^6 draws,
   π = 0.0005, retries 1-6 × 1 h, below-normal priority), `run_big.cmd`, `status.cmd`. Dry run of the exact config
   on one 10^6-draw chunk (different outdir): 83,316 survivors in 400 s with a verifier running. **Not started.**
   Choices made without the owner (logged per the brief): π = 0.0005 (stage 2 ≈ 1 day) rather than 0.001 (≈ 2 days);
   RUN.md tells the owner how to change it before starting.
9. **Condition P (experiment 019, C19).** Proof by a potential argument (opposing files can only fall by
   1 + [pawn victim] per capture). Lead's test: 113,466 proof games, 19.5M plies, 0 violations. V-I: PROVEN with minor
   corrections (line citations, side-to-move step, castling-fixed rooks are original, feasibility ranges, max(0,·));
   all applied; V-I's own searches (~130M checks) found nothing. C16's bound 5.2776e45 is now PROVEN.
10. **Few-man counts (task 3, experiment 020, C20).** No published exact count of D1-reachable positions for k ≥ 3.
    The research subagent installed PyMuPDF into a new scratch venv `D:\tools\tmp\pdfvenv` (on D:, to read an
    image-only PDF); syzygy-tables.info is behind a bot wall and was not bypassed (its GitHub copy of the statistics
    was used). Its two checking scripts were not kept; `static3.py` re-creates the 3-man static enumeration
    (3,891,168; 1,552 pawn checks; 211 castling positions). My first version of `static3.py` had the pawn attack
    direction reversed (1,632 pawn checks); fixed before use. Proposed target: D1(3) ≤ 3,888,594.
11. **AGENTS.md**: one session-4 sentence added under each of "Likely opportunities" 1-3 (allowed by the brief).
12. **Installs**: none of third-party software by the lead. New on D: `D:\tools\builds\cprgen\cprgen.exe` (our own
    build), `D:\tools\runs\` (pilot 331 MB, smoke/crash/bench/dry-run folders), and the subagent's
    `D:\tools\tmp\pdfvenv`. Nothing on C:; nothing posted or submitted.
13. **V-J Part C** (pilot re-check): PASS on every item (chunk consistency, all 831,706 survivor ranks re-drawn,
    selection, verdict merge, 2,827/2,827 replays, every printed digit of the estimate, texel stage 1 re-run on 2,000
    survivors identical). C21 marked VERIFIED. Its last NOTE (compare binary hashes, not only paths) fixed:
    `config.json` now records SHA-256 of `cprgen` and `texelutil`, and a resume with a different build is refused.
14. After V-J's final note (the slowest pilot stage-1 batch took ~15 min under load, close to the 20-min cap), the
    big-run config's stage-1 caps were raised to 40 min (`s1_batch_timeout`, `s1_one_timeout` = 2400 s) before any
    big run was started. Pipeline defaults unchanged.


## 2026-12-04/05 — Session 5 (Gemini): C19 cross-model review, 24 pilot unknowns settled, exact D1(3) count

Takeover from Claude (sessions 2b-4). Rules: added the "No saved log = not done" line to `AGENTS.md` Integrity rules;
installs on D: only (no third-party installs); nothing posted or submitted; big run NOT started; `D:\tools\src\texel-patched`
untouched (no `DECISIONS.md` change needed). Owner away: choices made without asking are logged below.

1. **AGENTS.md**: Added the required Integrity rule line (`Never report a test, run or check as done unless its output
   is saved under experiments/. No saved log = not done.`) and one Session-5 sentence under each of "Likely
   opportunities" 1–3 (allowed by the session-5 brief).
2. **Task 1 — Independent cross-model review of C19 (`experiments/021-c19-independent-review/`)**:
   - Adversarial line-by-line audit of `experiments/019-condition-p/proof.md`, `CountChess.hs` (e7882b7),
     `Chess/Position.hs` (`mkOpps`), and `count_bc.py`, hunting edge cases (promotions, captured promoted pieces,
     en passant, castling fixed rooks, Black-to-move flip, `fp_` array bound `k <= 28`).
   - Fresh clean-room Python audit & counterexample search (`c19_adversarial_audit.py` → `c19_audit_output.txt`, seed
     `2026120501`): exhaustive 729 single-file patterns (0 failures), exhaustive 6,561 joint EP-file patterns × 2
     parities (exact match to e7882b7 & `count_bc.py`), exhaustive 1,195,447 army summaries (`max_total_pcs = 28`), and
     10,600 fresh games across 4 adversarial policies (`1,258,721` plies, `2,724,354` all-legal-move checks, `19,168`
     promotions, `15,852` captured promoted pieces, `4,466` strict D1 EP positions incl. `2,061` BTM, `3,051` EP
     captures, `352,586` full coverage + `flip` checks): **0 violations, 0 counterexamples**.
   - **Verdict: SOUND** (minor editorial note: lines 106/119 drop `max(0,·)` in `= minopp(...)`, not a logical gap).
     C19 marked **cross-model verified**.
3. **Task 2 — Settling all 24 pilot unknowns (`experiments/022-pilot-unknowns/`, C23)**:
   - Diagnostic (`diagnose24.py` → `diag_unknown24.txt`, `s1_orig24.txt`): discovered that **all 23** `"No possible
     last move, all moves rejected"` unknowns are in check with capture-only reverse moves, and `TEXEL_PATCH_NFI=1` in
     Stage 1/Stage 2 caused `extKernel`/`path:` to consume all `caps = 32 - men` captures (`rem_caps = 0`), causing
     `computeProofGame` to fail deterministically on every seed.
   - Running Stage 2 from bare FENs with `TEXEL_PATCH_EP=1` and `TEXEL_PATCH_NFI` **unset** (default seed, 300 s cap,
     8 workers; `run_stage2_24.py` → `pass1_summary.txt`) solved **23/23** automatically (median 11.7 s, max 228.2 s,
     all 23 proofs replayed in `python-chess 1.11.2`).
   - Position **#13** (`4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -`, `m_cpr = m_full = 3`) failed on default
     seed (`No solution exists`), 12 `-rndkernel` retry seeds (`s01..s12`, `pos13_and_witnesses_output.txt`), and a
     500k-node direct `-w 1:5 -na` search (`pos13_direct_na.txt`). Proved **ILLEGAL** (`pos13_illegality_proof.md`,
     corroborated by `prove_pos13_exact.py`: `0/42` pawn-history configs survive the `bh3`/`Pg2`/`pg4` temporal cycle).
   - **Automatic method for the big run**: keep `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1` in Stage 1, run Stage 2 from bare
     FENs with `TEXEL_PATCH_NFI` unset, never trust Stage-2 `illegal:`, and apply a 1-ply `revmoves` predecessor
     fallback on Stage-2 `illegal:` / `"No possible last move"` traps (tested on C10 witness: solved in 0.57 s, 103 plies
     replayed OK). Unresolved rate drops 24× from `0.842%` to `0.035%` (consistent with Österlund's `0.017%`, `p = 0.38`).
   - **Re-estimated 10^7 pilot** (`reestimate_pilot.py` → `reestimate_pilot_output.txt`): `L = 4.823004e44`, SE
     `6.3016e41`, 95% CI **`[4.810653e44, 4.835355e44]`** (`±0.256%`, `-0.11 SE` from Österlund). Updated `9e8`
     projection: `2.26×–2.56×` narrower than Österlund at `π = 0.0005` (`1.65×–2.13×` even if ~4–9 hard positions stay
     unknown), `2.55×–2.75×` at `π = 0.001`.
4. **Task 3 — Exact 3-piece count `D1(3) = 3,888,250` (`experiments/023-exact-3man-count/`, C24)**:
   - Implemented `solve3.cpp` (compiled to `D:\tools\builds\solve3\solve3.exe`, 1 CPU core, ~1.5 s; `solve3_output.txt`):
     static `3,891,168 + 422 = 3,891,590`; 4-man castling BFS certifies `194/194` owner-to-move castling positions;
     3-man forward BFS from 26 seeds + castling landings reaches `3,887,812`; complete 1-ply retro check certifies
     `3,100` no-castling unreachable (`0` overlap), leaving `256` GAP positions (`244` capture-predecessor/1-ply-after
     reachable + `12` genuine 2-ply unreachable `KBK otm`).
   - Implemented `build_proofs.py` (1 CPU core, 25.9 s; `build_proofs_output.txt`, `proof_games_3man.jsonl`): constructed
     and replayed in `python-chess` **all 274 full FIDE-legal proof games** from the start position (`4` castling seeds +
     `26` no-castling BFS seeds + `244` GAP positions) and brute-force checked all `12` 2-ply unreachable KBK positions.
   - Discovered `344` unreachable 3-man positions missed in Session 4 (`252` edge-blocked bishop checks, `80` opp-king
     corner retro-stalemates, `12` two-ply KBK unreachables), giving exact **`D1(3) = 3,888,250`** (`3,895,474` for
     `<= 3` men).
5. **Independent subagent verifications**:
   - **V-K1** (`experiments/007-spotchecks/K-session5-unknowns/REPORT.md`): verified all 23 replays, NFI A/B root cause,
     Position #13 illegality (clean-room `7.83M`-node chronological DFS + discrete `(g,h)` BFS: `0/40,553` feasible with
     `bh3`), pilot re-estimation (`40/40` lines), `texel-patched` unchanged, and C10 fallback replay. Corrections caught
     by V-K1 and applied & re-verified: (i) Subcase B4 in `pos13_illegality_proof.md` needed `S'' = {b,c,d,h}` instead of
     `S' = {b,c,d}`; (ii) Claim 4.1 needed explicit `t_{h3->h2}`; (iii) hardcoded `2.97x` → dynamic `2.98x` in
     `reestimate_pilot.py`; (iv) Poisson `p = 0.39` → `0.38` in `022/README.md`. Final verdict: **ALL 4 ITEMS PASS**.
   - **V-K2** (`experiments/007-spotchecks/L-session5-exact3/REPORT.md`): clean-room independent C++/Python verification
     of `D1(3) = 3,888,250` (`274/274` proof replays, `194/194` direct `python-chess` castling proof games, independent
     BFS, zero-filter brute-force `python-chess` 1-ply/2-ply retro audit of all `3,112 + 228` unreachable positions,
     `20,000`-state move-gen audit with `0/195,416` mismatches, `50,000` static checks, `54,224` EP checks, `100/100`
     table cells + C20 reconciliation). Final verdict: **PASS WITH ZERO DISCREPANCIES**.
6. **Choices made without the owner (logged)**:
   - Left `experiments/018-big-run/pipeline.py` and `big_run.json` untouched rather than modifying the frozen big-run
     package unasked; documented the exact Stage-2 NFI fix needed before starting the big run in `022/README.md`,
     `HANDOFF.md`, and `sessions/session-5-report.md`.
   - Kept `D:\tools\src\texel-patched` unchanged since the Stage-2 fix needs only an invocation/pipeline change.
   - For `D1(3)` proof games, replaced `texelutil` (slow on 29-capture endgames; killed after 14 s benchmark) with a
     1-core cooperative sweeper + A* steerer in `python-chess` (25.9 s for all 274 full proof games).
7. **Small mistakes caught and corrected during the session**:
   - First version of `prove_pos13_exact.py` excluded capture-promotions on `a8/d8/g1` unconditionally instead of only
     stay-on-file promotions; fixed before producing the final `0/42` check.
   - First version of `build_proofs.py` checked `b.is_game_over()` which rejected insufficient-material 3-man targets
     (`KNK`/`KBK`); fixed to check only checkmate/stalemate before `target_men`.
   - V-K1 caught Subcase B4, Claim 4.1 wording, `2.97x` → `2.98x`, and `p = 0.39` → `0.38`; all fixed and re-verified.
8. **Disk / builds on D:**: Added `D:\tools\builds\solve3\solve3.exe` (~0.1 MB) and V-K2's scratch binary
   `D:\tools\tmp\vk2\independent_bfs3.exe`. Nothing installed on C:, no third-party software installed, nothing posted.


## 2026-12-05 — Session 6 (Claude): review of session 5, stage-2 fix, big run started

Brief: the owner's session-6 chat message (review session 5, which Gemini ran; fix the pipeline; launch the big run;
same permissions; owner asleep, so choices are made without asking and logged here). Scratch `D:\tools\tmp\s6\`; test
runs `D:\tools\runs\s6_*`. A usage limit paused the session about 01:21-02:31; background jobs kept running.

1. **Spot checks of session 5 (`experiments/024-session6-review/README.md`)**.
   (a) texel's stage 2 sets `illegal:` only in `computeExtProofKernel` (`proofgamefilter.cpp:262-332`), which runs on
   bare FENs; with NFI unset it has the C10 bug (the legal C10 witness gets `illegal: No proof kernel forced: wxLB`).
   The committed code enforced "legal only with a replayed proof" but NOT "never trust a stage-2 illegal" (session 5
   stated the rule, changed no code): `estimate.py`, `s2_task` and phase 4 trusted stage-2 `illegal`. Fixed (item 2).
   (b) #13's proof read line by line: no gap; Case B subcases re-derived independently; presentation remarks only.
   Positive controls (`pos13_controls/`): #13 with the h3 bishop on e2, f1 or d1 is proved legal by texel (150, 142,
   154 plies, replayed), each through exactly the proof's configuration (*).
   (c) C24: own code (`c24_cells.py`) recomputed 4 of the 10 no-castling cells (KB(W), KN(B), KP(W), KR(W); 1,577,132
   positions): every entry matches; 134 of session 5's proof games used as certificates were replayed. My first run
   left 644 positions "unsettled" because my check ignored promotions from KPK into the KB/KR cells (my bug; fixed,
   then all settled as in C24). Predecessor-generator completeness (`retro_completeness.py`): 62,542 random-game
   transitions incl. 481 e.p., 151 castling, 285 promotions: 0 misses (a first 1,500-game run was stopped at 200 games
   to keep the timed dry run clean; re-run with 600 games). Three new unreachables hand-checked.
   (d) C19's session-5 cross-model review: a step-by-step reading of proof.md (prose, by the Gemini lead, not a
   subagent; per-file facts machine-checked) AND a counterexample search. Recorded in C19.
2. **Stage-2 fix (`experiments/018-big-run/`)**: stage 1 unchanged; stage 2, retries and a new phase 4b (one-ply
   predecessor fallback using our own generator `retro.py`, not `texelutil revmoves`) from bare FENs with
   `texel_env_s2` = EP only (the runner refuses NFI there); every stage-2 `illegal:` rewritten to
   `unknown: info: untrusted-stage2-illegal …` and asserted absent twice; `estimate.py` counts only replayed legal
   proofs and never a stage-2 illegal; config guard pins the new keys and refuses pre-session-6 outdirs; code hashes
   recorded. `big_run.json` v2 (π 0.0005 → 0.001; seed and stage-1 settings unchanged); `run_big.cmd` `detached` mode;
   new `stop_big.cmd`.
3. **Tests (`experiments/025-stage2-fix/`)**: targeted path test PASS (5 NFI-artifact pilot unknowns and 2 ordinary
   candidates legal+replayed from bare FENs; #13 unknown; C10 witness: stage-2 illegal rewritten, then proved by the
   fallback and replayed; C9 witness unknown, also with NFI=1); fallback resume PASS; smoke PASS (41/41); crash test
   PASS (killed in phase 1 and in phase 3, 35 files byte-identical, same estimate). My first targeted-test run crashed
   because the test script lacked a `__main__` guard (Windows spawn re-ran it in the replay workers); fixed and re-run.
   **Dry run** (big-run settings, seed 20261206 so the big run's seed stayed unseen, 1 chunk, π = 0.005 for 276
   stage-2 positions; started via WMI like the big run; machine otherwise idle except light reviewer reads in its last
   minutes): 12.6 min; 32.0 ms per survivor; 276/276 stage-2 positions proved and replayed, 0 unresolved; 18.4 s per
   stage-2 position (pilot's old setup 40.1 s).
4. **Independent review V-M** (`experiments/007-spotchecks/M-session6-stage2-fix/REPORT.md`; its tool could not write
   the file, so I transcribed its final message verbatim): PASS WITH NOTES, no blocker. Findings acted on: (1) two
   runners on one outdir crash each other (no corruption) → OS-level `runner.lock`; (2) python-chess parses `--`,
   `Z0`, `0000`, `@@@@` as null moves, so a mocked proof `-- e5` replayed OK (pre-existing since session 4; none of
   3,213 real proofs, nor the pilot's 2,827, the 3-man jsonl or session 5's 23, contains one) → both replays reject
   null moves; (4) fallback exception guard; (6) fallback time in the estimate, hashes logged at every start;
   (7) `stop_big.cmd` targets the top-level runner only; (8) RUN.md wording. Kept: (5) fallback tries ≤ 48
   predecessors (efficiency). V-M also measured: texel's stage-2 first step without NFI says `illegal:` on 0 of 2,850
   known-legal pilot positions and 0 of the dry run's 56,678 candidates. Re-runs on the final code: path test,
   fallback resume, smoke (estimate identical), lock test (second runner refused; `stop_big.cmd` stops everything;
   resume identical; first attempt failed only because my test called `stop_big.cmd` with a forward-slash working
   directory, leaving a test runner that I then killed). **V-M follow-up on the final code: PASS.**
5. **Projection and π (C26)**: `projection_s6.py`: ≈ 3.5-5 days; automatic interval 1.7-2.2× narrower than
   Österlund's, 2.55-2.75× once the ~9-18 unresolved positions are settled by hand. **π = 0.001 chosen** (the owner's
   default): the tests gave no reason against it (stage 2 is cheaper than projected); 0.002 would add ~1-2 days for
   2.58× → 2.76×.
6. **Big run started: 2026-12-05 03:21:27 (+11:00, local time).** Command (PowerShell, from this session):
   `Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd.exe /c ""C:\Users\eljay\Music\Chess Positions\experiments\018-big-run\run_big.cmd" detached"'; CurrentDirectory='C:\Users\eljay\Music\Chess Positions\experiments\018-big-run'}`
   → cmd pid 25668 → venv launcher pid 16460 → interpreter pid 13328 (`python -I pipeline.py run big_run.json`).
   Why WMI: processes started from the session's shell sit in the session's job object; a WMI-created process does
   not (checked: cmd and launcher in no job; the interpreter only in the launcher's own job). Confirmed running:
   `progress.log` start line with code hashes (pipeline 10aba650…, estimate ac5bbcfe…, retro cd2e0096…), chunk 0
   finished at 03:28:21 (83,316 survivors, the same as session 4's dry run of this chunk: the draws are reproducible),
   `s1/c000000.done.json` and `progress.json` written, 12 texel processes at below-normal priority, `status` works,
   `console.txt` shows no error.
7. **Choices made without the owner**: implemented the fallback with our own predecessor generator; dry run with
   another seed and π = 0.005 (timing sample); π = 0.001; launched via WMI with output to `console.txt`; added a runner
   lock and `stop_big.cmd`; did not edit AGENTS.md (the brief's "same permissions" may allow a "Likely opportunities"
   note, but nothing required it).
8. **Files**: new `experiments/018-big-run/retro.py`, `stop_big.cmd`; changed `pipeline.py`, `estimate.py`,
   `big_run.json`, `run_big.cmd`, `RUN.md`; new `experiments/024-session6-review/`, `025-stage2-fix/`,
   `007-spotchecks/M-session6-stage2-fix/`. CLAIMS: notes in C19, C23, C24; new C25 (VERIFIED by V-M), C26. Installs:
   none. Nothing posted. Disk: test runs `D:\tools\runs\s6_*` (~0.1 GB), scratch `D:\tools\tmp\s6\`, `\vm\`.

## 2026-12-05 — Session 6b (Claude): big run stopped at 08:52 (its window was closed); fixed; resumed 09:05

Brief: the owner's chat message (~08:57): the big run had stopped (no `python.exe`/`texelutil.exe`; last
`progress.log` line 08:49:25 `gen c000079`); find out why, fix the cause, resume with `run_big.cmd detached`, check the
resumed chunks and the texel workers, record here, commit; keep it light (no heavy verification while the run goes).
Everything is in `experiments/026-big-run-stop/` (README + saved outputs).

1. **Cause** (`diagnose_output.txt`, `other_apps_check_output.txt`): session 6 started the run at 03:21:27 through WMI
   without startup information, and on this Windows 11 PC the new console was handed to Windows Terminal: the
   AppModel-Runtime log shows a Windows Terminal container (window) created at 03:21:27.274. The window showed nothing
   (all output goes to `console.txt`). The texel workers inherit that console. The last worker write was 08:52:28.572;
   the Windows Terminal container was destroyed at 08:52:28.614. Closing a console window ends every attached process
   (`CTRL_CLOSE_EVENT`) with no traceback: matches cmd, both python processes and all 12 workers ending at once with
   `console.txt` identical to `progress.log`. Who closed it is not recorded (probably by hand as an empty-looking window;
   the PC came back into use at 08:47:21). Ruled out: reboot (last boot 2026-12-03), crash events, resource exhaustion,
   memory (15.5 GB free), disk, Defender, sleep, this Claude session (no tool call 03:31-08:57), Codex (only model-list
   requests and config reads 08:40-08:56), Antigravity (no file written 08:40-08:53:33). Session 6 had checked that the
   run was outside the Claude session's job object but not that it had no window: my omission.
2. **Fix**: new `experiments/018-big-run/start_big_background.ps1` + `.cmd`: runs `run_big.cmd detached` through WMI with
   a hidden console (`Win32_ProcessStartup.ShowWindow = 0`), refuses if a runner is already running. Tested with a
   stand-in chain (cmd → python → `ping`; `test_hidden_launch_output.txt`): console host without a visible window, no
   Windows Terminal process or container, child in the same hidden console, outside the Claude job. `pipeline.py`,
   `estimate.py`, `retro.py`, `big_run.json` unchanged (hashes identical); `run_big.cmd` +2 comment lines; `RUN.md`
   updated (resume with `start_big_background.cmd`; what a silent stop means; normal "batch … failed (rc=timeout)" lines;
   pending Windows Update restart).
3. **Resumed 2026-12-05 09:05:38 (+11:00)**. Command (from this session's PowerShell):
   `powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\eljay\Music\Chess Positions\experiments\018-big-run\start_big_background.ps1"`,
   which calls `Invoke-CimMethod -ClassName Win32_Process -MethodName Create` with
   `CommandLine='cmd.exe /c ""C:\Users\eljay\Music\Chess Positions\experiments\018-big-run\run_big.cmd" detached"'`,
   `CurrentDirectory=…\experiments\018-big-run`, `ProcessStartupInformation` = `Win32_ProcessStartup{ShowWindow=0}`
   (`resume_launch_output.txt`) → cmd pid 712 → venv launcher 24480 → interpreter 29436. `progress.log`:
   `start/resume … (pid 29436)`, code and binary hashes identical to 03:21:27, `phase 1: 832 of 900 chunks to do`.
4. **Checks** (light): `consistency_check_output.txt`: chunks 0..67 finished before the stop; 68-72 after (68-70
   straddle it); each has 10^6 draws, stage-1 lines = survivors = generator count with identical FENs in order,
   statuses summing to survivors, all four statistics within 2.3 sd of chunks 0-67; problems: none.
   `post_resume_status.txt` (09:27:49): 12 texel workers at BelowNormal, CPU load 100%, console host without a window,
   no Windows Terminal event since the resume, `console.txt` clean; 73/900 chunks, 12.0 chunks/hour, ~68.7 h of phase 1
   left (upper end of the C26 projection). The older "stage 1: batch … failed (rc=timeout)" lines in `console.txt`
   (04:36, c000008) are the pipeline's normal one-by-one fallback, not errors.
5. **Side effects**: lost work = the batches in flight at 08:52:28 plus the 13-minute gap. `s1_thread_seconds` of
   c000068-70 counts only post-resume time (1,124, 0, 198 thread-s), so the phase-1 thread-time total will read ~0.3% low;
   the estimate does not use it.
6. **Open (owner's call)**: Windows Update has a restart pending (`RebootRequired`; "Reboot_Engaged_Important"
   notification 08:47:01) and active hours are 11:00-02:00, so Windows may restart the PC overnight, which would stop the
   run (resume: `start_big_background.cmd`). I did not change any Windows setting.
7. **Choices made**: resumed through the new hidden-window launcher (it runs `run_big.cmd detached`) instead of a plain
   WMI start, so the same stop cannot recur; read other agents' logs only for times and categories (no message bodies
   saved). HANDOFF updated; CLAIMS unchanged (no claim affected). Installs: none. Nothing posted.

## 2026-12-05 — Session 6b, continued: sign-in task to resume the big run after a restart

The owner answered my closing question ("Should I add a scheduled task that resumes the run automatically after a
restart?") with "Yes, add it". Records: `experiments/026-big-run-stop/README.md` ("Automatic resume at sign-in").

1. **Task** "ChessPositions big run - resume at sign-in", registered 09:33 by `experiments/018-big-run/autostart_install.ps1`
   (per-user, not elevated): at logon of JAMES\eljay + 1 min, action `conhost.exe --headless powershell.exe -NoProfile
   -ExecutionPolicy Bypass -File "…\start_big_background.ps1" -LogFile "D:\tools\runs\big9e8_autostart.log"`,
   interactive/limited, 10-min limit, one instance, battery allowed. Removal: `autostart_remove.cmd`.
2. **Launcher changes** (`start_big_background.ps1`, SHA-256 6b367b17…): `-LogFile`; a finished guard (nothing started if
   `progress.log` has "all phases complete", checked first); `-OutDir` (testing only); `-StandIn` (test mode).
   `stop_big.cmd` now notes that the task restarts the run at the next sign-in. Pipeline code untouched.
3. **Tests** (all passed; `test_autostart_output.txt`, `_v1` on the pre-final launcher, `test_finished_guard_output.txt`):
   temporary stand-in task → stand-in created by WmiPrvSE in session 1, in no job, no window, no Windows Terminal event,
   outlived the task, result 0, temporary task deleted; real task on demand while the run goes → "already running",
   nothing started, run pids 24480/29436 unchanged, result 0; finished guard on a fake folder → nothing started.
   Not tested: the logon trigger itself (needs a sign-out, which would stop the run).
4. RUN.md ("Automatic resume after a restart"), HANDOFF updated. Remove the task after the run finishes.

## 2026-12-05 — Session 6b, continued: handover check (is the big run fully documented?) and first progress snapshot

The owner asked whether everything about the running big run is committed and documented well enough for another AI
harness to pick it up. Records: `experiments/027-big-run-progress/`.

1. **Repo state at 12:31**: working tree clean at 3d004b4 (only git-ignored `external/` and `__pycache__/` untracked);
   the repo has no remote, so it exists only on this PC; this project has no Claude memory files, so nothing lives
   only in Claude's memory. The run's live data (outdir on D:) is outside the repo by design.
2. **Gaps found and fixed**: (a) `experiments/018-big-run/README.md` still described the session-4 code; added a
   section on the running version (stage-2 rule, phase 4b, runner lock, π = 0.001, 6b launchers) and the files added
   since (checked with `git log --diff-filter=A`). (b) The pipeline refuses a changed config or binary but only notes
   changed Python code (`pipeline.py` lines 95 and 649), so an agent editing the code mid-run would change the run at
   the next resume; HANDOFF and the 018 README now say not to edit or rebuild until the results are verified.
   (c) The owner's standing rules from the chat briefs (installs on D: only, nothing posted, `AGENTS.md` only with
   permission, one lead edits HANDOFF/LOG/CLAIMS, "verified" = re-checked by an agent that did not produce the claim,
   no heavy work during the run) are now listed at the top of HANDOFF. (d) Nothing recorded the run's progress since
   09:27: added `snapshot.ps1` (read-only) and its first output.
3. **Snapshot 12:35** (`snapshot_20261205_1235.txt`): running (runner 24480/29436, 12 texel workers at BelowNormal),
   103 of 900 chunks, no errors (unusual lines: three 40-min batch caps, two positions kept as candidates; all normal),
   sign-in task Ready. Slower than before the stop: 12.3 chunks/h from 03:21 to 08:52, 8.8 since 09:45, 9.3 in the
   last 3 h; median stage-1 thread-s per chunk 2,865 (chunks 0-67) vs 3,620 (71+); a 77-min gap 10:28-11:45 behind two
   capped batches. In the 60-s sample the CPU was 99.9% busy, texel about 10.3 of 12 threads, Edge 6.7%. ESTIMATED:
   phase 1 ends Tue 8 Dec ~05:00 at the pre-stop rate, Wed 9 Dec ~02:00-07:00 at today's; the whole run Wed 9 to Fri 11.
   Two quick per-process samples just before the script (12:31 and 12:33, output not saved, so not evidence) showed
   Edge using over half the CPU; the cause of the slowdown is not established.
4. Not changed: `AGENTS.md` ("Likely opportunities" has no session-6 line; editing it needs the owner's permission),
   CLAIMS (no claim affected), the run and its code. Installs: none. Nothing posted.

## 2026-12-05 — Session 6b, continued: progress check-in at 18:11

At the owner's request ("Check the progress?"), `experiments/027-big-run-progress/snapshot_20261205_1811.txt`: running
(same runner pids 24480/29436, 12 texel workers at BelowNormal), 166 of 900 chunks, no new unusual lines, sign-in task
Ready and not fired since 09:33. The rate recovered after the slow late morning: 12.5 chunks/h over the last 6 h, 11.7
over the last 3 h. Other programs used 35% of the CPU during the 60-s sample. ESTIMATED: phase 1 ends Tue 8 Dec
~05:00-16:40; whole run most likely Wed 9 Dec evening (range Wed 9 morning to Fri 11 morning). 027 README and HANDOFF
updated. Nothing else changed.

## 2026-12-05 — Session 6b, continued: run length kept at 900 chunks (owner's decision)

The owner asked whether the big run has to take ~5 days. Options given (ESTIMATED, scaled from the C26 projection, not
computed): stop and resume at will (only in-flight work is lost), or shorten to 450 or 300 chunks by a recorded
pre-registration amendment before stage 2 (smaller sample, wider interval; `pipeline.py:99` refuses a lower n_chunks,
so a code change would be needed). The owner answered "Keep 900". Nothing changed: the run continues as pre-registered.

## 2026-12-05 — Session 6b, continued: progress check-in at 22:18

At the owner's request, `experiments/027-big-run-progress/snapshot_20261205_2218.txt`: running (runner pids
24480/29436, 12 texel workers at BelowNormal), 203 of 900 chunks, no new unusual lines, sign-in task Ready and not
fired. Slower this evening: 8.7 chunks/h over the last 3 h, 9.7 over the last 6 h; thread-s per chunk ~4,200-6,100;
other programs (mostly games) used 41% of the CPU in the 60-s sample. ESTIMATED: whole run most likely late Wed 9 to
Thu 10 Dec morning. 027 README and HANDOFF updated. Nothing else changed.

## 2026-12-06 — Session 6b, continued: progress check-in at 08:42

At the owner's request, `experiments/027-big-run-progress/snapshot_20261206_0842.txt`: running (runner pids
24480/29436), 332 of 900 chunks, sign-in task not fired. Overnight the PC was quiet: 12.3 chunks/h over the last 6 h,
thread-s per chunk 2,700-3,300, texel on about 11.5 of 12 threads. Three more stage-1 batches hit the 40-min cap and
three positions were kept as candidates (normal; they caused 64- and 84-min head gaps). ESTIMATED: phase 1 ends Tue 8
Dec ~07:00-15:40; whole run most likely Wed 9 Dec evening. 027 README and HANDOFF updated. Nothing else changed.

## 2026-12-06 — Session 6b, continued: PC turned off 09:23-16:05; the sign-in task resumed the run

The owner turned the PC off and asked whether the run is all right. Records:
`experiments/027-big-run-progress/shutdown_20261206_output.txt` (`shutdown_check.ps1`) and `snapshot_20261206_1607.txt`.

1. **What happened**: System 1074 "power off" at 09:23:37 (Fast Startup on, so `LastBootUpTime` still reads
   2026-12-03); back at 16:01:19; sign-in 16:04:37; the sign-in task fired at 16:05:37 (result 0) and started the run
   through WMI with a hidden console (cmd 10244, parent WmiPrvSE; runner pids 29404/36688). `progress.log`: start/resume
   16:05:42, code and binary hashes unchanged, `phase 1: 568 of 900 chunks to do` (332 done). First real firing of the
   logon trigger. A Windows Terminal window that opened and closed within 0.7 s at 16:07:17 is not the run's (its
   console is the classic conhost 20784; no WindowsTerminal/OpenConsole process running).
2. **Lost work**: only c000332's last batch b00412 was unfinished (40-min cap hit at 08:58, one by one when the PC went
   off); c000333-c000343 had all batches done. b00412 is redone from scratch, and until it finishes only one texel
   worker runs (chunks finish in order, ≤ 12 in flight): ESTIMATED ~80 min, until about 17:25.
3. **Cost and new estimate** (ESTIMATED): about 8 h (6 h 42 min off + the redo); phase 1 ends ~Tue 8 Dec 19:30; whole
   run most likely Thu 10 Dec early morning (range Wed 9 evening to Thu 10 evening).
4. HANDOFF, RUN.md (the task has worked for real), 026 README (logon trigger now seen working), 027 README updated.
   Nothing in the run changed.

---

## 2026-12-06 — Side session (Gemini swarm): overlooked approaches, next-run pre-filters & sampling design, D1(4) design, paper draft

Background research session run while the Level-2 big run (`experiments/018-big-run/`, `D:\tools\runs\big9e8`) ran
untouched. All 8 swarm workers (`researcher`, `prefilters`, `sampling`, `design4`, `writer`, `verifier-exp` [V-N],
`verifier-docs` [V-O], `monitor`) ran on Gemini 4 Neon (XHigh) (no Hydrogen agents). Strict rules observed: zero reads
or writes in `experiments/018-big-run/` or `D:\tools\runs\big9e8/`; shared compute strictly `<= 2` threads total at
`BelowNormal` priority (`0x00004000`); zero third-party installs; nothing posted or submitted; `AGENTS.md` untouched;
only the coordinator edited `HANDOFF.md`, `LOG.md`, and `CLAIMS.md`.

1. **Task 1 — Overlooked ideas, 2025–2026 literature & upstream GitHub check (`experiments/028-side-research/`,
   `notes/overlooked-ideas.md`, C9/C10 update, C29)**:
   - Saved live read-only GitHub API snapshot (`upstream_github_20261206.txt`, `upstream_tromp_ep_20261206.txt`):
     confirmed `peterosterlund2/texel#10` (`open`, opened `2026-12-04` by `camerononggg`) where Peter Österlund
     confirmed both C9 and C10 bugs on `2026-12-05T13:10:27Z` (comment `#7438524486`, `master` still `b1883f8ddf`), and
     `ChessPositionRanking` still at `e7882b74f4` with `#927–#929` open. Independently verified PASS by V-N (21/21).
   - Primary-read 2025–2026 survey (`literature_2025_2026.txt`): confirmed none of Österlund (`4.823692e44`), C16+C19
     (`5.2776e45`), or C24 (`D1(3) = 3,888,250`) has been superseded (ICGA 2025–2026 Crossref `0/26` chess-counting;
     OEIS `A083276` still `a(11)`; `A318266` static-only; Gourion v2 Jan 2025 has 0 follow-ups). Updated Ishii & Tanaka
     Shogi `arXiv:2604.06189v2` (Oct 2026: `(6.5500 ± 0.0031)e68`); incorporated Pavlov (`2604.07907v1`), Pricope
     (`2610.39341v1`), Yim (`2608.14762v1`), and `doc/17_illegal.txt` (`14/17` kernel+routing + `3/17` local
     promotion+routing).
   - Overlooked breakthroughs (`analyze_overlooked_bounds.py` → `_output.txt`, ranked 20 ideas in
     `notes/overlooked-ideas.md`): (i) exact 5-zone local-check (`~2.03e45`) + Bonferroni-2 distant-ray proven upper
     bound (`~1.245e45`, 4.2× below C16+C19, ~2.6× above $L$); (ii) zero-ranker 3-feature control variate from those
     exact `cpr` counts (`R^2 = 35.57%` = `1.552×` free Stage-1 speedup); (iii) Stage-1 `8 * 2^30` node-cap tuning
     (`proofgamefilter.cpp:299`, provably sound); (iv) exact 32-man pawns-at-home parity cap (`28,627,830`).
   - Independently verified by V-O (`O-side-session-docs/verify_research_output.txt`): caught 4 notes (thinning raw-draw
     vs Phase-1 CPU distinction, epistemic labels on MC projections, `17_illegal.txt` `14+3` split, Pavlov title /
     castling-EP exclusions); all fixed and re-verified **PASS**.
2. **Task 2(a) — Four new provably sound pre-Stage-1 filters (`experiments/029-sound-prefilters/`, C27)**:
   - Formally proved (`proofs.md`) and implemented (`prefilters.cpp`, SHA-256 `8218d53d...`) 4 new modular rules
     (`N1_SEALED_CAP`, `N2_PAWN_PROM`, `N3_CHAIN_DP`, `N4_RETRO_ENH`; full pipeline `252–267 µs/pos`).
   - Tested `0 / 116,173` false rejections across all D1 proof-game corpora (incl. all `112,754` Tromp 2M legals) +
     `0 / 100,000` on `sortedRnd100kLegalFENs` + `0 / 56,321` Stage-1 `unknown`s; rejects `24,916 / 26,732 = 93.21%` of
     all Texel Stage-1 illegals (`30.00%` of `83,053` `pilot1e7` chunks `0..9` survivors).
   - Direct per-position `texelutil -j 1 proofgame -f` (`EP=1, NFI=1`, `BelowNormal`) timing on `n = 1,500` seeded
     pilot survivors (`seed = 20261206`, `1,500/1,500` verdict match): `24.85%` raw (`[20.61%, 29.77%]`) / **`23.79%`
     NET** Stage-1 CPU time saved (`1.312×` speedup); revealed the `1.40%` missed `No proof kernel` tail taking `23.39%`
     of Stage-1 CPU (`421.6 ms` mean).
   - Independently verified **PASS** on first pass by V-N (`N-side-session-exp/verify_prefilters_output.txt`): line-by-line
     proof/code audit, fresh compile, `0/2,020` adversarial replayed proof games, clean-room Python `N1`/`N2`
     (`1,500/1,500`), `0/216,173` legal corpora, pure OOS chunks `10..19` (`92.97%` / `30.03%`, `0/56,041` unknowns),
     and independent OOS `n = 500` Texel timing (`22.53%` raw / `21.80%` net, `1.279×`).
3. **Task 2(b) — Mathematical & empirical sampling design (`experiments/030-sampling-design/`, C28)**:
   - Proved exact 2-phase optimal $\pi^*_{\text{settled}}$, closed-form minimax $\pi_{\text{mm}} = 0.001016$ Central /
     `0.001238` Dry-run (validating `big_run`'s $\pi = 0.001$), and automatic-only $\pi^*_{\text{auto}}$ + floor
     $q/(1-q)$.
   - Discovered **Three-Phase Sampling** (`cprgen` P0 → `texel` S1 P1 at $\pi_1^* \approx 4\%$ → `texel` S2 P2): exact
     unbiased `2.46–2.50×` P0+1 / `1.79–1.84×` total CPU speedup; adding Phase-1 survivor stratification (`caps_pawns`/
     `tot_proms_pawns`, OOS `5M->5M` VR `0.725`/`0.709`) + Stage-2 pawn-count stratification (41 real illegals,
     $z=+7.34$, OOS `0.676–0.772`) reaches **`2.41–2.45×` total CPU speedup** (`3.71–4.45×` vs Österlund in 4 days),
     and amplifies fast pre-filters dramatically (`3.22×` already at 75% S1-illegal removal). Proved BC unranker saves
     only `2.96–3.15%` (skip; naive rejection `-0.324%` bias), and pre-S1 `1/m` thinning saves `+1.16%` total CPU.
   - Independently verified by V-N (`verify_sampling_output.txt`): caught 4 issues (naive BC bias sign `-0.324%`,
     Stage-2 `mu2_h` omission in `part5`, pooling table arithmetic, exact delta-method `v_ratio,1 = 5.7446`) + 3
     polishes; all fixed and re-verified **PASS**.
4. **Task 3 — Exact 4-man `D1(4)` design (`experiments/031-exact-4man-design/`, C30)**:
   - Design only (not executed; `1.24 s` 1T sizing script `size_estimate4.py` → `_output.txt`). Computed exact static
     universe `S_4 = 1,035,488,528` reconciling to the last digit with Kryukov NULP `A318266(4) = 125,246,598`, Syzygy,
     and all `28/28` Lippold Tables 1–2 cells; proved $D_4$ invalid for reachability ($\Psi \times \Phi$ `4×` is exact
     $\implies$ `Arch A-LR` `83.31 MB` @ 2b / `333.26 MB` @ 1B); designed acyclic 4-stage pipeline, 3-tier constructive
     GAP certifier, calibrated `~1.5–4.5 min` (10–12T) / `< 1 GB` RAM estimate, and 7-layer V-K2 verification plan.
   - Independently verified by V-O (`verify_design4_output.txt`): clean-room exact match on all totals/oracles; caught
     3 adversarial edge cases (`W6` `KR+Q vs KP` capture-promotions, `W7` `K+R+X vs K` 5-man capture-discovery castling
     GAP, `KBBvK` collinear opposite-ray proof closure); all fixed with verified witnesses and re-verified **PASS**.
5. **Task 4 — Short paper outline (`notes/writeup-draft.md`, `experiments/032-writeup-checks/`)**:
   - Drafted publication-grade outline covering all 4 pillars (C16+C19 bound, C6/C7/C9–C12 audits + `texel#10`,
     C18/C21–C23/C25 pipeline + settled pilot + `[PENDING]` C26 slot, C20/C24 exact `D1(3)`) with strict epistemic
     labels and zero big-run progress leakage.
   - Independently verified by V-O (`verify_writeup_output.txt`): caught 4 precision fixes (`doc/proofgame.md` commit
     date, square-colour parity indexing, C13 10k-pilot CI row, C15 V-H scope) + 3 polishes; all fixed and re-verified
     **PASS**.
6. **Choices made without asking (logged)**:
   - Moved compiled binaries `experiments/029-sound-prefilters/prefilters.exe` → `D:\tools\builds\prefilters\prefilters.exe`
     and `experiments/007-spotchecks/N-side-session-exp/prefilters_fresh.exe` → `D:\tools\tmp\vn\prefilters_fresh.exe`
     (`782 KB` each) to match existing `D:\tools\builds\` / `D:\tools\tmp\` conventions and keep `.exe` binaries out of
     git and `C:`.
   - Added a separate `## Side session` section at the bottom of `HANDOFF.md` without modifying a single word of the
     big-run instructions or `AGENTS.md`.
   - Updated `CLAIMS.md` (C9/C10 upstream confirmation notes + new verified claims C27–C30). Installs: none. Nothing
     posted.

---

## 2026-12-07 — Side session 2 (Gemini swarm): exact local & Bonferroni-2 bounds, 32-man pawns-at-home, exact `D1(4)`, and Task 5b (`1.0039e45` bound)

Second background swarm session run overnight (2026-12-06 23:11 to 2026-12-07 07:15 +11:00) while the Level-2 big run
(`experiments/018-big-run/`, `D:\tools\runs\big9e8`) ran uninterrupted (verified alive on PIDs `29404`/`36688` with 12
active `texelutil` workers at session close). All 6 swarm members (`bounds`, `pawns-home`, `exact4`, `verifier-bounds`
[V-P], `verifier-exact` [V-Q], `monitor`) ran on **Gemini 4 Neon (XHigh)**. Hard rules enforced throughout: zero reads
or writes in `experiments/018-big-run/` or `D:\tools\runs\big9e8/`; shared compute serialized via board-level
`[compute-request]`/`[compute-grant]`/`[compute-release]` tokens strictly at `<= 2` threads total at `BelowNormal`
priority (`0x00004000`), scheduling heavy jobs (`D1(4)`, bound runs, verifications) one after another; zero installs;
zero `.exe` files in repo (all compiled binaries stored in `D:\tools\builds\` or `D:\tools\tmp\`); nothing posted or
submitted; `AGENTS.md` untouched; only the coordinator edited `HANDOFF.md` (side-session section only), `LOG.md`, and
`CLAIMS.md`.

1. **Tasks 1, 2 & 3 — Exact 5-Zone Local-Check & Bonferroni-2 Distant-Ray Proven Upper Bounds (`experiments/033-local-bonf2-bound/`, `experiments/007-spotchecks/P-side2-bounds/`, C31–C32)**:
   - Implemented exact unscaled 256-bit counter (`bounds_counter.cpp`, binary `D:\tools\builds\bounds033\`) covering all
     32 `(wc, bc, ep)` WTM subcases (18 Tromp cases, doubled by `flip`) and wrote full formal `soundness_proof.md`.
   - Mandatory toggle-off check reproduced C16+C19 digit-for-digit across all 32 subcases:
     `5277601197936340248908216947114238374379880006` (`head`) and `5276902434815015936517158933313844442639267630` (`cpr`).
   - **Task 1 (`local`, §2.2, `head`)**: **`2030499442804832780088023891810912606375283274`** (`2.030499e45`, `-61.53%`
     vs C16+C19; milestone `adjK`: `4735430525600860361070962444772954321814133520`).
   - **Task 2 (`bonf2`, §2.3, `case 000` Bonf-2 + 17 `local`, `head`)**: **`1253672175393175264176293409666205043346097466`**
     (`1.253672e45`, `6.9619×` below Tromp `head`, `4.2097×` below C16+C19, `2.5990×` Österlund; exact `cpr`:
     `1253378825953507417429358323676194116579589426`).
   - **V-P clean-room verification (`REPORT.md`, PASS, 0 discrepancies)**: Independently built Signed Inclusion-Exclusion
     `Int384` C++ + pure-Python `int` counters *before* reading `033` code; confirmed `506/506` Task 1 + `170/170` Task 2
     exact 46-digit matches (incl. all 32 L-R `case 000` squares + direct non-mirrored `h1, e4`, pure-Python exact `int` on
     6 `case 000` squares + full `(-,k,noEP)` castling slice), `98/98` brute-force tests, `9/9` 1M MC z-scores in
     `[-1.73, +1.05]` SE, `5,000/5,000` `python-chess` checks, `0/116,173` legal fails, and `42/42` line-by-line proof,
     overflow, code & SHA-256 manifest checks.

2. **Task 4 — Exact 32-Man "Pawns-at-Home" Count (`experiments/034-pawns-at-home-32man/`, `experiments/007-spotchecks/Q-side2-exact/REPORT_pawns32.md`, C33)**:
   - Computed **`D1_home(32) = 25,452,174`** (`12,727,457` WTM + `12,724,717` BTM; `22,709,838` non-check + `1,371,168`
     `w_in_check` + `1,371,168` `b_in_check`; `25,452,225` candidates minus **`51`** exact 1-ply retro-blocked traps across
     3 geometric families / 22 templates, incl. unique `KQkq` unreachable `r1bqkbNr/pppppppp/7N/5n2/6n1/8/PPPPPPPP/R1BQKB1R b KQkq -`;
     BFS diameter `29`, `202,339,241` directed edges) via **two completely independent methods**: Way 1 closed-form
     combinatorial formula (`formula_count.py` + `proof.md`) and Way 2 exhaustive 64-sq FIDE forward BFS (`bfs_pawns32.cpp`).
     Both produced byte-for-byte identical subtables (`SHA-256: db1af8e9...`, `0` discrepancies across `648` rook cells &
     `64` castling cells); `50,000` visited states (`399,437` transitions) matched `python-chess 1.11.2` (`0` mismatches).
   - **V-Q Mission A clean-room verification (`REPORT_pawns32.md`, PASS, 0 discrepancies)**: Clean-room formula, exhaustive
     1-ply retro-stalemate solver, bitboard C++ BFS, `50k`-state `python-chess` audit (`397,978` moves), `51/51` zero-filter
     retro-0 checks, `162/162` hub replays, and line-by-line `proof.md` audit all matched identically.

3. **Task 5 — Exact 4-Piece Count `D1(4)` & C30 Symmetry Refutation (`experiments/035-exact-4man-count/`, `experiments/007-spotchecks/Q-side2-exact/REPORT_d1_4.md`, C34 + C30 correction)**:
   - Initial `035` implementation followed `031` (`C30`) using `Arch A-LR` ($\Psi \times \Phi$, `1,806` kk), producing
     `1,027,108,886` (`GAP_FINAL = 0`).
   - **Critical clean-room catch by V-Q (`REPORT_d1_4.md`)**: Clean-room Layer 3 **Arch A ($\Phi$-only, `3,612` kk — no
     $\Psi$ folding)** discovered and proved the **40-position $\Psi$-Asymmetry Theorem**, refuting `C30`'s claim that
     $\Psi$ (`f -> 7-f`) preserves no-castling `D1(4)` reachability: Stage-1 castling check landings (`O-O+`/`O-O-O+`) enter
     no-castling asymmetrically, creating exactly **40 genuinely 1-ply unreachable** $\Psi$-mirror positions (`10` full each
     in `KRPvK, KRRvK, KQRvK, KRvKN`, e.g. `8/8/8/8/8/8/2P5/1KR2k2 b - -`). V-Q also flagged a minor `manifest.json`
     self-hashing mismatch on `finalize_output.txt`.
   - `@exact4` upgraded all 30 families in `035` to full **Arch A ($\Phi$-only, `3,612` kk, zero $\Psi$ folding)** and fixed
     `manifest.json` (`70/70` SHA-256 exact match), natively confirming all 40 asymmetric positions and reaching the exact
     zero-gap certified count:
     - **`D1(4) = 1,027,108,846`** (`WTM = BTM = 513,554,423`; `1,026,864,320` NC + `159,794` C + `84,732` EP),
     - **`U_4 = 8,379,682`** (`26,612` `U_C1` + `8,274,176` `U_1(NC)` + `9,532` `U_2+(NC)` [incl. `4` unique depth-3 `KBPvK`
       positions `8/8/1Pk5/8/B7/1K6/8/8 b - -` + mirrors] + `58,140` `U_STM(C)` + `8,382` `U_1(C)` + `2,840` `U_1(EP)`),
     - **`GAP_FINAL = 0`**, **`D1(<= 4) = 7,224 + 3,888,250 + 1,027,108,846 = 1,031,004,320`**.
   - **V-Q Mission B post-fix re-verification (`REPORT_d1_4.md`, PASS, 0 discrepancies across all 7 layers)**: Included
     100% `python-chess` replay of all 594 seeds, 1,342 hubs, 782 castling certs, 379,648 tree nodes, 388,013 canonical
     `GAP_src`, and 4,000 full from-`S_0` 4-mirror games; **100% state-by-state Arch A set identity across all
     `1,035,488,528` states** (`|VQ \ 035| = 0, |035 \ VQ| = 0`); 100% C++ zero-filter 1-ply retro on all `4,137,088`
     Arch A `U_1`; `50,000` `python-chess` `U_1`; 100% `python-chess` depth-$d$ on all `U_2+`; 100% castling (`226,316`) &
     EP (`87,572`); `100k` movegen & `100k` retro completeness; `28/28` Lippold monotonicity; and `70/70` SHA-256 hashes.

4. **Task 5b — Further Countable Exclusions (`experiments/036-further-exclusions/`, `experiments/007-spotchecks/P-side2-bounds/task5b/REPORT_5b.md`, C35)**:
   - Surveyed 45 candidate countable exclusions on Tromp's 1M sample (`survey_report.md`, `survey_1m_output.txt`), discovering
     two orthogonal `~20%` provably sound levers: (1) 1-king 7-role 8-file Pawn-Column Chain DFA (`Mode B`, from `029` Thm
     3.1) + `A2` all-18 Bonf-2; (2) 2-king `B2` (*no local double+ check on STM king*, `-20.3%`, projecting `~7.80e44`
     stacked).
   - Implemented, formally proved (`soundness_proof_5b.md`), and computed Phase 1 (`A2` all-18 Bonf-2 + `Mode B`
     $w_M+b_M \le 4$ on `case 000`):
     - `A2` all-18 Bonf-2 (`head`): `1245133656569964110471638584159986359829383942` (`1.245134e45`, `-0.68%` vs C32);
     - `Mode B` `case 000` (`head == cpr`): `989510669007107329030444536626685504544429824` (`9.895107e44`, sub-$10^{45}$);
     - **Combined `036` (`Mode B` `000` + `A2` all-17, `head`)**: **`1003885674753729960546325643446745282484163558`**
       (**`1.003886e45`**, **`-19.9244%`** vs C32, **`5.2572×` below C16+C19**, **`8.6941×` below Tromp `head`**,
       **`2.0812×`** Österlund); `cpr`: `1003691218456927319167294463679949302684958638` (5-feature zero-ranker CV
       `R² = 0.4546`, **`1.834×` VR**).
   - **V-P Task 5b clean-room verification (`REPORT_5b.md`, PASS, 0 discrepancies)**: Clean-room Signed-IE + backward
     suffix-trie `Int384` C++ + pure-Python forward DP confirmed **`200/200` exact multi-precision integers** (`10/10`
     diverse `Mode B` squares incl. direct `h1==a1`/`h8==a8`, `3/3` Python==C++==036 triple-matches, `13/15` `A2` noEP
     castling + `12/16` `A2` EP in both `head` & `cpr`), `6,076/6,076` exhaustive pawn histories (`0` false rejects), `17/17`
     2D toy BF, `12/12` 1M HT MC `|z| <= 1.52`, `0/216,173` legal fails, and full 3,364-line code & proof audit (`23/23`
     SHA-256 PASS, 2 minor non-blocking prose/citation notes).

5. **Choices made without asking (logged)**:
   - Enforced strict board-level `[compute-request]`/`[compute-grant]`/`[compute-release]` serialization across all workers
     so heavy jobs (`bounds`, `exact4`, `verifier-bounds`, `verifier-exact`) ran one after another and total local compute
     never exceeded 2 threads at `BelowNormal` priority.
   - Kept all compiled binaries out of git under `D:\tools\builds\{bounds033,pawns32,solve4,bounds036}` and verifier
     binaries/large raw Arch A arrays (`reach_nc_fam_00..29.bin`, etc.) under `D:\tools\tmp\{s2_*,vp_bounds*,vq_exact}`;
     committed compact gzipped `D1(4)` proof-game certificates (~12.8 MB total) in `experiments/035-exact-4man-count/` per D3.
   - For Task 5b, prioritized implementing the highest-ROI 1-king Phase 1 stack (`A2` all-18 Bonf-2 + `Mode B` $w_M+b_M \le 4$
     on `case 000`) rather than 2-king `B2` (1,806 `(s_k, s_K)` pairs) to deliver a fully clean-room-verified `1.003886e45`
     bound cleanly before morning while documenting `Mode B` ($w_M+b_M=5$) and 2-king `B2` (`~7.80e44`) in `survey_report.md`.
   - Upgraded `035` to full Arch A ($\Phi$-only across all 30 families, rather than patching only the 4 $\Psi$-asymmetric
     families) for architectural uniformity and airtight 100% state-by-state set identity against V-Q.
   - Added a correction note to `C30` in `CLAIMS.md` and recorded new verified claims `C31–C35`; updated only the side-session
     section of `HANDOFF.md`, leaving the big-run and `Single next task` sections completely untouched.
   - Committed all Side session 2 outputs cleanly to local `master`. Installs: none. Nothing posted.

## 2026-12-07 — Session 6b, continued: progress check-in at 07:28

At the owner's request, `experiments/027-big-run-progress/snapshot_20261207_0728.txt`: running (runner pids
29404/36688 since the 16:05 resume; no further stop), 493 of 900 chunks, sign-in task not fired again. The slow
c000332 batch after the shutdown finished as predicted (17:25:56). Overnight 13.0-13.3 chunks/h with texel on about
11.2 of 12 threads, the fastest stretch so far. Since the resume six batches hit the 40-min cap and five positions were
kept as candidates (normal). ESTIMATED: phase 1 ends Tue 8 Dec ~14:00-16:30; whole run most likely around midnight
Wed 9 / Thu 10. 027 README and HANDOFF updated. Nothing else changed.

## 2026-12-07 — Review session (Claude): cross-model review of side-session claims C27-C35

Owner's brief (chat): review C27-C35 independently with own code, priority C35, C31-C32, C34, C33, C27; do not
touch the big run; at most 2 local threads; record "cross-model reviewed" in CLAIMS.md only for confirmed items;
commit at the end. Everything is in `experiments/037-review-c27-c35/` (README = full report). All code is my own,
written from the written definitions and the rules of chess before reading the side sessions' or verifiers' code;
binaries in `D:\tools\tmp\r037_*.exe` (not committed). The big run was only read (the tail of `progress.log` and
the texel process list, a few times).

1. **C35 (bound 1.003886e45): CONFIRMED.** `soundness_proof_5b.md` read line by line; the Mode B pawn-column algebra
   and all cases of Theorem 3.1 re-derived independently: no gap. Own counter (own Mode B automata checked against
   brute force, board-side pawn DP in C++, generic placement DP in Python) reproduces 036's logged per-square values
   exactly: 12 exact integers (a1 (0,1): U_fail, S1_fail, S2_fail, B2_fail; d4 (0,1): U_fail, S1_fail; a1 U_fail for
   six more slices) and, with a C++ port computing modulo three ~62-bit primes, all 14 a1 U_fail slices incl. the
   five with wM+bM = 4 that carry 82% of B2_fail (`c35_modeb/mod_check_a1_*output.txt`). Own Mode B predicate: 0
   failures on 594,147 legal
   positions with ≤ 6 captures from 6,000 biased games. Headline integers re-added exactly. Minor documentation
   note only: rule B2 is argued in `survey_report.md`, not in `soundness_proof_5b.md` as the C35 statement says (B2
   is not used in the bound).
2. **C31-C32: CONFIRMED.** Every exclusion is a contact check on the king of the side not to move (impossible in any
   legal position); non-checks are kept; the Bonferroni weight (K−1)(K−2)/2 ≥ [K=0] ≥ 0 gives the right direction.
   Exercised numerically through the C35 slices; 0 failures of the C16/C19 coverage conditions on 789,005 legal
   no-e.p. positions.
3. **C34 (D1(4)): CONFIRMED for everything checked** (38/38 integers): e.p. slice, castling slice (incl. the general
   STM theorem — my first locked-only version undercounted by the 1,804 home-rank-pawn cases, which the theorem's
   statement includes), all ten pawnless one-piece-each families (static and 1-ply-unreachable counts, both colour
   directions), depth 2 on those ten families (none except the same 40 KRvKB positions), the Ψ-asymmetry example,
   the depth-3 class by hand, 120/120 sampled certificates replayed. For the other 20 families (pawns, K+2-v-K) the
   saved 1-ply-unreachable list was checked position by position with my general retro code (complete for 12
   families, 60,000-position samples for 8; 1,100,000 random positions): no disagreement except labels in KBPvK —
   C1-descendants (C34 applies Theorem C1 to predecessors; with that rule my code agrees) and 4 positions C34 counts
   as 1-ply that my code finds unreachable at depth 2 (forced e.p. pre-push). Not counted exhaustively: those 20
   families' totals (66% of the no-castling positions).
4. **C33 (25,452,174): CONFIRMED.** Own full BFS (5 s) reproduces every number (12,727,457 + 12,724,717; 25,452,225
   candidates; 51 traps, the identical set); 4 traps checked by hand.
5. **C27 (N1-N4): CONFIRMED.** Proofs read; N4 retro code and N3 option builders/solvers read; 0 rejections on
   791,413 distinct legal positions from my 6,000 biased games (57% with ≤ 4 captures). Savings not re-measured.

Choices made without asking: stopped my own long d4 recount (it had matched U and S1 for (0,1)) to free a thread for
the C33/C34/C27 checks; sped up my C35 counter by grouping Black's unrestricted pieces (regression-tested: identical
integers on two slices). Compute: ≤ 2 of my threads at a time except one ~18 s overlap of a third (the castling
check). **Incident**: two of my C35 Python jobs (larger slices) grew to ~14 GB RAM together through unbounded memo
caches and free RAM fell to 7 GB (09:27); I stopped them, bounded the caches (~0.3 GB per job after) and ran a RAM
watchdog that would stop my jobs below 9 GB free (`c35_modeb/memwatch_log.txt`). The big run kept 12 texel workers
busy throughout (a 14-min gap in `progress.log` at that time was a slow head batch running since 09:01, the known
pattern). Nothing posted, nothing installed, AGENTS.md untouched.

## 2026-12-07 — Session 6b, continued: progress check-in at 14:58

At the owner's request, `experiments/027-big-run-progress/snapshot_20261207_1458.txt`: running (runner pids
29404/36688 since the 16:05 resume on 6 Dec; no further stop), 588 of 900 chunks (95 since 07:28, 12.7 chunks/h), sign-in
task not fired again. No new unusual lines since 03:22:58 (no batch capped today); four head gaps of 24-35 min behind
slow batches that finished under the cap. 13 chunks/h over the last 6 h, 15 over the last 3 h; in the 60-s sample
texel had about 10.4 of 12 threads. ESTIMATED: phase 1 ends Tue 8 Dec ~12:00-16:00; whole run still most likely
around midnight Wed 9 / Thu 10. 027 README and HANDOFF updated. Nothing else changed.

---

## 2026-12-07 — Side session 3 (Gemini swarm): Blind CV pre-registration, hard-position illegality certifier, and post-run checklist

Third background swarm session (2026-12-07 16:10 to 20:25 +11:00) preparing all post-run machinery while the Level-2 big
run (`experiments/018-big-run/`, `D:\tools\runs\big9e8`) continued running completely untouched and unread. All 6 swarm
members (`cv-prereg`, `certifier`, `checklist`, `verifier-cv` [V-R], `verifier-cert` [V-S], `monitor`) ran on
**Gemini 4 Neon (XHigh)**. Hard rules enforced throughout: **zero reads, listings, or contact of any kind with
`D:\tools\runs\big9e8`** (100% blind pre-registration); zero edits to `experiments/018-big-run/`, `external/`,
`D:\tools\src\`, `D:\tools\builds\{cprgen,texel,texel-patched}`, or `AGENTS.md`; shared compute strictly serialized via
coordinator `[compute-request]`/`[compute-grant]`/`[compute-release]` tokens at `<= 2` threads total, `BelowNormal`
priority (`0x00004000`), RAM `< 2 GB`; zero third-party installs; zero `.exe` files in repo (out-of-tree static binaries
in `D:\tools\builds\{cv038,cert039}\`); nothing posted; only the coordinator edited `HANDOFF.md`, `LOG.md`, and
`CLAIMS.md`.

1. **Task 1 — Blind Pre-Registration of Secondary Control-Variate Analysis (`experiments/038-cv-preregistration/`, `experiments/007-spotchecks/R-side3-cv-checklist/`, C36)**:
   - Evaluated 23 candidate models across 18 exact-mean `cpr` features (derived directly from verified & cross-model-reviewed
     `033`/`036` `cpr` integer counts, NEVER `head`) exclusively on `pilot1e7` (`10^7` settled draws) and Tromp 1M (`10^6`).
   - Froze 4-feature model **`C3_p0_3f_B2o17_4f`** (`Z_U_pass_000`, `Z_S1_pass_000`, `Z_S2_pass_000`, `Z_B2_o17`;
     $\kappa = 132.4$) with exact `cpr` numerators and $\beta_0$ fit on `pilot1e7` settled (avoiding Tromp 1M's C18
     Haskell `random-1.1` shift and preserving 1M as an external OOS test):
     - `pilot1e7` settled: **`4.825126e44 ± 4.6429e41`** (10-fold OOS **`R² = 0.46117`**, Phase-1 VR **`1.8559×`**,
       100-chunk empirical VR `1.9092×`, balance gate $\chi^2_4 = 1.0482, p = 0.9024$ PASS).
     - Tromp 1M external OOS: **`4.813188e44 ± 1.4541e42`** (OOS **`R² = 0.45959`** vs `0.45960` IS, VR **`1.8505×`**,
       $\chi^2_4 = 6.4761, p = 0.1663$ PASS).
     - Projected `big9e8` settled 95% half-width: **`±0.0228%–0.0256%`** (**`3.13×–3.52×`** narrower than Österlund;
       Phase-1 only `4.07×`).
   - Built frozen production post-run code (`cv_scan.cpp` → `D:\tools\builds\cv038\cv_scan.exe` [`b60b80b2...`], `apply_cv.py`
     [`7b41533e...`], `prereg_params.json` [`c975cdf3...`], `PREREGISTRATION.md` [`c4848e0b...`], BOM-free `SHA256SUMS.txt`
     `13/13`): `0.000e+00` max diff on `15,655` FENs (C++ vs Python), `100/100` `pilot1e7` chunks verified (`0` `m_cpr`
     mismatches), `15/15` fault-injection tests PASS, `pilot1e7` (`10,359` files) untouched.
   - **V-R independent verification (`REPORT.md`, PASS)**: Caught 3 Round-1 issues (Lemma 3 Condition (i) missing quadratic
     cross-term for $|\mathcal{U}| \ge 2$ with explicit counterexample, `_validate_json_certificate` accepting `{}`/`[]`,
     UTF-8 BOM in `SHA256SUMS.txt` + Lemma 1 unfixed-pawn clarification); all 3 fixed and re-verified PASS alongside fresh
     compile (`0` warnings), `14,642`-FEN clean-room `python-chess` parity (`0.000e+00`), 3-chunk bit-exact scan, exact
     `cpr` numerator verification against raw `033`/`036`, and `apply_cv.py --replay-all`.

2. **Task 2 — General Hard-Position Illegality Certificate Tool (`experiments/039-hard-pos-certifier/`, `experiments/007-spotchecks/S-side3-certifier/`, C37)**:
   - Built formally proved (`proofs.md` [`4f37325b...`]), zero-hardcoding 4-layer solver (`cert_engine.cpp` [`b9d4aca7...`] →
     `D:\tools\builds\cert039\cert_engine.exe` [`7bf3c18f...`]) + `cert039-v1` CLI (`certify.py` [`35e9995c...`]) +
     clean-room pure-Python/`python-chess` certificate verifier (`verify_cert.py` [`7f21a875...`]).
   - **Critical V-S Round-1 formal soundness catch**: V-S's line-by-line audit found **4 genuine mathematical soundness
     bugs** (3 reproduced on freshly replayed 36–66 ply FIDE legal games from `S_0`: `isOtherPromVictim` missing promotion
     rank in Rank-CSP, `PK_PXPROMP` popping only extreme `oidx`, `nPreProms` removing pre-promoted pawns from `cols[f]`,
     and `ColState` 11-pawn file cap) plus 2 L6/L4 rigor items and `__pycache__` / `ExactStateKey` hygiene. `@certifier`
     fixed all 6 across C++, Python, and `proofs.md` (incl. 100% collision-free `ExactStateKey` memoization) and re-ran the
     entire suite (`3/3` defect games survive true-kernel check and return `UNKNOWN_SURVIVING_WITNESS`).
   - **Verified results (post-fix)**:
     - **`18 / 18` target hard illegals (`Pos #13` + ALL 17 in `doc/17_illegal.txt`)**: certified **`ILLEGAL`** in **`4.616 s`**
       (V-S fresh build `5.19 s`, 18/18 bit-identical); `18/18` independently verified **PASS** by `verify_cert.py` with
       **100% bit-exact `C++ == Python` kernel and node counts**; `10/10` own + `12/12` V-S fault injections rejected.
     - **Zero false positives**: **`0 / 116,287`** in author's battery (`3,522` core + `8` proof-replayed near-miss 17 +
       `3` V-S defect games + ALL `112,754` Tromp legals incl. full-default follow-up on all `2,387` tight/trapped + `10,000`
       random), independently confirmed by V-S with **`0 / 120,938` false illegals** (adding `4,672` fresh V-S replayed
       adversarial/targeted/near-miss legal positions from `S_0`).
     - **Bonus 10k-pilot unknown (`1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`)**: honestly **`UNKNOWN`**
       (`UNKNOWN_SURVIVING_WITNESS`, `14.11 ms`; V-S confirmed at `50M` nodes / `8` retro).

3. **Task 3 — Operational Post-Run Checklist & Standalone Settlement Tooling (`experiments/040-post-run-checklist/`, `experiments/007-spotchecks/R-side3-cv-checklist/`)**:
   - Authored copy-paste-ready 5-phase `POST_RUN_CHECKLIST.md` (`cfdcd202...`) covering Run Completion/Task Removal/Freeze →
     V-J/V-M Independent Primary Verification → Track A/B Unknown Settlement (integrating `039` `certify.py`/`verify_cert.py`
     Step B1) → Primary + Frozen `038` Secondary CV (Section 4.2) + Exploratory checks → Final Sign-off/Ledgers/Retention.
   - Built strictly read-only `estimate_settled.py` (`66385751...`) + shared `settled_unknowns_schema.json` (`1fcd875c...`,
     also consumed by `038/apply_cv.py --settled`), enforcing C23/C25 & `HANDOFF.md:89-90`: reproduces C21 automatic
     (`[4.763805e+44, 4.835884e+44]`), C23 settled (`4.823004e+44 ± 6.3016e+41`, CI `[4.810653e+44, 4.835355e+44]`), and
     C23 partial auto-only (`[4.810653e+44, 4.835884e+44]`) bit-for-bit on unmodified `D:\tools\runs\pilot1e7`; passes live
     `cert039-v1` interop on `039/certificates_18.json` and `33/33` own + `30/30` independent V-R fault-injection tests.
   - **V-R independent verification (`REPORT.md`, PASS)**: Caught broken `D:\tools\builds\cpr\cpr.exe` path in Phase 2.3
     (fixed to verified GHC `dist-newstyle/.../cpr.exe` + `cprgen.exe` split), whitespace-only `.md` cert/report edge case
     in `estimate_settled.py`, and 2 minor checklist assertions; all fixed, post-V-S `039` hashes synced (`16/16` cross-repo
     hashes verified on disk, `0` stale hashes), and re-verified **PASS** (`19/19` PowerShell blocks, `12/12` Python ASTs,
     `90/90` paths, exact-`Fraction` `pilot1e7` match).

4. **Choices made without asking (logged)**:
   - Froze `038`'s $\beta_0$ exclusively on `pilot1e7` settled (`10^7` `cprgen` draws) rather than pooling with Tromp 1M so
     `beta_0` matches `big9e8`'s exact `cprgen` RNG stream without C18's `-2.7 SE` Haskell shift, keeping Tromp 1M as an
     uncontaminated external OOS validation set (`< 10^{-7}` variance difference vs 11M pooled).
   - Shared one canonical `settled_unknowns_schema.json` between `040/estimate_settled.py` and `038/apply_cv.py`, and
     verified live interoperability with `039`'s `cert039-v1` certificate JSONs.
   - Stored out-of-tree static binaries in `D:\tools\builds\{cv038,cert039}\` and verifier scratch in `D:\tools\tmp\{vr_cv,vs_cert}\`;
     removed `experiments/040-post-run-checklist/__pycache__/`; left `AGENTS.md`, `experiments/018-big-run/`, and
     `D:\tools\runs\big9e8/` completely untouched; updated `CLAIMS.md` (C36–C37), `HANDOFF.md` (Side session 3), and
     committed locally to `master`. Installs: none. Nothing posted.

## 2026-12-07 — Session 6b, continued: progress check-in at 20:30

At the owner's request, `experiments/027-big-run-progress/snapshot_20261207_2030.txt` (plus
`windows_20261207_2030.txt`, chunks per time window from `progress.log`): running (runner pids 29404/36688, no stop
since the 16:05 resume on 6 Dec), 645 of 900 chunks, sign-in task not fired again. Slower in the afternoon and
evening: 13.3 chunks/h from 14:58 to 16:10, 7.8 from 16:10 to 20:25. Two causes fit, share not established: one batch
hit the 40-min cap (c000637 b00322, 19:49:24; all 200 positions then finished one by one, none kept as candidate),
giving a 79-min head gap; and side session 3 ran 16:10-20:25 with up to 2 threads at BelowNormal. In the 60-s sample
after it ended, texel had about 10.3 of 12 threads. ESTIMATED: phase 1 ends Tue 8 Dec ~16:00-20:30; whole run most
likely Thu 10 Dec early morning (range Wed 9 evening to Thu 10 evening). 027 README and HANDOFF updated. Nothing else
changed.

## 2026-12-07 — Review session 2 (Claude): cross-model review of C36, C37 and the 040 checklist

Owner's brief (chat): review C36 (038) and C37 (039) plus 040's checklist; do not touch the big run or read
`D:\tools\runs\big9e8`; at most 2 threads; commit at the end. Full report: `experiments/041-review-c36-c37/README.md`
(own code in `c37/`, raw outputs in `c37/out/`, notes `c36_notes.md`, `checklist_notes.md`).

1. **C37 (certifier): CONFIRMED within the tests run.** proofs.md and cert_engine.cpp re-derived rule by rule, incl.
   the V-S fix areas: no unsound step (L6 over-states "leaveOrigB <= T" when the bishop never leaves; harmless since
   END has no outgoing edges). Tests on the frozen binary at default budgets: 0 ILLEGAL on 7,300 known-legal
   positions (random walks from replayed legal near-misses of 17 of 18 targets: the 14 saved ones, 50 new ones found
   here with texel); texel's 15 s proof search found 0 proofs for 290 certifier-ILLEGAL perturbations of the
   targets but 50 of 72 certifier-UNKNOWN ones (calibration); the 137 basic-rule ILLEGALs re-checked with
   python-chess. Not done: exhaustive 3-man check (the engine runs to its 20M-node budget on nearly every 3-man
   position, 28 positions in 10 min) and few-capture games aimed at V-S's bug classes (script written, not run).
2. **C36 (CV): unbiasedness algebra and code CONFIRMED; no-tuning-on-big-run-data CONFIRMED (no technical
   blinding exists, but beta_0, means, model and gates leave almost no freedom and are frozen in bf91cf5). ISSUE
   (gap, not an error found):** the exact means are exact counts of what the 033/036 counters count; that this is
   exactly the predicate cv_scan evaluates is only checked statistically. The pilot bounds a parity bias to ~0.22% of
   L (~10x the claimed precision) and the big-run gates would PASS a bias of roughly 2-3 SE of the CV estimate.
3. **040 checklist: 7 gaps** (`checklist_notes.md`): no rule for a Track A / Track B conflict (proof game for a
   certified position must HALT and withdraw all cert039 verdicts); no positive controls for certifier verdicts;
   CV gate blind to the parity gap; Track A1 has no enforced time limit; experiment number 041 used three ways (use
   the next free number for the results folder); `--require-complete` shown unconditionally; `attrib +R` never undone.

Choices made without asking: my texel runs at Normal priority (the certifier sets itself to BelowNormal; the big
run's texel workers are BelowNormal), so up to 2 threads were taken from the big run 21:47-22:40; full-budget
walks of all 16,674 positions (4-5 h) replaced by per-seed samples; full 25,421 perturbations replaced by a 1,818
selection. The owner stopped one certifier process at ~22:38 (walk sample B at 2,650 of 4,500, results kept); I then
stopped the 3-man timing test and wrapped up. Renaming the folder to 042 failed on a file lock; kept as 041. The big
run was not read or touched (its runner pids 29404/36688 still running at the end). Nothing installed or posted.

## 2026-12-07 — Session 6b, continued: progress check-in at 23:51

At the owner's request, `experiments/027-big-run-progress/snapshot_20261207_2351.txt`: running (runner pids
29404/36688, no stop since the 16:05 resume on 6 Dec), 685 of 900 chunks (40 since 20:30, 11.9 chunks/h), sign-in task
not fired again, no new unusual lines (no capped batch since 19:49:24), one 36-min head gap. Found beside the run
(`others_20261207_2351.txt`): an agent session in Antigravity started two Python computations for
`experiments/041-lower-bound/` at 23:50-23:52, about one thread each, at Normal priority (its ctypes
`SetPriorityClass(-1, 0x4000)` call apparently had no effect), so above texel's BelowNormal: while they run the big run
loses ~2 of 12 threads. That untracked folder also reuses the number 041 (`041-review-c36-c37` is committed). Left
untouched; reported to the owner. ESTIMATED: phase 1 ends Tue 8 Dec ~16:30-20:00; whole run most likely Thu 10 Dec
early morning. 027 README and HANDOFF updated.

## 2026-12-08 — Session 6b, continued: progress check-in at 07:23

At the owner's request, `experiments/027-big-run-progress/snapshot_20261208_0723.txt`: running (runner pids
29404/36688, no stop since the 16:05 resume on 6 Dec), 771 of 900 chunks (86 overnight since 23:51, 11.4 chunks/h,
vs 13 the night before), sign-in task not fired again, no new unusual lines; five head gaps of 21-36 min. Thread-s per
chunk (3,600-5,900) and generation time (28-44 s) are up, which fits competition for the CPU:
`others_20261208_0725.txt` shows the Antigravity session working on `experiments/041-lower-bound/` through the night
(files changed 05:40-07:24; `bound_ub.py` started 07:13 at Normal priority, about one thread), and in the 60-s sample
other programs used 31.4% of the CPU (Antigravity 12.8%) with texel on about 8.3 of 12 threads. Left untouched;
reported to the owner. ESTIMATED: phase 1 ends Tue 8 Dec ~17:30-20:30; whole run most likely Thu 10 Dec morning
(~04:00-06:00; range Wed 9 late evening to Thu 10 night). 027 README and HANDOFF updated.

## 2026-12-08 — Session 6b, continued: progress check-in at 16:15

At the owner's request, `experiments/027-big-run-progress/snapshot_20261208_1615.txt`: running (runner pids
29404/36688, no stop since the 16:05 resume on 6 Dec), 860 of 900 chunks (89 since 07:23, 10.0 chunks/h), sign-in task
not fired again. Three more batches hit the 40-min cap (c000774, c000804, c000841) and one more position was kept as
candidate (11:53:56), as designed; they caused head gaps of 80 and 55 min. In the 60-s sample texel had about 10.2 of
12 threads (other programs 14.9%, Antigravity 8.4%); no Python job besides the runner among the top users.
Candidates so far 48,545,468, so ~51,000 stage-2 positions expected at π = 0.001. ESTIMATED: phase 1 ends Tue 8 Dec
~20:00-21:00; whole run most likely Thu 10 Dec morning (~04:00-06:00; range Wed 9 late evening to Thu 10 night). 027
README and HANDOFF updated.

## 2026-12-08 — Session 6b, continued: phase 1 complete, stage 2 started (check-in at 20:31)

At the owner's request, `experiments/027-big-run-progress/snapshot_20261208_2031.txt` and a new read-only script for
stage-2 progress, `027/s2_rate.ps1` (reads `progress.log` and the `meta.json` files under `s2\batches`), output
`s2_20261208_2034.txt`. Phase 1 completed at 19:40:47 (900 of 900 chunks, 900,000,000 draws, 74,872,441 survivors,
50,801,071 candidates; COMPUTED by the run, not yet verified). Phase 2 at 19:49:11 selected 50,823 candidates
(π = 0.001; the expectation is 50,801 ± ~225). Phase 3 (stage 2) started 20:01:36 with 12,706 batches of 4. By 20:34,
165 batches finished, all rc 0, 26.8 s per position on finished batches (biased low: three were still running after
26-29 min); 298 batches/h. ESTIMATED from these first 33 min: stage 2 ~42 h, i.e. ends ~Thu 10 Dec 10:00-16:00, above
the planned 22-39 h (other programs used ~17% of the CPU in the 60-s sample); whole run most likely Thu 10 Dec evening,
range Thu morning to Fri 11 Dec. Runner pids unchanged, no stop. 027 README (incl. `s2_rate.ps1` usage) and HANDOFF
updated.

## 2026-12-08 — Session 6b, continued: what phase 1 already tells us (043, C38)

The owner asked whether anything can be learned before stage 2 ends. New `experiments/043-phase1-interim/`
(`phase1_interim.py`, read-only over the 900 `s1\c*.done.json` files and the pilot's `estimate.json`; seconds; output
`phase1_interim_output.txt`). U = (N/n) Σ_candidates 1/m + B_omit = 4.827627e44, SE 6.62e40, 95% CI ±0.0269%: the
estimate if every candidate were legal, so an estimate of an upper limit on L (ESTIMATED; counts COMPUTED by the
run). `018/estimate.py`'s own `compute` with no stage-2 rows gives the same (imported read-only with `python -B`; its
`__pycache__` dates from 5 Dec). Consistency checks pass: chunk-spread SE 0.988× draw-level, lag-1 r = −0.077, no
shift across the 5 Dec stop (z = −0.70) or 6 Dec shutdown (z = +0.63), survivor and candidate rates as in the pilot.
Österlund's estimate is 0.0816% below U (z = +1.89), consistent with ~0.08% (SE 0.043%) of candidates being illegal;
the pilot found 0.035%. Added CLAIMS C38 (unverified). Numbered 043 because 042 was suggested to the owner for the
untracked `041-lower-bound`. HANDOFF updated.

## 2026-12-08 — Session 6b, continued: research direction recorded for after the run (owner's request)

The owner asked whether, instead of more compute, a new method could be found (the original idea: a formula over every
combination of pieces, minus what is not legal). Recorded in HANDOFF ("Research direction after the run") as
CONJECTURED, not started: (1) exact counts of the simple static rules of C15, each a new proven upper bound; (2) make
texel's pawn/capture feasibility countable; (3) a hybrid estimate, exact formula count times one minus a small sampled
illegal share. With C15's shares the ladder is 8.73e45 (Tromp) → 1.004e45 (proven, C35) → ≈ 7.2e44 (all simple rules)
→ 4.83e44 (texel stage 1, C38) vs ≈ 4.82e44 true; the last ~2-4e41 deep-illegal positions keep it near-exact, not
exact. The owner may try it personally; nothing to start without the owner. Correction to the chat only: an earlier
reply of mine gave the proven bound as "1.004 × 10^44"; it is 1.004 × 10^45 (C35). Also noted in HANDOFF that the
old next-task item 4 (`D1(4)`) is done (C34).

## 2026-12-09 — Session 6b, continued: stage-2 check-in at 07:43

At the owner's request, `experiments/027-big-run-progress/s2_20261209_0743.txt` (`s2_rate.ps1`),
`snapshot_20261209_0743.txt` and `others_20261209_0746.txt`. Stage 2: 2,832 of 12,706 batches finished (22.3%,
11,328 positions), all rc 0, longest 3,924 s (cap 7,200 s); 242 batches/h since 20:01 on 8 Dec, 267-288 over the last
1-6 h; 44.3 s per position on finished batches (biased low; pilot 40.1 s), above `RUN.md`'s 18-33 s. Runner pids
unchanged, no stop, sign-in task not fired again; texel about 10.1 of 12 threads in the 60-s sample. Beside it, the
Antigravity session working in `experiments/044-hybrid-bound/` (untracked; started by the owner with the hybrid-task
prompt) runs two jobs at BelowNormal with one CPU each (affinity 0x2, 0x1), within the owner's 2-thread cap.
ESTIMATED: stage 2 ends Thu 10 Dec ~18:00-21:00 (up to ~Fri 00:30 at the overall rate); whole run most likely in the
night Thu 10 / Fri 11 Dec, range Thu late evening to Fri 11 evening. 027 README and HANDOFF updated.

## 2026-12-09 — Session 6b, continued: stage-2 check-in at 16:16

At the owner's request, `experiments/027-big-run-progress/s2_20261209_1616.txt` and `snapshot_20261209_1616.txt`.
Stage 2: 5,087 of 12,706 batches (40.0%, 20,348 positions), all rc 0, longest batch still 3,924 s; 2,255 batches
since 07:43 (264/h), hourly 241-295 since 07:00; 42.8 s per position on finished batches. Runner pids unchanged, no
stop, sign-in task not fired again, no unusual lines; texel about 10.4 of 12 threads in the 60-s sample (Antigravity
7.5%, python 3.7%). ESTIMATED: stage 2 ends Thu 10 Dec ~20:30-22:30; whole run most likely early Fri 11 Dec, range Thu
late night to Fri 11 evening. 027 README and HANDOFF updated.

## 2026-12-09 — Session 6b, continued: stage-2 check-in at 21:22

At the owner's request, `experiments/027-big-run-progress/s2_20261209_2122.txt` and `snapshot_20261209_2122.txt`.
Stage 2: 6,584 of 12,706 batches (51.8%, 26,336 positions), all rc 0, longest 3,924 s; 1,497 batches since 16:16
(293/h; 311/h over the last 3 h), the fastest stretch so far; 41.4 s per position on finished batches. Runner pids
unchanged, no stop, sign-in task not fired again, no unusual lines; texel about 9.8 of 12 threads in the 60-s sample
(Edge 10.5%, `cc1plus` 2.4%). ESTIMATED: stage 2 ends Thu 10 Dec ~17:00-21:00; whole run most likely in the night
Thu 10 / Fri 11 Dec, range Thu evening to Fri 11 evening. 027 README and HANDOFF updated.

## 2026-12-09 — Session 6b, continued: stage-2 check-in at 23:46

At the owner's request, `experiments/027-big-run-progress/s2_20261209_2346.txt`, `snapshot_20261209_2346.txt` and
`memory_20261209_2350.txt`. Stage 2: 7,178 of 12,706 batches (56.5%), all rc 0; 247 batches/h since 21:22; new longest
batch b06428 at 6,411 s (under the 7,200-s cap). Runner pids unchanged, no stop, no unusual lines; texel about 10.6 of
12 threads. Free RAM had fallen to 9.9 GB (16 GB at 16:16): `clean_twoking_fast.exe`, an Antigravity verifier for the
untracked `experiments/045-two-king/` (started 23:21, BelowNormal, one CPU), holds 9.6 GB and grew ~3 MB per 20 s
(~0.5 GB/h) over four samples; commit 29.7 of 36.8 GB; texel uses 1.5 GB. Left alone, reported to the owner.
ESTIMATED: stage 2 ends Thu 10 Dec ~18:30-21:00; whole run most likely in the night Thu 10 / Fri 11 Dec. 027 README and
HANDOFF updated.

## 2026-12-10 — Session 6b, continued: stage-2 check-in at 07:49; memory incident at 00:43

At the owner's request, `experiments/027-big-run-progress/s2_20261210_0749.txt`, `snapshot_20261210_0749.txt`,
`memory_20261210_0749.txt`, and the evidence file `incident_20261210_0043.txt`. Stage 2: 9,594 of 12,706 batches
(75.5%), ~300 batches/h over the last 1-6 h, texel about 10 of 12 threads. **Incident**: at 00:42:20 Windows logged
low virtual memory, with `clean_twoking_fast.exe` (an Antigravity verifier for the untracked `experiments/045-two-king/`,
the process noted at 23:46) at 29.7 GB; at 00:43:07-08, 20 stage-2 batches (b07475-b07502) failed before texel ran (no
meta.json/final.txt; inferred: process creation failed at the commit limit) and b07496/b07497 ended with run errors
0xC00000FD and 0xC0000142 (8 positions now `unknown: fail: run-error`, which phase 4 retries by the code's own rule);
the verifier crashed at 00:43:10 and stage 2 went on. progress.log has no stage-2 line since 00:43:09 (7,450). From
`pipeline.py` (f.result() in order inside `with ThreadPoolExecutor`) and Python's executor, EXPECTED: the queue keeps
running, then the runner exits with the stored exception (~Thu 18:00) before phases 4-6; a resume redoes the 20
batches and continues. Four earlier low-memory events on 9 Dec (12:36, 13:00, 13:02, 21:48; Antigravity counters)
caused no failure. Nothing changed in the run; HANDOFF has an "ACTION NEEDED when the runner exits" bullet. Reported to
the owner, with the advice to keep other jobs far from the commit limit until the run is done.

## 2026-12-11 — Session 6b, continued: the big run finished (C39, experiment 046)

At the owner's request (status check at 17:40). The first runner finished its stage-2 queue (last batch ~18:06 on
10 Dec) and exited with the exception stored at 00:43 (`OSError: [WinError 1455] The paging file is too small`, in
`console.txt`), as predicted on 10 Dec. The run was resumed at 19:19:41 on 10 Dec (pid 6948; not by the sign-in task,
whose log has no entry; who started it is not recorded here), redid the 20 failed batches (19:19-19:26), ran the six
retry seeds (507 → 70 unresolved), the one-ply fallback (7 proofs), the replay (50,760 proofs, 0 failures) and the
estimate; "all phases complete" at 06:31:16 on 11 Dec, same code and binary hashes as at the start. Result (COMPUTED
counts, ESTIMATED L; not verified): 50,760 legal, 0 illegal, 63 unresolved of 50,823; L = 4.821954e44 (unresolved
illegal) to 4.827627e44 (unresolved legal); 95% interval [4.820025e44, 4.828924e44], ±0.092%, 1.15× wider than
Österlund's ±0.080% until the 63 are settled; his 4.823692e44 lies inside. The 8 positions whose stage-2 run crashed
on 10 Dec were all proved legal in the retries. Copied the run's outputs into the new `experiments/046-big-run-results/`
(estimate.txt/.json, logs, SHA-256 of the raw files on D:, outcome of the 8 crashed positions); added CLAIMS C39
(unverified); HANDOFF updated (run finished; next: owner's go-ahead to remove the sign-in task, the 040 checklist,
settlement of the 63). Nothing else run.

## 2026-12-12 — Session 6b, continued: read-through of the Antigravity experiments 044 and 045

At the owner's request. No new commits since 827153d; the two relevant ones are 6bde4ef (044, 9 Dec) and fbc68f1
(045, 10 Dec). 044 (`SUMMARY.md`): an explicit, exactly counted superset R_2 of the legal positions (distinct D1
positions, multiplicity 1, exact all-8-ray inclusion-exclusion instead of Bonferroni, plus untruncated pawn-column
"Mode A"), |R_2| = 985,277,214,587,862,047,462,011,545,154,379,649,487,140,090 ≈ 9.8528e44, 1.85% below C35; a reading
of texel's ProofKernel (depends on pawns, material incl. bishop colours, castling, a few fixed squares, not on the
other pieces' squares); a hybrid estimator design. 045: rule B2 (the side to move is attacked by at most one
contact, knight or pawn attacker, since such checks cannot be discovered and only one piece moves, castling giving
none); R_3 = R_2 ∩ B2; |R_3| ≈ 7.825e44 is ESTIMATED from Tromp's 1M sample (the exact count needs the prepared
`045/post_run_job`, ~6-11 h on 12 threads; not run: no outputs, no process). Both report verification by separate
agents inside the Antigravity swarm; no cross-model review yet; not in CLAIMS (their draft numbers C39-C43 collide
with our C39). My own reading of the B2 argument agrees (not a full review). HANDOFF's table now lists these as
claimed and pending review.

## 2026-12-14 — Session 6b, continued: repository prepared for GitHub (owner's request)

The owner asked to publish this folder to https://github.com/camerononfr/Chess-Position-Count under the pseudonym
`camerononfr`. Scan before anything else (every file incl. contents and inside `.gz`; report kept outside the
repository): the owner said the local user name, the device name and `C:\Users` paths do not matter; the owner's real
name appears in no file; other e-mail addresses in committed files are third parties' public addresses from their
GitHub data (Österlund, Tromp). No file git would publish is over 50 MB (largest 7.2 MB; the >50 MB files are all in
the ignored `external/`). The 41 local commits on `master` carry the old local author, so `main` starts as a new
branch with no history and one commit by `camerononfr` (repository-local git config, GitHub no-reply address);
`master` stays local. Added: `.gitignore` entries for build outputs, binaries and caches (and dropped the two tracked
`.pyc` files from the new commit), an MIT `LICENSE` (copyright camerononfr), and `README.md` (the text GitHub created).
The untracked `experiments/041-lower-bound/` (Antigravity) is included as it stands. The GitHub repository already
had one commit made on the website; whether to replace it is the owner's decision (asked before pushing).

## 2026-12-16 — Session 6b, continued: published to GitHub (owner's go-ahead)

With the owner's go-ahead, `main` was force-pushed over the commit made on the website. The owner then deleted the
GitHub repository and created it again empty, so that it starts from our single commit only; this entry is part of
that commit, which replaces the local `6dd91fe` (same content apart from this entry). `master` was not pushed.
