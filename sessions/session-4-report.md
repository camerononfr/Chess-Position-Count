# Session 4 report (2026-12-04, Claude)

Brief: `sessions/session-4.md`. Permissions as before; nothing installed on C:, nothing posted or submitted.
Every session-4 claim was re-checked by a subagent that did not produce it: V-I (C19), V-J (C18, C21 and the estimator).

## Plain-English summary
1. The new position generator is hundreds of times faster than before and gives exactly the same positions as Tromp's own program. Making candidate positions now costs almost nothing.
2. A 10-million-draw trial run agrees with Österlund's number. But texel couldn't settle 24 of the 2,851 sampled positions, and that makes our honest error band about 9× wider than his.
3. So "3× narrower than Österlund" holds only if those hard positions get solved. The 4-5-day big run is packaged as one command (`experiments/018-big-run/RUN.md`), not started.
4. The missing step in last session's upper bound is now proved and independently checked. So 5.28 × 10^45 is a proven upper bound, 40% below Tromp's.
5. Nobody has published an exact count of reachable positions with 3 or more pieces. The 3-piece count (at most 3,888,594) is a small, genuinely new first target.

## Status of the tasks

| # | Task | Result | Evidence |
|---|---|---|---|
| 1a | Fast native generator | `cprgen`: exact C++ port of the unranker and the sound rules. Identical to Tromp's golden files (1,111,100 lines), the Node port (25,000 fresh ranks), session 3's 1M feature table and, per V-J, Tromp's own `cpr.exe` on 2,212 pilot ranks. 9.3 µs per draw. | `experiments/016-native-generator/`, C18 |
| 1b | 10^7-draw pilot | 831,706 survivors → 564,026 candidates → 2,851 sampled: 2,827 legal (proofs replayed), 0 illegal, 24 unknown. Interval **[4.763805e44, 4.835884e44]**; 4.823586e44 if the unknowns are legal (Österlund 4.823692e44). | `experiments/017-pilot-1e7/`, C21 |
| 1c | Projection for 9e8 | ≈ 4-5 days. Sampling ±0.027% (2.98× narrower than Österlund), but the unknowns make the honest interval ≈ 0.88%, 5.5× **wider**. "3× narrower" does **not** hold up unless nearly all unknowns are resolved and turn out mostly legal. | `experiments/017…/projection_output.txt`, C22 |
| 1d | Big run ready to run without me | `RUN.md`, `big_run.json` (seed 20261205), `run_big.cmd` (one command), `status.cmd`; resumable, crash-tested (byte-identical after two kills); dry-run of the exact config on one chunk. **Not started.** | `experiments/018-big-run/` |
| 2 | Condition P | **Proved** (potential argument on files with opposing pawns). V-I: PROVEN with minor corrections (applied); 0 counterexamples in ~130M checks (V-I) and 19.5M plies of 113,466 proof games (lead). Bounds 5.2776e45 and Tromp's 8.7279e45 now proven. | `experiments/019-condition-p/`, C19, C16 |
| 3 | Exact-count design | No published exact D1 count for k ≥ 3 men (Kryukov/OEIS, Syzygy, Nalimov, Lomonosov count static legality; Lippold 1996 is closest). Differences from D1 tabulated. Proposed: **D1(3)**, ≤ 3,888,594; method designed. | `notes/tablebase-counts.md`, `experiments/020-exact-count-design/`, C20 |
| 4 | Wrap-up | HANDOFF (with session 5 proposal), LOG, CLAIMS (C16 update, C18-C22), this report, commit. | |

## Details

### 1. Generator, pipeline, pilot
- **Generator.** `cprgen.cpp` reproduces Tromp's ranking exactly; it builds its 0.8 GB offset tables in 1.6 s. One
  thread does 107,000 draws/s; 12 threads ~580,000. For comparison, the Node port took 2-6 ms per draw. V-J
  re-implemented the sampler in Python (1,092,000 ranks identical) and compared against Tromp's own `cpr.exe`.
- **texel's `-j`** keeps at most 2 × workers positions in flight past the oldest unfinished one. So one slow position
  stalls everything. The runner therefore uses 12 single-thread texel processes taking 200-position batches from a
  queue.
- **Runner.** Chunks with independent random streams; atomic outputs; a chunk is done only when its `done.json`
  exists; stage-2 sample = independent Bernoulli selection by SHA-256; nothing is ever dropped. Problems found by
  tests or by the pilot were fixed during the session (LOG item 5). Among them: a killed stage-2 batch discarded a
  proof it had already found; one slow stage-1 position stalled the pilot for 8 minutes.
- **Pilot numbers.** Draw-level shares match session 3. Relative variance per draw 16.92 (predicted 17.05).
  Stage 2 averaged 40 s of thread time per position, the retries 178 s per unresolved position. Stage 1 cost 33-49 ms
  of thread time per survivor depending on machine load (verifier subagents shared the machine); 40 ms is used for
  projections.
- **The unknowns.** 23 of the 24 end in "No possible last move, all moves rejected". In stage 2 that message refers
  to the end of texel's chosen *path*, not to the start position, so it does not show the position is illegal. And
  texel's stage 2 can never output "illegal". So a truly illegal candidate can only appear as an unknown. Retry
  seeds 1-3 resolved 19 of the 43; seeds 4-6 resolved none.

### 2. Condition P
Let O be the number of files holding a black pawn directly above a white pawn among that file's pawns:
- O starts at 8.
- Pushes, piece moves, castling and promotions never lower it.
- A capture lowers it by at most 1, plus 1 more if a pawn is captured.

So O ≥ 8 − captures − pawn captures. With the bookkeeping (pawns + promotions + pawns captured = 8 per side), this
is exactly Tromp's `minopp` with the game's true promotion counts. His two guards follow from O ≤ min(white pawns,
black pawns). Any valid lower bound on promotions only weakens all three conditions. V-I also showed by an
exhaustive identity check that `CountChess.hs` counts exactly Σ over positions of their number of representations.
That makes "covered ⇒ counted" a computed fact, not just a reading of the code.

### 3. Few-man counts
Kryukov's NULP (OEIS A318266) and the Syzygy statistics agree with each other where comparable. Both count
positions with one king each, no pawn on rank 1/8 and the side not to move not in check, up to symmetry. Neither
excludes unreachable positions, and NULP even includes unreachable castling and e.p. cases. What separates D1 from
them at 3 men:
- castling adds at most 194 positions;
- impossible checks remove ≥ 2,760;
- retro-stalemates remove ≥ 8.

Pawn and promotion counting rules never bind for ≤ 5 men. A one-ply retro proof with un-captures settles
unreachability. Forward closure from a few proof-game seeds, plus a few capture predecessors, settles reachability.
The whole 3-man space is 3.9 million positions.

## Choices made without the owner (logged)
- Pilot: π = 0.005 (≈ 2,850 positions), retries 6 seeds × 1 h, fixed before the run.
- Big run: seed 20261205, 900 × 10^6 draws, π = 0.0005 (stage 2 ≈ 1 day), retries 6 × 1 h, below-normal priority.
  RUN.md explains how to change n_chunks or π before starting.
- The runner was improved and the pilot restarted twice; restarts redo only the batches in flight, and the crash
  test shows restarts do not change outputs.
