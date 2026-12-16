# Session 3 report (2026-12-03/04, Claude)

Brief: `sessions/session-3.md` (the user's message; permissions as in `sessions/session-2.md`).

## Plain-English summary
1. Shrinking the pile of candidate positions turns out not to be the way to a better estimate. Most bad candidates are thrown out in microseconds anyway. What costs time is generating candidates and checking the survivors, so a faster generator is worth more than any clever rule.
2. With a fast generator, this PC could probably beat the best published precision about threefold in a couple of days. That is the plan we propose for session 4.
3. Counting bishops by square colour gives a new, documented upper bound of 5.28 × 10^45 positions, 40% below Tromp's.
4. The two bugs we found in Österlund's checker are not known upstream. A ready-to-file report is written but not sent. Tromp's test files all reproduce on our build.
5. The literature has no exact count of any large set of reachable positions. A realistic first exact count is "all legal positions with at most 4-5 pieces".

## Status of the session-3 tasks

| # | Task | Result | Evidence |
|---|---|---|---|
| 0 | Loose ends | 4 of the 5 pilot unknowns proved legal (proofs replayed); 1 still unknown. Pilot: 4.888414e44, CI [4.497266e44, 5.279562e44]. Tromp's golden files: every rank/unrank/legality file identical on our native build; only `randomRs` differs (random-1.3.1 vs 1.1, as Tromp warns). | `experiments/010-loose-ends/`, C13, C14 |
| 1 | texel bugs | Not known or fixed upstream (8 issues, none related; master = b1883f8). Draft issue with FENs, games, causes, measured impact. **Not submitted.** | `experiments/012-texel-issue-report/`, C9, C10 |
| 2a | Why illegal | 1M uniform draws, every rule independently: side not to move in check 73.9% of the space, bishop-colour budgets 39.3%, triple check 12.3%, adjacent kings 10.3%, 1-ply retro 5.9%, pawn-file budget 3.3%. 8.26% survives all rules (5.60% legal, 2.66% "hard illegal"). 0 false rejections. | `experiments/013-illegality-causes/`, C15 |
| 2b | Countable? | Bishop colours: yes (done). Adjacent kings: yes in principle, intrusive. Check on the side not to move: not with known methods. The rest: per-position only. | 013 README |
| 2c | Worth it? | For the estimate, little: exact exclusion changes the variance per raw draw by ≤ 17% (check rule) or 4% (bishops); CPU saving depends on sampler speed (5-33% for bishops). The sampler, not the space, is the lever. | C17 |
| 2d | Prototype | Exact count of Tromp's space with bishop colours: 5277601197936340248908216947114238374379880006 ≈ 5.2776e45 (CountChess e.p. tables), 5276902434815015936517158933313844442639267630 (cpr tables); reproduces Tromp's two totals exactly with the refinement off; Monte Carlo check agrees. | `experiments/015-bishop-colour-count/`, C16 |
| 3 | Literature | `notes/literature.md` (+ two detailed drafts). Answers below. | |
| 4 | Files | HANDOFF, LOG, CLAIMS updated; this report. | |

## Details

### 0. Loose ends (experiment 010)
- **Pilot unknowns.** texel had found a proof kernel for all 5 but its search ended "No solution exists". Re-running
  with `-retry -rndkernel` and 12 random seeds proved 4 legal (150-190-ply games, all replayed in python-chess).
  The fifth, `1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`, fails every time; a single-position
  search with texel's non-admissible heuristic also failed (4M-node limit). Updated pilot (ESTIMATED): 573 legal / 9,426
  illegal / 1 unknown, **4.888414e44, 95% CI [4.497266e44, 5.279562e44]**.
- **Golden files.** Native `cpr` and `legal` reproduce every golden unrank, rank and legality file (100, 1k, 10k,
  100k) and the 100k and 1M legal round trips byte for byte. `randomRs` differs: we link random-1.3.1, Tromp used 1.1
  (his README warns about exactly this). Batched `cpr` runs cost 10-25 minutes each, nearly all start-up.

### 1. texel bugs (experiment 012)
A research subagent read all 8 texel issues, all PRs, the commit history of the proof-game code and Österlund's
docs through the GitHub API. Neither bug is reported or fixed; texel master is still b1883f8. The arbitrary choice
behind C10 is documented, but only as a search heuristic; `numlegal.md` assumes stage-1 rejections are correct.
`issue-report.md` is ready for the owner to review: two FENs, the two legal games, causes with file:line, a
one-command reproduction, and the measured impact (0 of 112,754 legal positions rejected; ≤ 1.65e40 bias at 95%).
**Not submitted.**

### 2. Constraint hunt (experiments 013-015)
**(a) Data.** Instead of the 77,693 Legality-survivors (biased towards hard cases), the main data set is Tromp's
*uniform* 1M sample, whose every draw has a final status (Legality.hs, then texel). Shares of draws = shares of
the space. Each rule was evaluated on its own (multi-label):

| cause | share of Tromp's space |
|---|---|
| side not to move in check | 73.9% (57.3% "local": pawn, knight or adjacent checker) |
| bishop-colour promotion budgets | 39.3% |
| triple check on the side to move | 12.3% |
| adjacent kings | 10.3% |
| no possible last move (1-ply) | 5.9% |
| pawn-file capture budget | 3.3% |
| hard illegal (texel only) | 2.7% (2.1% "No proof kernel") |
| legal | 5.6% |

No rule fires on any of the 56,011 legal positions (and the rules had already passed Tromp's 112,754).

**(b) Countable?** Bishop colours: yes, they only need the number of light squares the pawns use. Adjacent kings:
yes in principle, but every stage of Tromp's count changes (he judged it not worth it for 10%). Check on the side
not to move: not with known methods, because attacks depend on blockers and pawns are counted file by file. The
other rules are per-position only.

**(c) Worth it?** For the estimate, hardly. A sound cheap rule never needs to be counted to be *used*: it just
discards draws. Counting it exactly only changes the variance per raw draw by (1−f)·Var(w|S')/Var(w), which is
0.96 for bishop colours and 0.83 for the check rule. The CPU picture depends on the sampler: per draw, our
unranker costs 2-6 ms and texel stage 1 on the 8% survivors ~1.7 ms. With today's unranker a bishop-colour space
saves 25-33% CPU; with a microsecond sampler only 5%. The microsecond sampler itself saves 2.2-4.6× — the real
lever. Matching Österlund's CI needs ~1.0e8 draws; a CI three times narrower needs ~9.2e8 (C17).

**(d) Prototype.** For the upper bound (AGENTS.md opportunity 3) the bishop-colour count is worthwhile and was
built: an exact re-implementation of Tromp's count with square colours tracked. With Tromp's rule it reproduces
both of his totals digit for digit; with colours it gives **5277601197936340248908216947114238374379880006**
(CountChess e.p. tables; 5276902434815015936517158933313844442639267630 with cpr's), 60.47% of Tromp's. A Monte
Carlo estimate from the 1M sample, computed by a different code path, gives 5.2697e45 [5.2613e45, 5.2780e45] and
contains it. No legal position among 113,466 is excluded. The bound is proven conditional on Tromp's
opposing-pawn lemma holding with the true promotion counts (a slightly stronger form than his own bound needs;
not proved, 0 counterexamples in 113,466 proof games). Tromp's web page lists 7.729e45 (below his
ranking's 8.73e45) but calls it insufficiently documented; ours is lower still and fully reproducible.

### 3. Literature (`notes/literature.md`)
- No estimate newer than Österlund's (2026); Tromp's 2022 estimate and our C7 correction agree with it.
- Bounds: Chinchalkar 1.78e46 (1996), Tromp 4.52e46 and 7.73e45 (web page), 8.73e45 (ranking), now 5.28e45 (ours).
  Without promotion: Steinerberger ~1.5e40, Tromp 2.89e39, Gourion 3.74e37 diagrams (77× below Tromp; pawn
  structure dominates there).
- Exact counts of reachable positions exist only by ply (Labelle/OEIS, to 11 plies). Tablebase counts (Kryukov) are
  static legality, not reachability.
- texel is the only published tool that proves random positions illegal; composer tools (Euclide, Natch, Popeye,
  Jacobi) need a move budget.
- **Level 2 route:** two-stage estimator in Tromp's space with a fast exact sampler, our static rules, texel stage 1
  with C9/C10 fixed, and a stage-2 subsample of full proofs. ~9e8 draws ≈ 1.5-2 days on this PC for a CI ~3× narrower
  than Österlund's, from an independent space and filter (ESTIMATED).
- **Level 3 route:** all legal positions with ≤ 3, 4, then 5 men, counted exactly with full reachability: static and
  1-ply retro rules for illegality, forward closure from texel-proven seeds for legality (CONJECTURED feasible).

### Verification
Independent verifier V-H (`experiments/007-spotchecks/H-session3/`) passed every item: its own exact recount of the
bishop-colour space (different decomposition, Black to move computed directly) matches all four totals and every
case; its own Monte Carlo on 1M fresh ranks agrees; it re-derived the cause shares row by row with python-chess,
replayed the new proofs and recomputed the pilot estimate. Its corrections are applied: C16 is conditional on
Tromp's lemma in true-count form; the cpr-table refined total is not a bound (64 legal positions fall outside it);
"in check" means by a piece other than the king. T1's upstream check was spot-checked by the
lead; three literature facts were re-fetched by L3.

### Open / not done
- One pilot unknown (texel fails with 12 seeds and with `-na`); stage-1 cost measured only under load.
- No sampler for the bishop-colour space (count only).
- Nothing was posted or submitted anywhere; nothing was installed.
