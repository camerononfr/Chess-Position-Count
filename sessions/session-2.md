Session 2. Read AGENTS.md, HANDOFF.md and LOG.md first.

## Permissions
- You may install whatever tools you need (C++ compiler, CMake, GHC/Cabal,
  Python + python-chess, etc.). Install them on D:, e.g. under D:\tools\.
  Small things on C: are fine as long as the total added to C: stays under
  about 500 MB.
- Prefer portable or per-user installs. Don't change system-wide settings
  beyond PATH entries for this project.
- Record every install (what, where, size, how to remove) in HANDOFF.md.
- You may edit the "Likely opportunities" section of AGENTS.md to reflect the
  stage-1 variance finding. Log the change. Don't edit the rest of AGENTS.md.
- Don't contact anyone or post anything externally (no GitHub issues, etc.).

## Tasks
1. Toolchains: install them, then build texel (texelutil + texelutiltest) and
   Tromp's ChessPositionRanking natively. Run both test suites. Never modify
   files under external/; copy anything you need to change.

2. Tromp discrepancy (claim C6). Top priority after task 1.
   (a) Known or intended? Check git history, commit messages, README/docs and
       ALL existing GitHub issues (open and closed) before calling it a bug.
   (b) Confirm natively: reproduce both counts and the unrankable/wrong-
       multiplicity cases with the real Haskell build.
   (c) The 10-ply counterexample: give full SAN and final FEN, replay it in
       python-chess (independent of our code), confirm every move is legal
       and the en passant capture is actually available, show exactly why cpr
       can't represent it, and derive the correct multiplicity by hand.
   (d) Scope: characterise every affected en passant configuration
       mathematically. Is it only these cases, or exhaustive beyond the 16
       seen in the sample? Do Ranking.hs and CountChess.hs differ in any
       other way?
   (e) Impact: how does this affect Tromp's 1M/2M estimates? Build a
       corrected estimator that accounts for omitted positions and wrong
       multiplicities (not just rescaling by the ratio of the two counts),
       and recompute estimate + CI. Is 8726713...254 still a valid upper
       bound on legal positions, or is 8727878...550 the correct one?
       Österlund's 4.823692e44 uses a separate sampler; state whether it is
       affected at all.
   (f) The README offers bounties: $256 for a legal but unrankable position,
       $128 for a wrong multiplicity. Assess whether our finding meets either
       condition. Write a short, reproducible report in
       experiments/ suitable for a GitHub issue. Do NOT submit it.
   Label everything PROVEN / COMPUTED / ESTIMATED, and don't claim any
   published estimate is wrong unless it's demonstrated.

3. Finish the pilot: run texelutil proofgame on the 79 unknown positions and
   produce our first complete legal/illegal estimate with CI. If time allows,
   scale to 10,000 positions.

4. Audit the three stage-1 soundness caveats you found in texel
   (proofgamefilter.cpp:279, proofkernel.cpp:737, proofgame.cpp:149,180).
   Could any of them wrongly discard legal positions? If so, estimate how much
   it could bias the 4.823692e44 result.

5. Replay all five hypothesis proof games from session 1 in python-chess.
   Record full SAN and final FENs, and confirm each final position (especially
   the white-bishop-on-h8 game) is what CLAIMS.md says it is.

6. Stop. Update HANDOFF.md, LOG.md and CLAIMS.md. Start your report with a
   plain-English summary of 5 lines or fewer that a non-mathematician can
   follow, then the details. In HANDOFF.md, set session 3's tasks as:
   (a) a data-driven hunt for countable constraints that shrink the candidate
   space, and (b) wider literature research.

Use subagents for reading and independent verification as before. Same rules:
only you edit HANDOFF/LOG/CLAIMS; a claim is "verified" only if a subagent that
didn't produce it re-checked it. If a step is blocked, document why and move on.
