# Session 2b report (2026-12-03, Claude)

Session 2 (Gemini in Antigravity) was cut off before writing anything up. Session 2b rebuilt its state
from files, re-checked its main claims with independent subagents, and finished its six tasks.

## Plain-English summary
1. The two published counts of legal chess positions (about 4.82 × 10^44) still stand. Every known way they could be off turns out to be far smaller than their own error bars.
2. Tromp's counting program misses a sliver of legal en passant positions. This was already reported to him. We measured the effect: +0.0017%.
3. The program behind Österlund's count can wrongly discard a legal position in two rare situations, and we proved both with real games. In 2 million random tries it never happened, so the effect is at most 0.003%. A third suspected flaw turned out to be harmless in its main form.
4. Our own 10,000-position sample gives 4.85 × 10^44 ± 8%, consistent with both published counts. We are not yet more precise than they are; session 3 looks for rules that shrink the space to be searched.

## Status of the session-2 tasks (`sessions/session-2.md`)

| # | Task | Session 2 (Gemini) | Session 2b (Claude) | Evidence |
|---|---|---|---|---|
| 1 | Toolchains, builds, test suites | **Done** for installs and native builds. Tests **partly**: no texel test run recorded; the Tromp golden-file runs it claimed have no saved log. | Checked that every tool runs (no reinstall). Ran texelutiltest: 59/60 pass (the failure needs Unix `/tmp`). Native `countChess` and `cpr size` reproduce both totals. Install record (what, where, size, removal) written. | `HANDOFF.md` (Installs, Test suites); `experiments/008…/raw/texelutiltest.log` |
| 2 | Tromp discrepancy C6, a–f | **Done**, with factual errors: bounty "awarded" and #928 "declined" over-read the thread; `minOpp` 1..8 should be 1..7; "not a valid upper bound" too strong; SAN `Nce5` should be `Ne5`. | Re-verified by V-A, V-C and V-D, errors corrected, effect on Tromp's estimates measured (C7). The issue was already known upstream (#927/#928, PR #929); the draft issue report was **not** submitted. | `CLAIMS.md` C6, C7; `experiments/004…/README.md` (corrections appended); `007-spotchecks/A,D` |
| 3 | Finish the pilot; 10k if time | 79 unknowns **done** (50 legal / 950 illegal). 10k **not started** (`006` has one sampler script, never run, broken import). | 1k re-verified by V-B. 10k **done** (experiment 009, seed pre-declared in 006), verified by V-F. | C8, C13; `experiments/009-pilot-10k/` |
| 4 | Audit texel's three stage-1 caveats | **Partly**: two legal games that texel rejects. No root cause, frequency or bias; caveat 3 untested; the EP corpus audit tested 0 predecessors. | **Done**: root causes found in code and confirmed with a switchable patch (C9, C10); frequency 0 in about 2 million draws, so bias ≤ 1.65e40 (C11); caveat 3 proven harmless in the goal test, with its other use never triggered (C12). Verified by V-E and V-G. | `experiments/008-texel-false-rejections/` F1–F5; C9–C12 |
| 5 | Replay the five hypothesis games in python-chess | **Done** | Re-verified by V-D (all pass, final FENs match) | `experiments/003…`, `007-spotchecks/D…` |
| 6 | Update files, write report | **Not started** (cut off) | **Done**: HANDOFF rewritten, LOG entries for 2 and 2b, CLAIMS C6–C13, DECISIONS D3–D4, this report | this file |

## The three spot-checks requested
1. **Corrected Tromp estimate**: PASS (V-A). 2M sample corrected for the en passant omission:
   **4.822011e44, 95% CI [4.794514e44, 4.849508e44]** (ESTIMATED). Published: 4.82193e44. Bias
   B = 8.18e39 (+0.0017%, 0.3% of the CI half-width). V-A re-ran the sampler byte for byte, checked
   multiplicities with native `cpr.exe`, recomputed ΔN natively and redid the estimator algebra.
2. **89 python-chess-verified proof games** (the legal positions in the omitted slice): PASS. V-A
   replayed all 89 from the start position; every final position matches.
3. **Resolution of the 79 pilot unknowns**: PASS (V-B). Re-running texelutil gives byte-identical
   output; all 50 legal proofs replay; the 1k estimate 4.319723e44 is reproduced exactly; 97 ranks
   were checked against native `cpr.exe unrank` and 150/150 static rejections confirmed.

## texel stage-1 audit (experiment 008)
- **Does texelutil wrongly reject `r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq - 0 1`?**
  Yes. A 61-ply legal game reaches it (python-chess replays every move), and `texelutil proofgame -f`
  says `illegal: No possible last move, all moves rejected`. Cause: when texel rebuilds the position
  before the last move, it omits the en passant square (`proofgame.cpp:149,180`) (PROVEN, C9).
- **Second bug**: when several capturing last moves are possible, stage 1 assumes the first one
  generated, and that guess can be wrong (`proofgamefilter.cpp:279`). Legal 79-ply witness (PROVEN, C10).
- **How often**: stage 1 rejects none of Tromp's 112,754 proven-legal positions. With both bugs
  switched off, it releases none of the 77,670 positions texel rejected in Tromp's 2M sample, and
  none of our 263 other texel rejections (COMPUTED).
- **Bias on Österlund's 4.823692e44**: at most **1.65e40 at 95% confidence**, i.e. ≤ 0.0034% of the
  estimate and ≤ 4.3% of its error bar. Point estimate 0 (ESTIMATED, C11).
- **Third caveat (tied promotion counts, C12)**: a deliberately generous switch released 222 positions
  (worst case 0.19%, which would have mattered). Splitting it showed they come only from the goal test.
  There, an exact test releases none. The reason, proven from the code, is that at a goal every surplus
  pawn on a file must promote, which a tied file can never manage. So texel's shortcut there loses
  nothing. The other use (move generation) is not proven harmless, but switching it off releases
  nothing. With all fixes on together, texel still rejects every one of the 77,670 positions (and our
  531 other rejections). So the 1.65e40 bound covers it too. Independently verified (V-G), which also
  fixed one shortcut in my reasoning. Still untested: the same move-generation check also skips files
  whose pawns cannot match the goal at all.
- **Assumptions**: Tromp's `Legality.hs` and our `classifier.mjs` are sound; `CountChess.hs` covers
  every legal position; Österlund's undocumented build behaves like b1883f8. Every texel `illegal:`
  verdict for other reasons is still trusted, not independently proved.

## What else changed
- `AGENTS.md`: only "Likely opportunities" item 1, as session-2.md allowed. It now says sampling,
  not classification, limits the CI (99% of Österlund's variance is stage-1 sampling), and quotes the
  original wording inside. Logged in LOG.
- Patched texel lives only in `D:\tools\src\texel-patched` (switches off by default, D4);
  `external/` was not modified.
- Nothing was posted or sent anywhere.

## Open / not done
- Tromp's golden-file regression runs (`sortedRnd100/1k`) were not re-run.
- The 5 unknowns of the 10k pilot are unresolved (handled by partial identification).
- No estimate tighter than the published ones yet (Level 2 not reached); Level 3 not started.
- Session 3 tasks (set by the user): (a) a data-driven hunt for countable constraints that shrink
  the candidate space; (b) wider literature research. Details in `HANDOFF.md`.
