Session 3. Read AGENTS.md, HANDOFF.md, LOG.md and CLAIMS.md first.
Same permissions as sessions/session-2.md: installs on D: only, nothing posted
or submitted anywhere, and only "Likely opportunities" in AGENTS.md may be
edited.

## Tasks
0. Loose ends (keep short): resolve the 5 unknowns in the 10k pilot, and
   re-run Tromp's golden-file tests natively, saving the logs.

1. Texel bugs (C9-C12): check texel's GitHub issues (open and closed), commit
   history and Österlund's docs to see whether the two wrong-rejection bugs
   are already known or fixed. If not, write a short reproducible report
   (FENs, the legal games, cause, measured impact) in experiments/ suitable
   for a GitHub issue. Do NOT submit it.

2. Hunt for constraints that shrink the candidate space. Don't collect clever
   rules for their own sake; the bishop/g7 rule removes <1% and barely
   matters. Work from data:
   (a) Take the illegal positions we have (10k pilot, Tromp's 77,693
       Legality.hs-surviving illegals, the ΔU illegals). Classify WHY each is
       illegal and rank the causes by how much of Tromp's rankable space they
       account for.
   (b) For the top causes, decide whether the constraint can be counted
       exactly (folded into a ranking/count like Tromp's), not just checked
       per position. Per-position-only rules don't shrink the space.
   (c) For each countable candidate, estimate: fraction of the space removed,
       new legal fraction, and how much narrower the CI gets per sample.
       Every rule must be proven sound and tested against Tromp's 2M legal
       corpus with zero false rejections.
   (d) If one is clearly worthwhile, prototype it: compute the new exact size
       of the reduced space and verify it independently.

3. Wider literature research: newer or independent work on counting legal
   positions, upper bounds, exact counts of restricted subsets (e.g. no
   promotions), and legality-checking / retrograde-analysis methods. Papers
   (arXiv, journals), Tromp's and Österlund's other writing, François
   Labelle's statistics, Gourion's and Steinerberger's papers, and serious
   forum threads (talkchess, chess.com) where the authors posted. Write
   notes/literature.md with sources and what each established. Then answer:
   what is the most promising realistic route to Level 2, and to a Level 3
   exact count of a well-defined subset?

4. Stop. Update HANDOFF, LOG and CLAIMS. Start the report with a plain-English
   summary of 5 lines or fewer, then details. In HANDOFF, propose session 4's
   tasks based on what you found.

Use subagents for reading and independent verification. Only you edit
HANDOFF/LOG/CLAIMS; a claim is "verified" only if a subagent that didn't
produce it re-checked it. If a step is blocked, document why and move on.
