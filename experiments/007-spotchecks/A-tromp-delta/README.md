# 007-A: independent spot-check of experiment 004 (Tromp EP slice ΔU)

Done 2026-12-03 by an independent verifier agent. I wrote my own code for every check. I read 004's
scripts only to learn file formats. For item 4, I re-ran a copy of `analyze_ep_bug.mjs` (the code
under review) that writes into this folder. I did not modify anything in experiments/001..006,
external/ or the top-level .md files.
Note: `experiments/004-tromp-ep-bug/README.md` and `issue-report.md` show mtime 21:47 and git
modifications. Someone else made those edits during this session. None of my processes write there,
and git showed 004 clean right after my re-run at 21:13.

Environment: python-chess 1.11.2 (`D:\tools\venv\Scripts\python.exe -I`), node v26
(`rerun_out/node_version.txt`), native `cpr.exe` (Tromp e7882b7, unmodified), `texelutil.exe`
(original, `-j 2`, PATH prefixed with `D:\tools\winlibs\mingw64\bin`), perl 5.42.3 (Git Bash).
All commands are run from this folder unless stated otherwise.

## Summary

| # | Check | Verdict | Key numbers |
|---|---|---|---|
| 1 | Replay texel proof games | PASS | 89/89 replay legally from the start, 4-field FEN matches, strictly legal EP exists; 0 SAN-token mismatches |
| 2 | m_full / m_cpr with native cpr | PASS (m_full native for 78/323 only) | 449 (FEN,k) items: 354 crash (`unplaceOpp`), 95 rank and round-trip exactly; 0 mismatches with 004 json; 10-ply position crashes |
| 3 | ΔN | PASS | native `cpr size` = 8726713169886222032347729969256422370854716254; ΔN = 1165366991986111843153458607660488537904296 |
| 4 | ΔU sampler + static rejections | PASS, with a caveat | re-run byte-identical; my own ΔN formula matches; marginals χ² p=0.32, 0.86; 300/300 rejections confirmed (7 only via the suspect texel verdict) |
| 5 | Estimator and bias | PASS | B_total = 8.1770e39 (SE 9.1987e38); corrected 2M = 4.822011e44 ± 2.749735e42; estimate.pl reproduces the published numbers (1 line of 95544 must be dropped) |
| 6 | texel reason counts | reported | 89 legal; 234 illegal = 232 "No possible last move, all moves rejected" + 2 "Other" |

## 1. Proof games (COMPUTED)
`python -I check1_proofgames.py ../../004-tromp-ep-bug/delta_10k_texel_out.txt item1_proofgames_result.json`
→ `item1_stdout.txt`: legal lines 89, pass 89, fail 0. Each check starts at `chess.Board()`, requires
every token to parse to a move in `legal_moves`, requires `fen(en_passant='legal')[:4]` to equal the
input, and requires `has_legal_en_passant()` plus at least one legal `is_en_passant` move. After
dropping `=` and `+#`, all tokens equal python-chess SAN.
I also replayed the 10-ply game separately (`tenply_python_chess.txt`): it reaches the stated FEN and `exd6` is legal.

## 2. Multiplicities (COMPUTED)
- `tromp_model.py` is my own re-implementation of Tromp's `fromPosition` counting and `urChoices`.
  I validated it against field 6 of 290,447 Tromp lines (Texel.out.94903, Texel.out.95544,
  sortedRnd100kFENs; 2,417 of them EP): 0 mismatches (`validate_model_stdout.txt`). Its batch sort key
  is nondecreasing along the 100k rank-sorted Tromp sample (`validate_sortkey_stdout.txt`).
- `item2_prepare.py` gives 323 survivors and 449 (FEN, k) items, where k ranges over [0, m_full), field 6 = m_full.
- Phase A, `item2_isolated.py item2_items.json crashpred 40 2 ...`: I ran one cpr process per item for
  the 354 items that my reading of Ranking.hs predicts cannot be represented. Natively, all 354 exit 1 with
  `Non-exhaustive patterns in function unplaceOpp`, in ≤ 6.8 s each.
- Phase B, `item2_batch.py rank ...` then `item2_batch.py unrank item2_batch1`: I ranked the other 95 items
  in one sorted batch (1485 s) and unranked them (1306 s). Result: 95/95 come back to the same position,
  with the same k, at 95 distinct ranks.
- `item2_final.py`: m_cpr (native) and m_full agree with `delta_10k_survivors.json` for all 323
  survivors, and for all 89 legal ones (57 have m_cpr=0, 32 have m_cpr>0). cpr itself reports m_full
  only for the 78 survivors with m_cpr>0, and those 78 match. For the 245 with m_cpr=0, including 57
  legal ones, cpr cannot report a multiplicity. There m_full comes from my model only.
- 10-ply position `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6 0 1`: `cpr rank` gives
  exit=1 with the `unplaceOpp` error (`tenply_rank_*.txt`). My model gives minOpp 7, m_full 1, and 0 cpr-representable choices.

## 3. ΔN (COMPUTED)
`cpr.exe size` → `item3_cpr_size_stdout.txt` (1581 s wall under load). N_HEAD − size equals
1165366991986111843153458607660488537904296 (`item3_result.txt`).
As an independent check, my own Python form of the CountChess formula (`exact_counts.py`) gives
N_full = 8727878536878208144190883427864082859392620550. With only the cpr-representable EP-file cases
it gives N_cpr equal to the native size, so ΔN is the same.

## 4. Sampler (COMPUTED / review)
- Re-run: `make_rerun_copy.py` creates `analyze_ep_bug_rerun.mjs` (`analyze_ep_bug_rerun.diff`). It
  only redirects paths and dumps every draw to `rerun_out/delta_10k_all_draws.json`. Running
  `node experiments/007-spotchecks/A-tromp-delta/analyze_ep_bug_rerun.mjs` from the project root takes 9 s.
  The survivors .json/.fen, `tromp_2m_audit.json` and stdout are byte-identical to 004's.
  The draws split into 9,677 rejected and 323 survivors.
- Review: the unranker is a mixed-radix decomposition with these parts:
  - side to move: the btm half is the mirror image of the wtm half, which matches CountChess's 2× convention;
  - the CountChess parameter block;
  - 14 EP placements;
  - the (w-file case, b-file case, s) combinations that include at least one pair not encoded by `epRCase`;
  - placement of opposing pairs on the other 6 files (`mopps`);
  - the free-pawn multinomial, castling, armies, and the piece multinomial.

  Each factor equals the corresponding factor in CountChess's ΔU term. Draws come from a SHA-256
  counter with rejection sampling to [0, ΔN). I found no defect, and it does look like a uniform
  one-to-one sampler of ΔU.

  Empirical checks (`exact_counts_stdout.txt`): the minOpp distribution of the draws against exact ΔU
  gives χ²=4.67, df 4, p=0.32. The castling-case distribution gives χ²=0.75, df 3, p=0.86. 5007 of 10000
  draws have White to move (z=0.14). Every draw has m_delta ≥ 1.

  Limitation: the sampled choice itself is not recorded, so I checked it only through m_delta ≥ 1.
- Spot-check: `check4_rejections.py sample rerun_out/delta_10k_all_draws.json 20261203 300 item4_spot`.
  The sample is 300 of the 9,677 rejected draws, chosen with seed 20261203 (Python `random.Random(seed).sample`
  on the draws sorted by idx).
  - 285 are confirmed by my python-chess tests (`item4_spot_crosstab.txt`): adjacent kings, side not to move
    in check, ≥3 checkers, or EP square with no strictly legal EP capture (DECISIONS D1).
  - The remaining 15, rejected for budget reasons, went to texelutil
    (`texelutil -j 2 proofgame -f -o item4_texel/out < item4_spot_fortexel.fen`). All 15 came back illegal:
    8 "Other" (no feasible kernel) and 7 "No possible last move, all moves rejected". Those 7 (6 opposing-pawn
    budget, 1 capture-promotion budget) depend on the verdict type that is under suspicion.
  - 0 rejected positions are unconfirmed.

## 5. Estimator (PROVEN algebra; ESTIMATED values)
Let X be uniform on U_cpr and Y = 1_legal·N/m_full. Then E[Y] = Σ_{P legal} m_cpr/m_full. Assuming every
legal P has m_full ≥ 1:

B = L − E[Y] = Σ_{P legal} (m_full−m_cpr)/m_full = B_omit (P with m_cpr = 0, each contributing 1) + B_mult.

If Z is uniform on ΔU, the number of z that give P is m_full−m_cpr. Therefore
E[ΔN·1_legal/m_full] = Σ_{P legal} (m_full−m_cpr)/m_full = B, so the estimator is unbiased. The same
argument applies to each part restricted to m_cpr=0 or m_cpr>0.

`item5_estimator.py` (exact fractions, n=10000, zeros counted, z=1.96) → `item5_estimator_stdout.txt`:

| Quantity | Estimate | SE |
|---|---|---|
| B_omit | 6.6426e39 | 8.7737e38 |
| B_mult | 1.5344e39 | 2.8005e38 |
| B_total | 8.1770e39 | 9.1987e38 |

| Sample | Corrected estimate | 95% CI |
|---|---|---|
| 1M#1 | 4.790900e44 ± 3.876982e42 | [4.752131e44, 4.829670e44] |
| 1M#2 | 4.853122e44 ± 3.900400e42 | [4.814118e44, 4.892126e44] |
| 2M | 4.822011e44 ± 2.749735e42 | [4.794514e44, 4.849508e44] |

These agree with 004. The only differences are in the last digit, because 004 used z=1.959964.

Tromp's `estimate.pl` (`item5_estimate_pl_*.txt`):
- 94903 gives 4.79082e44 ± 3.87698e42.
- Raw 95544 aborts with "no legality" at line 34063, a free-text continuation of a "manual," verdict.
  With only that line dropped (`awk '$7=="legal:"||$7=="illegal:"'`, sha256 in `item5_input_sha256.txt`),
  it gives 4.85304e44 ± 3.9004e42.
- The 2M combination gives 4.82193e44 ± 2.74973e42.

All three equal the published values.
Caveat: B̂ treats every texel and static "illegal" verdict as correct, so if any of them is wrong, B̂ is too low.

## 6. Reasons (COMPUTED, not resolved)
`item6_reason_counts.txt`: 89 legal and 234 illegal; the illegal ones are 232 "No possible last move, all moves rejected" and 2 "Other".
