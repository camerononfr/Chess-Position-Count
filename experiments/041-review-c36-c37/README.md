# 041 — Review session 2 (Claude): C36 (CV pre-registration), C37 (illegality certifier), 040 checklist

Owner's brief (chat, 2026-12-07): review C36 (`038`) and C37 (`039`) plus `040`'s checklist; do not touch the big run
or read `D:\tools\runs\big9e8`; at most 2 threads; commit at the end. (1) C37: look in `proofs.md` for any way the
tool could call a legal position illegal, especially where V-S found bugs; build adversarial legal near-misses of the
18 targets and run them; any ILLEGAL on a legal position is a failure. (2) C36: confirm unbiasedness with frozen beta
and exact means, and that nothing could have been tuned on big-run data. (3) Gaps in the checklist.

All code here is my own, written for this review (`c37/`); raw outputs in `c37/out/` (files over 300 kB gzipped with
`gzip -n -9`). The certifier was always the frozen binary `D:\tools\builds\cert039\cert_engine.exe` (SHA-256
`7bf3c18f…`, checked by every run; `cert_engine.cpp` hash `b9d4aca7…` matches). Default budgets of `certify.py`
(20M nodes, 200k kernels, 4 retro, 64 rank splits) unless stated. Texel proof-game search exactly as 039 and V-S ran
it (`texelutil -j 1 proofgame -f -o`, `TEXEL_PATCH_EP=1`, NFI unset). Every proof game counted here was replayed
from the start position in python-chess with no null moves and compared with the exact 4-field FEN.

## Verdicts

| Item | Verdict | One line |
|---|---|---|
| C37 soundness (proofs.md + code) | **CONFIRMED** (no unsound step found) | Every rule re-derived; the areas V-S fixed read correctly; one harmless over-statement (L6). |
| C37 adversarial legal near-misses | **CONFIRMED** (0 false ILLEGAL) | 7,300 known-legal positions next to 17 of the 18 targets: 0 ILLEGAL. Texel found no proof game for any of 290 certifier-ILLEGAL perturbations, while the same search proved 50 of 72 certifier-UNKNOWN ones legal. |
| C36 unbiasedness (frozen beta, exact means) | **ISSUE FOUND** (proof gap, no error found) | The algebra and code are right; but "exact means" are exact counts of what the 033/036 counters count, and that this equals what cv_scan evaluates per draw is only checked statistically, at ~10x coarser than the big run's claimed precision; the gates cannot catch a defect worth ~2-3 SE. |
| C36 nothing tuned on big-run data | **CONFIRMED** (within what can be checked) | beta_0 is a deterministic pilot fit, means are combinatorial, model choice leaves almost no freedom, all frozen in commit bf91cf5 before the run ends. No technical blinding exists, so peeking cannot be excluded, only shown to be nearly useless. |
| 040 checklist | **ISSUE FOUND** (7 gaps, none fatal) | Most important: no rule for a Track A / Track B contradiction, no positive controls for certifier verdicts, Track A1 has no time limit. |

## C37 details

### Reading (`proofs.md`, `cert_engine.cpp` Layers 0-3)
Re-derived each rule myself: Theorem 0.2 / Lemma 0.3 (BLOCKED incl. castling squares, dead trapped bishops,
sealed promotion squares), N1 (material; the C19 event bound is the per-move accounting of C19's proof: pawn
captures + captured pawns, with dead trapped bishops removed; valid), N2 (blocked-square DP; injective assignment;
minimal promotion set is a valid lower bound), Layer 1 (case (c) correctly forces the rank-6 pawn to be the
preSq pawn), Layer 2 kernel abstraction (PCXPC moved to the end; e.p. as PXP with 0 prior captures; forward-promoted
pawns kept at column tips; leaf equalities exact), mid-search bounds (C19 potential on S, file-distance EMD relaxation,
bishop-colour bound), rank-CSP and case splitting (budget exhaustion = not refuted), L1-L7 DAG edges, Lemma 6.1
(all four blocking cases, incl. the capture-at-the-same-ply corner and castling paths), L8a/L8b (cage counting,
captured-victim entry: the initial occupant is always the victim's colour, so the victim cannot capture it), exit
cycle and max-flow, and Layer 3 (complete relaxed predecessor test: the dummy uncapture only matters as a blocker;
castling/e.p. relaxations are monotone; P.ep set forces the double push).
- **L6 over-statement (harmless)**: L6 is applied even when the original bishop is still on its home square at the
  end, where "leaveOrigB <= T" is false. It cannot create a false refutation: END has no outgoing edges, so no cycle can
  use that edge, and the occupancy facts it adds stay true with leaveOrigB = T+1.
- **verify_cert.py** is a second implementation of the same lemmas by the same author (bit-exact node counts). It
  protects against C++ slips, not against a wrong lemma; the checklist's subagent audit is what covers that.

### Tests (all in `c37/`, summary `c37/out/FINAL_SUMMARY.txt`)
1. **Random walks from legal near-misses** (`walks.py`, `sample_walks.py`, `run_cert.py`). Seeds = every saved
   near-miss proof game of the targets (8 from 039, 6 from V-S: O1, O2, O4, O5, O6, O11, O14, O16, O17), 3 saved
   pilot-#13 controls (024), and 50 new near-misses found here (item 3). From each seed, random walks biased to
   quiet piece moves (rarely captures/pawn moves) keep the target's pawn structure and material, so the certifier
   sees nearly the target's proof kernels; every visited position is legal by construction.
   - part 1 (O1, O2, start of O5): 2,600 positions; part B (planned 300 per seed over 12 seeds + 3 #13 seeds;
     stopped by the owner at 2,650 of 4,500, after O5, O6, O11, O14, O16, O17, NM01, NM04 and 250 of NM05; the #13,
     NM14, NM16, NM17 seeds were not reached); part C (50 new seeds + 40 walk positions each): 2,050. Targets
     covered by at least one legal near-miss and its walks: all except O15 (#13 through the 3 new T00 seeds).
   - **7,300 known-legal positions, 0 ILLEGAL.** 423 hit the budget (UNKNOWN), mostly near O5 (117 of its 300).
     One of them re-run at 20x budget (400M nodes) still ran out of budget (143 s), so such positions cannot be pushed
     to completion here.
2. **Perturbation attack** (`perturb.py`, `select_perturb.py`, `attack.py`). All single-step changes of the 18
   targets (25,421: move/swap/retype/recolor/remove/side-to-move). 1,818 selected (per target 70 touching the squares
   named in its own 039 certificate + 30 others + side-to-move flip), certified at 300k nodes: 937 ILLEGAL, 663
   UNKNOWN with witness, 218 over budget. The 137 ILLEGAL by basic rules (side not to move in check 123, adjacent
   kings 8, triple check 6) all re-checked true with python-chess. Of the other 800, a stratified 290 (all
   RETRO_1PLY, TEMPORAL_CYCLE, RANK_CSP; 40 each of cage/prom-matching/kernel-exhaustion/empty-kernel; 10-20 of the
   static rules) went to texel's proof-game search with a 15 s cap: **0 proof games**; texel itself said illegal
   on 122, gave up on 100, timed out on 68.
3. **Calibration / new seeds** (`seed_hunt.py`): the same 15 s texel search on 72 certifier-UNKNOWN perturbations
   (4 per target) found 50 replayed proof games (69%; for every target except O15 and O17). So the attack had real
   power: a false ILLEGAL among easy-legal perturbations would very likely have been caught.
4. **Not done**: (a) exhaustive 3-man test (`enum3.py`, `check3.py`): my enumeration reproduces |S_3| = 3,891,590
   exactly, but the certifier spends its whole 20M-node budget on almost every 3-man position (29 captures make the
   kernel search explode): 28 positions in 10 min, so the test is infeasible with this tool; stopped. (b) Few-capture
   games steered into V-S's bug classes (`tight_games.py`, smoke-tested on 30 games): not run for lack of time/threads.

Limits: tests are by construction; legality of the near-miss walk positions is certain, but the certifier's ILLEGAL
verdicts on the 510 un-attacked perturbations and the 68 timeouts remain unchecked; no near-miss seed for O15.

## C36 and checklist details
See `c36_notes.md` and `checklist_notes.md`.

## Compute and choices made without asking
- At most 2 of my processes at a time, except one ~2-min generation step overlapping (enumeration of S_3). The
  certifier sets itself to BelowNormal; my texel runs used Normal priority (the big run's texel workers run at
  BelowNormal), i.e. 2 threads taken from the big run while they ran (~21:47-22:40).
- Full-budget walks of all 16,674 positions would have taken 4-5 h; stopped after 2,600 and replaced by per-seed
  samples. The full 25,421 perturbations at 300k nodes would have taken hours; replaced by the 1,818 selection.
- The owner stopped one certifier process at ~22:38 (walk sample B, at 2,650 of 4,500; its results are saved).
  After that I stopped the 3-man timing test and wrapped up.
- Renaming this folder to 042 (to leave 041 to the checklist) failed on a file lock; kept as 041.
- The big run was not read or touched (only its process list was looked at, to check my priorities).
