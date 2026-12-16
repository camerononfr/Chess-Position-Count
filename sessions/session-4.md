Session 4. Read AGENTS.md, HANDOFF.md, LOG.md, CLAIMS.md and
sessions/session-3-report.md first. Same permissions as before: installs on D:
only, nothing posted or submitted, only "Likely opportunities" in AGENTS.md
may be edited.

I may be away: don't stop to ask questions. Make the reasonable choice, note
it in LOG.md, and keep going.

## Tasks
1. Fast generator + 1e7-draw pilot (main task).
   (a) Build a fast native candidate generator for Tromp's space with the
       cheap rules applied. Verify it against the Node port and Tromp's
       golden files: identical positions for the same ranks.
   (b) Run a 1e7-draw pilot with the patched texel. Report draws/sec,
       survivors, legal/illegal/unknown counts, estimate + CI, and how
       unknowns enter the CI (bounded honestly, never dropped).
   (c) From the pilot's real numbers, re-estimate time and CI for a ~9e8-draw
       run. Say plainly whether "3x narrower than Österlund" still holds up.
   (d) Prepare the big run to work WITHOUT you: a standalone script with
       fixed seeds, checkpoints every ~30 min, resumable after a crash or
       restart, started by one command. Write experiments/<n>/RUN.md for me.
       Don't start the big run yourself.

2. Bishop-colour bound (5.2776e45): try to prove the missing assumption
   (Tromp's opposing-pawn argument with true promotion counts). If proven,
   have an independent subagent check the proof before marking it PROVEN.
   If not, state exactly where it gets stuck and search harder for
   counterexamples.

3. Exact-count design only (no big runs): first check whether endgame
   tablebase statistics (Syzygy, Lomonosov, published position counts)
   already give exact counts for few-piece positions, and exactly how
   "reachable from the start" differs from tablebase legality (castling,
   en passant, capture/pawn consistency). Then propose the smallest exact
   count that would be genuinely new.

4. Stop. Update HANDOFF, LOG and CLAIMS. Start the report with a
   plain-English summary of 5 lines or fewer. Propose session 5 in HANDOFF.
   Commit your work.

Subagent and verifier rules as before: only you edit HANDOFF/LOG/CLAIMS; a
claim is "verified" only if a subagent that didn't produce it re-checked it.
