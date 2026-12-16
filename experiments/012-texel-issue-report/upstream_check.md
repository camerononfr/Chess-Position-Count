# Upstream check: are texel stage-1 caveats C9 and C10 known or fixed?

Session 2b follow-up, 2026-12-03 (Claude research subagent). Read-only: nothing was posted,
commented, starred or forked anywhere. Claims are labelled per AGENTS.md.

## Verdicts (short)

| Claim | Verdict | One-line reason |
|---|---|---|
| **C9** (EP predecessor not generated, `proofgame.cpp:149,180`) | **NOT-FOUND** | No issue, PR, commit message or doc mentions it. The docs describe the last-move analysis as if every predecessor position were generated. |
| **C10** (unforced irreversible last move assumed, `proofgamefilter.cpp:279`) | **NOT-FOUND as a soundness limitation.** The *mechanism* is documented, but only as a search heuristic. | The commit that added it (389fb67, 2022-01-20) and `proofgame.md:626-645` present the arbitrary pick as a way to help the A* search find a proof game. Neither says it is also used for stage-1 `illegal:` verdicts, or that a wrong pick can reject a legal position. |
| Upstream state | **texel master is still at b1883f8** | `compare/b1883f8...master` = `identical` (ahead 0, behind 0) on 2026-12-03 12:20 UTC. Repo `pushed_at` = 2026-09-26T08:39:05Z. No newer commits, so nothing changes either behaviour. |

All three rows are COMPUTED from the API responses saved in `raw/`; "not found" covers only the sources listed below.

## Method

GitHub REST API, unauthenticated `curl -s` (there is no `gh` on this machine). Queries ran
2026-12-03 between 12:20 and about 12:40 UTC (server `Date:` headers in `raw/*.headers`), using
about 45 of the 60-per-hour core quota and 6 search calls. All responses are saved byte for byte in
`raw/` (largest file 416 KB, so nothing is gzipped). Base `B = https://api.github.com/repos/peterosterlund2/texel`.

| Raw file | URL queried |
|---|---|
| `repo.json` | `B` |
| `issues_p1.json` | `B/issues?state=all&per_page=100&page=1` (8 items; no `Link` header, so one page holds everything) |
| `pulls_all.json` | `B/pulls?state=all&per_page=100` |
| `issue5.json`, `issue5_comments.json` | `B/issues/5`, `B/issues/5/comments?per_page=100` |
| `commits_master_p1.json` | `B/commits?sha=master&per_page=100` |
| `compare_b1883f8_master.json` | `B/compare/b1883f8ddf28802871a5ae0b1e930982bac40d37...master` |
| `branches.json`, `compare_master_regular.json`, `compare_master_neweval.json` | `B/branches?per_page=100`, `B/compare/master...regular`, `B/compare/master...neweval` |
| `forks.json` | `B/forks?per_page=100` |
| `commits_path_pg_dir.json` | `B/commits?sha=master&path=lib/texelutillib/pg&per_page=100` |
| `commits_path_{proofgame,proofgamefilter,proofkernel}.cpp.json` | `B/commits?sha=master&path=lib/texelutillib/pg/<file>&per_page=100` |
| `commits_path_lib_revmovegen.{cpp,hpp}.json` | `B/commits?sha=master&path=lib/texelutillib/revmovegen.<ext>&per_page=100` (`commits_path_revmovegen.*.json` are empty: the first try used the wrong `pg/` path, kept for the record) |
| `commits_prepath_lib_{proofgame,proofgamefilter,proofkernel}.cpp.json` | `B/commits?sha=bcb712e28f%5E&path=lib/texelutillib/<file>&per_page=100`. These files lived there before the move to `pg/` in bcb712e (2023-06-24). 70, 34 and 52 commits; one page each. |
| `commits_path_numlegal.md.json`, `commits_path_proofgame.md.json` | `B/commits?sha=master&path=doc/<file>&per_page=100` |
| `commit_<sha>.json` (17 files) | `B/commits/<sha>` for each commit discussed below |
| `proofgame.md_at_bfa470d.md` | `https://raw.githubusercontent.com/peterosterlund2/texel/bfa470d450/doc/proofgame.md` (the first version of the doc) |
| `search_commits_texel_{passant,irreversible,lastmove}.json` | `https://api.github.com/search/commits?q=repo:peterosterlund2/texel+<term>` |
| `search_issues_texelutil_proofgame.json` | `https://api.github.com/search/issues?q=texelutil+proofgame` (all of GitHub) |
| `search_issues_cpr_texel_bug.json`, `search_issues_cpr_enpassant.json`, `search_issues_tromp_cpr.json` | `search/issues?q=repo:tromp/ChessPositionRanking+texel+bug`, `...+"en passant"`, and `q=repo:tromp/ChessPositionRanking` (the first 100 of 927 items only) |

Also checked: `https://github.com/peterosterlund2/texel/wiki` (302 redirect to the repo, so there are no wiki pages) and `/discussions` (404; `has_discussions=false`).
Local docs read at b1883f8: `external/texel/doc/numlegal.md`, `doc/proofgame.md`, `doc/estimator.tex`.

## 1. Issues and pull requests (all of them)

The repo has 8 issue/PR numbers in total (#1–#8, no gaps). Only 1 is open. Every title and body was read, and for #5 (the only one about proof games) all comments too.

| # | Type | Title | State | Opened / closed | Relevance to C9/C10 |
|---|---|---|---|---|---|
| 1 | issue | option UCI_LimitStrength set to True make limiting the nps to 100000 | closed | 2021-07-09 / 2023-09-30 | none (engine UCI) |
| 2 | issue | Tuning | closed | 2022-10-26 / 2023-06-12 | none |
| 3 | issue | versioning | closed | 2023-06-11 / 2023-09-30 | none |
| 4 | issue | Displayed multi-pv in scid-vs-pc v4.23 | closed | 2023-09-17 / 2023-09-21 | none |
| 5 | issue | Exit proofgame after it finds a list of moves leading to a position | **open** | 2023-10-10 / — | Loosely related: a usage question about `texelutil proofgame`. The owner answered (2023-10-13, 2023-10-30) by pointing to `proofgame -f -o` and saying it is "optimized for random positions". Nothing on correctness, en passant or illegal verdicts. |
| 6 | PR | texelutil: Fix missing headerfile includes | closed, **not merged** | 2023-12-20 / 2023-12-20 | none (`<fstream>` include in `spsa.cpp`) |
| 7 | issue | Please add ARMv9.2, SVE2, Dot Product and Neon support | closed | 2024-04-04 / 2024-06-23 | none |
| 8 | issue | Build issue: undefined reference to `gNNDataSize' | closed | 2025-04-19 / 2025-05-04 | none (linker) |

A GitHub-wide issue search for `texelutil proofgame` finds only #5, #8 and Tromp's CPR #794 (a 2021
per-position thread). Tromp's repo returns 0 issues for `texel bug`. Its three `en passant` issues
(#927, #928 and PR #929, opened 2026-08-11/12, all open) are about Tromp's ranking and multiplicity
code, not texel. They are relevant to our C6, not to C9/C10.

## 2. Commit history

### Is there anything newer than b1883f8? No.
- `compare/b1883f8...master`: `"status": "identical"`, ahead_by 0, behind_by 0. `branches.json`: master HEAD = `b1883f8ddf28802871a5ae0b1e930982bac40d37`.
- The other branches (`regular`, `neweval`, `merged/*`, `old/simplify`) are years old. `regular` and `neweval` were compared against master and change no `pg/` or `revmovegen` file.
- The newest push among the 5 forks is 2026-07-21 (`Arzam18/texel`), before b1883f8.
- So **no upstream commit could change either behaviour**. The local clone is current.

### All commits that touched `lib/texelutillib/pg/` (post-move, newest first)
| SHA | Date (author) | Message | Touches flags? |
|---|---|---|---|
| 89dc7dae8f | 2026-09-01 | Limit number of proof kernel nodes in proofgame filter mode | No. Diff read: it adds a `maxNodes` cap to `findProofKernel`, makes stage 1 throw "aborted" on ABORT, and makes `knownIllegal` treat ABORT as not illegal. It does not touch `genMoves(..., false)` or `useNonForcedIrreversible`. |
| 0c13851f54 | 2026-08-29 | Cache ProofKernel::PawnColumn initialization calculations | no (proofkernel only) |
| 4dd128004b | 2026-07-16 | Simplify code | no (filter, cosmetic per title; not diffed) |
| af91cd2257 | 2026-05-24 | Code cleanup | not diffed |
| 9018a68fc9, 4297f3f377 | 2025-05-24 | Remove custom make_unique; Simplify string comparisons | not diffed |
| 06337bed7a | 2024-01-06 | Code cleanup | not diffed |
| 556b461b2a, 06181beabb, e4c7cb98cc, 4bcc5e7d84 | 2023-11 | BitUtil / Square refactors | not diffed |
| 298f365236, b4e2e3a75e | 2023-07/08 | torchutil; Assignment namespace | not diffed |
| bcb712e28f | 2023-06-24 | Move proofgame classes to texelutillib/pg/ | rename only (`commit_bcb712e.json`) |

The behaviour in question is present at b1883f8 (we read it in the source), so refactors between
2022 and 2026 did not remove it. Whether any of them changed it in between was not checked commit by commit.
`revmovegen.cpp/.hpp` (in `lib/texelutillib/`, not `pg/`) have only 4 and 2 commits: creation (e61f96a) plus 2023-11 refactors.
`doc/numlegal.md` has exactly 1 commit (b1883f8). `doc/proofgame.md` has 12 (2022-04-02 … b1883f8). b1883f8 adds only 3 lines to proofgame.md, a pointer to numlegal.md (diff read).

### Where the two behaviours came from (diffs read)
| SHA | Date | Message (paraphrased unless quoted) | What it did |
|---|---|---|---|
| e61f96a91e | 2021-10-03 (committed 10-10) | "Create a reverse move generator" | Adds `RevMoveGen::genMoves(pos, moves, includeAllEpSquares)`. The flag exists from day one; with `false` a predecessor gets an EP square only when the move itself is an EP capture (`getEpMask`). |
| 8cb2203f3a | 2021-10-11 | Generic handling of final forced moves | First `ProofGame` call `RevMoveGen::genMoves(goalPos, unMoves, false)` (today's line 149). It replaced a special case for an EP square in the *goal* position. |
| 0df67d5121 | 2021-11-14 | Better handling of forced last move | Captures are rejected via proof kernels, and a position is illegal if all are rejected. |
| 3fe286f87e | 2021-12-21 | Better detection of positions with no possible last move | Adds the second call `genMoves(tmpPos, unMoves2, false)` (today's line 180) and the message "No possible last move, all moves rejected". |
| 914739eeea | 2022-01-17 | Improve rejection of possible last moves | Adds the recursive `ProofGame` search (maxNodes 2) that rejects a capture predecessor. This is the "rejected by recursive proof game search" path in the C9 witness log. |
| f96a70c3af | 2022-01-24 | Better handling of forced last moves | Adds `quietsInCheck` and the `knownIllegal` lambda. The message lists 5 positions from the 1M sample that were newly classified illegal. |
| **389fb67a26** | **2022-01-20** | "In proof game search, handle positions where last move is a capture" | **Introduces the C10 behaviour** as `useNonForcedCapture`. The message says it will assume the first valid capture found is the last move, and justifies this as needed for the proof game search to succeed. The **same commit** changes stage 1 (`computeExtProofKernel`) to pass `true`. Nothing in the message mentions illegal verdicts. |
| **d7ac766ea0** | **2022-01-27** | "In proof game search, better handling of irreversible last move" | Renames it to `useNonForcedIrreversible` and extends it to pawn moves when the position has 25 or more men. The message only says pawn moves are now treated like captures. |
| 2b36c2e8df | 2022-01-28 | Fix use of incorrect goal position in proof game filtering | Uses the position before forced last moves for the PATH stage. Unrelated to soundness. |

Commit searches in the texel repo for `passant` (10 hits), `irreversible` (1) and `"last move"` (13)
found no commit that fixes, reverts or discusses either behaviour. The `passant` hits are
6348ca4 / f61b832 (2021-11, an EP square in the *goal* FEN), cc60397 (2022-03, EP in `rndfen`
generation) and older engine commits.

**Related precedent (different bug, KNOWN-AND-FIXED):** 265c55f51e (2026-08-25), "texelutil: Fix
random position sampling bug". `rndfen` (`posgen.cpp`) wrongly rejected some legal positions, which
made `rndfen`-based estimates about 1% too low; the message gives a legal example. This shows
Österlund watches for false rejections in the sampler. That fix is in `posgen.cpp`, not in stage 1,
and does not touch C9/C10.

Also, from texel's own tests: `ProofGameTest::testEnPassant` (`test/texelutil/proofgameTest.cpp:994-1024`)
covers only an EP square in the **goal** FEN. No test builds a predecessor that needs an EP square.
`RevMoveGenTest` (`revmovegenTest.cpp:435-447`) tests `includeAllEpSquares` both ways on
`RevMoveGen` itself, but nothing tests the `false` calls inside `ProofGame` (COMPUTED by reading the local tests).

## 3. What Österlund's documentation says

**`doc/numlegal.md`** (b1883f8):
- `:46-61`: stage 1 is described as an automatic analysis that finds the potentially legal positions, and line 60 says everything except the 6,030,640 candidates was illegal. The `illegal:` verdicts are stated as fact. There is no caveat and no build/commit is given.
- `:147-151`: unbiasedness rests on `S_sample` having the same legal positions as `S_n1_candidates`, i.e. on stage 1 never rejecting a legal position. This is stated, not argued or checked.
- `:169-170`: `S_candidates` is defined as the positions that the first automatic analysis calls potentially legal.
- No mention of en passant predecessors, last-move assumptions, stage-1 soundness, or any check of stage-1 rejections. Only stage 2 is checked (17 manual illegality proofs, `:84-106`).

**`doc/estimator.tex`**:
- `:50-53`: `N_candidates` is defined from "the first automatic analysis" and asserted to be greater than `N_legal`.
- `:65-71`: `q = N_legal / N_candidates`, described as the fraction of candidates that are legal. These two readings agree only if every legal position is a candidate. The proof of unbiasedness (`:118-120`) uses this implicitly. It is never stated as an assumption, and nothing says it was checked.

**`doc/proofgame.md`**:
- `:416-420` ("Analyzing possible last moves"): the reverse move generator lists candidate predecessor positions, and if all can be proven illegal the position is illegal. `:972-975` (`revmoves`) promises that every legal predecessor move is in the list. That command calls `genMoves(..., true)` (`app/texelutil/texelutil.cpp:813`). The doc never says that `ProofGame`'s last-move analysis calls it with `false` and so drops EP predecessors. **So C9 is not documented. The doc's description is exactly the completeness property that C9 breaks.**
- `:626-645` ("Improving the success rate", under "Constructing a proof game › A* search"): when more than one irreversible last move is possible, the algorithm "picks one of the moves arbitrarily" (`:633-634`). This is presented as one of several methods to improve the A* search's reliability; the Bxg3+ example is about stopping the heuristic from moving the bishop too early. The section is unchanged since the first version of the doc (`raw/proofgame.md_at_bfa470d.md:607-614`, 2022-04-02). **It does not say that stage 1 (`-f` without `-o`) uses the same assumption before issuing `illegal:` verdicts, or that a wrong pick can turn a legal position into `illegal: No proof kernel`.** For proof-game search a wrong pick only costs time (`unknown`). In stage 1 it can give a false `illegal`, and that is not discussed anywhere.
- `:121-125` lists last-move analysis as one of the three illegality methods, and `:756-776` ("Difficult cases") talks only about positions the program cannot solve. Neither raises the possibility of a wrong `illegal`.

## 4. Web (quick, read-only)

Österlund's posts in the talkchess threads were read through a fetch tool (summaries only):
- "On the number of chess positions": `https://talkchess.com/viewtopic.php?p=923949` (his 2022-04-03 post on scaling up; numlegal.md ref [3]) and `https://talkchess.com/viewtopic.php?p=924987` (page 5 of that thread). His posts there cover cost estimates, the meaning of "illegal" (unreachable), and a link to proofgame.md. Nothing on stage-1 soundness, EP predecessors or assumed last moves.
- "The number of legal chess positions is ~ 4.8 * 10^44" (`https://talkchess.com/forum/viewtopic.php?t=84719`, Jan 2025): all 4 pages (36 posts) were checked. Österlund's posts (2025-01-12, 01-13, 01-20) are about representation, pointers to the docs, and a checkmate-share estimate. Nothing relevant.
- Not found or not accessed: no forum thread announcing numlegal.md (Sept 2026) turned up in two web searches. The chess.com "On the number of chess positions" thread was not read. Tromp's CPR issue tracker (927 items) was covered only by the targeted searches above, not read item by item.

## 5. Notes for the lead

- **Which build Österlund used:** stage 2 must have used a build at or after ac79de5 (2026-09-01 17:47 UTC), because that commit adds `texelutil sample`, which numlegal.md `:80` uses. Stage 1 could have used an earlier build (INFERENCE). Every build since 2022-01-27 has both C9 and C10 (C9 since 2021-10-11). 89dc7da (2026-09-01 20:10 UTC, stage-1 node cap) is the only `pg/` change in the window and does not touch either flag. So the version caveat in 008 README stands and can be narrowed: any build he could plausibly have used behaves the same for C9/C10 (CONJECTURED for 89dc7da's ABORT path, which only makes stage 1 *less* eager to reject).
- f96a70c's message lists 5 positions from Tromp's 1M sample that became `illegal` through last-move analysis. They would make a cheap extra spot check with the `TEXEL_PATCH_EP`/`_NFI` binary (not run here).
- No upstream report exists, so a report to Österlund would be new information (this subagent did not contact anyone).
