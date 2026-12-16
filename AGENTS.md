\# Chess Position Count: project brief



\## Goal

Count the chess positions reachable by legal play from the standard starting position.

\- Level 1: reproduce the existing estimate and fully understand its method.

\- Level 2: produce a tighter estimate that holds up to independent checking.

\- Level 3: an exact count, of the whole space or of a well-defined subset (e.g. no promotions).



\## Definition

A position = piece placement + side to move + castling rights + en passant right

(FEN without move counters), matching Tromp and Österlund. Determine exactly how they

treat en passant and castling rights and record it in DECISIONS.md. A position counts

only if some legal game from the start reaches it; a plausible-looking board is not enough.



\## Benchmarks (verify against the sources; don't trust these copies)

\- Österlund, texel/doc/numlegal.md: ≈ 4.823692e44, 95% CI \[4.819822e44, 4.827561e44].

\- Tromp, ChessPositionRanking: rankable space of

&#x20; 8726713169886222032347729969256422370854716254 (≈ 8.73e45), an upper bound.



\## Integrity rules

\- Label every claim: PROVEN / COMPUTED / ESTIMATED / CONJECTURED.

\- Never report a computation you didn't run here, or a source you didn't read.

\- Sampling never yields an exact count. An upper bound is not an estimate.

\- A proposed legality rule needs: a precise statement, a proof or a computational test

&#x20; against a trusted checker, a counterexample search, and a status in CLAIMS.md.

\- Only pursue a constraint if you can say what it changes: a count, a bound, or

&#x20; classification speed. Interesting-but-useless observations go in a short appendix.

\- If something is beyond our compute or knowledge, say so and propose a smaller version.

\- Never report a test, run or check as done unless its output is saved under experiments/. No saved log = not done.



\## Files

\- HANDOFF.md: current state + the single next task. Read first, update last, every session.

\- LOG.md: dated, append-only. Never rewrite old entries; add corrections.

\- CLAIMS.md: one entry per claim: statement, status, evidence, counterexamples.

\- DECISIONS.md: definitions and conventions we've fixed, with reasons.

\- experiments/NNN-name/: code, exact commands, seeds, environment, raw output, README.

\- Don't edit this file without asking me.



\## Likely opportunities (challenge these if research says otherwise)

1\. Sampling, not classification, limits the CI (revised in session 2b with the permission in

&#x20;  sessions/session-2.md). In Österlund's estimate 99% of the variance comes from the 2.7e15 raw

&#x20;  draws (a/(a+b) = 0.98985 in numlegal.md) and 1% from classifying the 1e5 candidates, so faster

&#x20;  illegality proofs barely help. A tighter CI needs more raw draws or a sampler whose draws are

&#x20;  more often legal (Tromp's space: ~5.5% legal; Österlund's: ~2e-9), plus a sound cheap filter

&#x20;  (texel stage-1 bias bounded in CLAIMS.md C11). Original item: "Classification bottleneck ...

&#x20;  Automating illegality proofs → larger samples → tighter CI."

&#x20;  Session 3: in Tromp's space ~1e8 draws match Österlund's CI; each draw costs the sampler

&#x20;  (2-6 ms in our unranker) plus texel stage 1 on the 8% that pass cheap rules (~1.7 ms), so a

&#x20;  fast exact sampler is the lever; counting rules exactly changes this little (CLAIMS.md C17).

&#x20;  Session 4: the native sampler costs 9 µs per draw (C18); in the 1e7 pilot the sampling error is as

&#x20;  predicted, but ~0.8% of the stage-2 sample stays unresolved by texel, which sets the honest interval

&#x20;  (~0.9%), so resolving those unknowns, not more draws, is now the lever (C21, C22).

&#x20;  Session 5: 23 of the 24 pilot unknowns were an artifact of setting TEXEL_PATCH_NFI=1 during Stage 2

&#x20;  (leaving 0 captures for capture-only last moves); running Stage 2 from bare FENs without NFI solves all 23

&#x20;  automatically and the last (#13) is proven illegal, cutting the unresolved rate 24× to 0.035% (C23).

2\. Exact counts of restricted subsets via decomposition by material and pawn structure.

&#x20;  Session 3: the only exact reachable counts found stop at 11 plies (notes/literature.md); a first

&#x20;  target is all legal positions with at most 4-5 men.

&#x20;  Session 4: no published exact count of reachable positions exists for any k >= 3 men (C20); the

&#x20;  smallest new one is the 3-man count, at most 3,888,594 (design in experiments/020).

&#x20;  Session 5: exact 3-man count D1(3) = 3,888,250 is now computed, certified and verified (3,895,474 for

&#x20;  <= 3 men; 344 newly found unreachables incl. 12 two-ply KBK); next exact target is D1(4) (C24).

3\. Tighter rigorous upper bounds by shrinking the candidate space.

&#x20;  Session 3: bishop square colours give 5.2776e45 (C16, 40% below Tromp); the biggest cause,

&#x20;  side not to move in check (74% of the space), is not countable with known methods (C15).

&#x20;  Session 4: Tromp's opposing-pawn lemma is proved with true promotion counts (C19), so 5.2776e45 is

&#x20;  now a proven upper bound.

&#x20;  Session 5: C19 independently audited and counterexample-searched from scratch (verdict SOUND); now

&#x20;  cross-model verified (experiments/021-c19-independent-review).

