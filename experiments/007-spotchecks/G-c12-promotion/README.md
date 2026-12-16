# V-G: independent check of claim C12 (texel's `nProm = -1` for tied pawn files)

Verifier: V-G (subagent, session 2b, 2026-12-03). I did not produce the claim. Nothing outside this
directory was edited; `external/` is untouched (`git status` clean at b1883f8).

## Verdicts

| Item | Verdict | Short reason |
|---|---|---|
| A. Argument 1(a) and 1(b), read against the original code | **PASS** (two small gaps in the write-up, neither breaks it) | Every step checks out. Gaps: dead-bishop captures in `initSearch1` skip the `remainingCaptures` check, and the root is covered only because `findProofKernel` calls `goalPossible()` first |
| B. Own enumeration of `computeGoalData` | **PASS** | 260,100 entries; 192 tied (48 per mask); 0 both tied and complete |
| C. Patch review (`texel_session2b_v3.patch`) | **PASS** | `isGoalExact2` equals `isGoal` except at tied files; the counters measure what they claim (they count goal tests, not distinct leaves) |
| D(i) original vs patched with no switch, my own 300 lines | **PASS** | Outputs byte-identical; logs identical apart from timing and thread order |
| D(ii) EXACT+STATS on prom222 | **PASS** | `tiedLeaves=458192 maxAccept=45089 exactAccept=0`; 222/222 `illegal:`; output byte-identical to the session's |
| D(iii) GOAL-only and GEN-only on prom222 | **PASS** | GOAL-only: 222/222 released (`unknown:`). GEN-only: 222/222 `illegal:`. Both byte-identical to the session's files |
| E. Counterexample to part 1 | **None found, and none can exist under the leaf invariant** | Exhaustive per-file check plus 200,000 random synthetic leaves gave 0. The negative control (one capture left) does produce cases |
| Extra: GEN-only on all 77,693 of Tromp's texel-illegal positions | **0 released** | Settles claim 2's "0 of all 77,670" directly, without the monotonicity assumption, which I found is **not** guaranteed by the code |

Labels: part 1 (goal-test site harmless) is **PROVEN** (code reading, checked by exhaustive
enumeration: COMPUTED). Part 2 (move-generation site) is **COMPUTED** on Tromp's 77,693 + 234 ΔU +
29 pilot texel-illegal positions, and is **not proven** in general. Part 3 is **PROVEN** (code
reading of the patch) and **COMPUTED** (550 distinct positions: the session's 300 plus my 300, 50 shared).

## A. Code reading (original `external/texel/lib/texelutillib/pg/proofkernel.{cpp,hpp}`)

Encoding (`.hpp:529-553`): `data` is a U8. `nPawns = lastBit(data)` is the index of the sentinel bit.
Bit i (i < nPawns) is the colour of the i-th pawn, with 1 = black. Index 0 is the lowest rank
(`posToState`, `.cpp:135-144`). `nPawnConfigs = 256`, and `data` and `goalData` both run over 1..255,
so the table has 4 x 255 x 255 = 260,100 entries.

1. **`remainingCaptures[c] >= 0`.** Every generator tests `remainingCaptures[captured colour] > 0`
   before it emits a move:
   - pawn x pawn: `:653`
   - pawn x piece and its promotions: `:692`, which guards the whole `fromIdx` body including the
     promotion moves at `:706-714`
   - pawn x promoted pawn and its promotions: `:733`
   - piece x pawn: `:774`, where `1-c` is the captured colour
   - piece x piece: `:785`

   `makeMove` (`:795-849`) decrements `remainingMoves` and `remainingCaptures[oc]` by exactly one and
   `excessCnt[oc][taken]` by one. A promotion moves one unit of the mover's count from PAWN to the
   promoted type, so the mover's sum is unchanged. Hence these hold at every node:
   - `remainingCaptures[c] == sum_p excessCnt[c][p]`
   - `remainingMoves == rc[W] + rc[B]`

   **Gap in the write-up:** `initSearch1` (`:215-227`) makes dead-bishop `pieceXPiece` captures
   *without* the check, so `rc` can go negative before the search. For stage 1 this is harmless:
   `findProofKernel` calls `goalPossible()` (`:191`) before `search(0)`. `minMovesToGoalOneColor`
   is always >= 0 (`:571-601`), so `goalPossible` returns false whenever any `rc < 0`
   (`:549-551`). So every node of the search, the root included, has `rc[c] >= 0`. At
   `remainingMoves == 0` both are therefore 0.

   `findAll()` (`:240-245`, used only by the `texelutil proofkernel` debug command,
   `texelutil.cpp:801-802`) skips `goalPossible()`, so the argument does not cover it. Stage 1 uses
   only `findProofKernel` (`proofgamefilter.cpp:299`, `proofgame.cpp:204`). Even in `findAll`, the
   root columns come from the start position, which has no tied file.
2. **Pawn counts.** `pieceCnt[c][PAWN]` equals the number of c-pawns summed over the columns at every
   node. All seven move kinds pair each column insert, remove or recolour with the matching count
   update: `setPawn` only when `takenPiece == PAWN`, `addPawn` otherwise, and `removePawn(0)` /
   `removePawn(top)` on `otherPromotionFile` with `taken = PAWN`. So `excessCnt[c][PAWN] = sum over
   files of surplus_c(file)`.
3. **`wp <= surplus`.** The window holds exactly the goal's pawns, so `wp` counts white pawns outside
   the window only. Hence `wp <= surplus_W(file)`, and `min(wp, maxW) <= wp`. The same holds for
   black. If no offset matches, `nProm = -1` and `isGoal` rejects; my enumeration confirms that
   no-match entries get -1.
4. **1(b) chain at a leaf.** With rc[c] = 0:
   - `promNeeded_c >= sum_{p != PAWN} max(0, -excess) >= -sum_{p != PAWN} excess = excess[c][PAWN]`
   - `excess[c][PAWN] = sum surplus_c >= sum nProm_c = promAvail_c`

   The test needs `promAvail_c >= promNeeded_c`, so `nProm_c(file) = surplus_c(file)` for both
   colours on every file. That means `capW + capB = pawns - goalPawns`, which is "complete at that
   offset". Correct.
5. **Where `isGoal` is called.** Only from `search` at `:257` (and from unit tests). The root with
   `remainingMoves == 0` is covered by item 1.
6. **Caps.** `uniqueBest` is computed on *uncapped* `wp`/`bp` (`:376-384`). The caps are applied
   afterwards (`:385-386`). Complete-with-caps implies complete-without-caps (all pawns above the
   window white, all below black), so the caps only shrink the set of complete states and cannot
   break the lemma. Side note for the GEN site: 144 of the 192 tied entries are no longer tied
   *after* capping (one offset dominates); in all 48 mask-0 entries, for example, both caps are 0.
7. **Other uses of `nProm`.** It is read only through `nAllowedPromotions`, at `:512`, `:516` and
   `:737`. `complete[]` (`isComplete`, used in `minMovesToGoal` at `:562`) does not depend on
   `uniqueBest`.
8. **Lemma 1(a).** Let o be complete: [0, o) is all black and [o+g, n) is all white. Take o' < o
   with the same window pattern G and d = o - o'. G[i] = G[i+d], and G[0..min(d,g)) lies in
   [o', o), so it is black. Therefore G is all black. That makes data[o+g-1] black, so the top white
   run stops at o+g and wp(o') <= wp(o); also bp(o') <= o' < o = bp(o). The case o' > o is
   symmetric. With g = 0, wp(o') = wp(o). Correct. (The write-up's "if the white run were to reach
   below o+g" works as a proof by contradiction, but periodicity shows directly that G is all black.)

## B. Enumeration (`enum_goaldata.py` -> `raw/enum_goaldata.txt`, COMPUTED)

The script re-implements `computeGoalData`, `nPromotions`, `nPawns` and `getPawn` from the original
source (not from the patch). Over all 4 masks x 255 goals x 255 states:

| Quantity | Count |
|---|---|
| entries | 260,100 (matches the session) |
| tied (`uniqueBest == false`) | 192 (48 per mask; tie set independent of the mask; matches session 2) |
| tied **and** complete | **0** |
| complete | 2,227 |
| no matching offset (-1 without a tie) | 243,728 |

All tied goals are BW, BWW, BBW or BWBW (bottom to top).

Further checks, all with **0** violations:
- `complete[]` agrees with an independent leaf model. In that model, pawns leave a file only by
  promoting from its ends: white from the top, black from the bottom, each only if that colour can
  promote forward on the file.
- Every completable offset dominates every other matching offset (lemma (a)).
- Every option's capped promotions lie in [0, surplus] for each colour.
- No option has capW = surplusW and capB = surplusB in a tied state, or in a state that is not
  complete. This is exactly the per-file condition an exact test would need to accept a tied file
  at a leaf.
- For every unique state, the stored value is the componentwise maximum over offsets. So the exact
  test equals the original on non-tied files.

## C. Patch review

- I re-diffed `D:/tools/src/texel-patched/lib` against `external/texel/lib`. The diff body is
  identical to `texel_session2b_v3.patch`, and only the four listed files differ.
- **`isGoalExact2(false)` vs `isGoal`.**
  - The `promNeeded` and `promNeededDark/Light` code is line-for-line the same.
  - Per file it applies the same `< 0` rejection, the same bishop-limit `min` and the same
    `nProm == 0 && bishopPromotionRequired` rejection, and the final comparisons are the same.
  - The only change: files with `nProm < 0` take the per-offset capped values `optW/optB`. Both
    colours use the same offset index, so a file has one physical offset. The full Cartesian product
    is enumerated (the mixed-radix increment is correct).
  - `tied[]` also catches no-match files, but those have `nOpt == 0`, so the function returns false,
    as the original does.
  - `no < 8` never truncates: at most pawns - goalPawns + 1 <= 8 offsets.
- **No-switch behaviour.** With no switch, `nProm` is unchanged, both sites read `nProm`, `isGoal`
  is not redirected, `genMoves(..., false)` is the original call, and `getenv("TEXEL_PATCH_NFI") ==
  nullptr` gives `true`, the original argument. So the patched build equals the original by
  construction.
- **Counters.** They are evaluated only when `TEXEL_PATCH_PROM_EXACT` is set (that is how the session
  ran them).
  - `anyTied = (nPromRaw < 0 && nPromOptions() > 1)`, which is equivalent to `uniqueBest == false`
    while `TEXEL_PATCH_PROM` is off.
  - `maxAccept` is the max-at-goal-site verdict on the same leaf.
  - `exactAccept` is the verdict the run actually used.
  - `tiedLeaves` counts **goal tests**, not distinct leaves or positions. Leaves are not put in the
    failure hash table (`:270` returns before `ht`), so a leaf state can be tested more than once.
    The README's wording "goal tests" is right; the counter's name is slightly loose.
  - If `exactAccept == 0` for a whole run, that run's search is identical to the original's.

## D. Re-runs (COMPUTED; Windows 11, i5-12400F, GCC/WinLibs on PATH, 6 threads at most)

Binaries:
- original `D:/tools/builds/texel/texelutil.exe` (sha256 `73cfd459...`)
- patched `D:/tools/builds/texel-patched/texelutil.exe` (`462c48c8...`, as in the session's `sha256.txt`)

Scripts: `run_d.sh`, `run_full_gen.sh`, `run_small_sets.sh`, `run_1k_stats.sh`. Timings are in
`raw/times.log`, hashes in `raw/sha256.txt` (hashes are of the uncompressed files).

- **(i)** I drew 300 lines with seed `V-G-c12-2026-12-03` from legal1k + illegal1k (`sample300.py`;
  143 legal-part and 157 illegal-part; 50 lines overlap the session's `t300`). `-j 3` each:
  - `vg300.orig.out` and `vg300.noswitch.out` are **byte-identical** (sha256 `9ed75dc8...`): 143
    `unknown:`, 157 `illegal:`.
  - The stderr logs are identical after removing `time:` fields and sorting.
- **(ii)** `TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_STATS=1`,
  `-j 6`, on `prom222.fen`:
  - Counters: `PROM_STATS tiedLeaves=458192 maxAccept=45089 exactAccept=0`, the same numbers as the
    session.
  - 222/222 `illegal:` (191 "No proof kernel", 17 "No extended proof kernel", 14 "No possible last
    move, all moves rejected").
  - Output byte-identical to the session's `prom222.exact_stats.out`.
  - The legal1k and illegal1k counters also reproduce exactly: 4570/295/0 and 208/20/0, with
    outputs byte-identical.
- **(iii)** GOAL-only, EP+NFI, `-j 3`: 222/222 `unknown:`, byte-identical to `prom222.v3_goal.out`.
  GEN-only, EP+NFI, `-j 3`: 222/222 `illegal:`, byte-identical to `prom222.v3_gen.out`.
  - I also confirmed that `prom222.fen` is exactly (released by EP+NFI+PROM) minus (released by
    EP+NFI) over Tromp's 77,693 texel-illegal lines: 245 - 23 = 222.
- **Extra: whole set, move-generation site.**
  - Run: EP+NFI+PROM_GEN+PROM_EXACT+PROM_STATS on all 77,693 FENs, `-j 6`, 4.5 minutes. The FENs are
    fields 1-6 of the `illegal:` lines of `external/ChessPositionRanking/Texel.out.94903` and
    `.95544`, in the same order as the session's input.
  - Counters: `tiedLeaves=1298537 maxAccept=148072 exactAccept=0`, so this run is exactly the
    GEN-only run.
  - Result: 77,670 `illegal:` and 23 `unknown:`. The output is **byte-identical** to the session's
    EP+NFI-only `tromp_illegal.both.out.gz` (sha256 `e84c767e...`).
  - **So max at the move-generation site releases 0 of the 77,670 (COMPUTED directly).**
  - Likewise, the 234 ΔU and 29 pilot positions:
    - PROM (max at both sites): 234/234 and 29/29 `illegal:`, byte-identical to the session's
      `*.all3.out`.
    - EXACT+GEN: also all illegal (counters 0/0/0 and 31/0/0), byte-identical to the session's
      EP+NFI `*.both.out`.

## E. Counterexample search

- **Per file, exhaustive.** B shows that no tied state has an offset where both colours' capped
  promotions equal their surpluses. Under rc = (0, 0) that per-file equality is necessary for
  acceptance (A4). So a counterexample needs a leaf with rc != (0, 0), and the search cannot reach
  one (A1).
- **Whole leaf, random** (`leaf_sim.py` -> `raw/leaf_sim.txt`). Each synthetic leaf has 8 files:
  1-2 tied files, the others complete. The non-pawn excess is chosen so that every non-tied file's
  promotions exactly meet the need, and the bishop flags and limits are random. On these leaves the
  exact per-offset test accepted **0 of 200,000**.
- **Negative control** (rc = (0, +1), i.e. one black capture still to make, a state where `search`
  never calls `isGoal`): the same harness accepts 7,377 of 200,000. Example: file f has data BWBWW
  and goal BW. At offset 2, White promotes 1 and Black 1; Black's other surplus pawn is "absorbed"
  by the pending capture. So the leaf condition is what makes part 1 true, and the code enforces it.

## Errors and suggested wording corrections

1. **The monotonicity assumption in claim 2 is not guaranteed by the code.** The kernel also decides
   candidate last moves in `ProofGame::computeLastMoves` (`knownIllegal`, `proofgame.cpp:193-206`).
   A more permissive kernel can change which last move is "forced", and so change the position the
   stage-1 kernel sees. 14 of the 222 have the verdict "No possible last move, all moves rejected",
   which is reached inside `computeLastMoves`, and all 14 flip under the goal-site relaxation. Suggest replacing
   "(assuming releases are monotone in the relaxation) therefore 0 of all 77,670" with: "0 of all
   77,670 (COMPUTED directly: EXACT+GEN+EP+NFI on all 77,693, output byte-identical to the EP+NFI
   run, exactAccept = 0 in 1,298,537 tied goal tests; V-G)".
2. **`experiments/008-texel-false-rejections/README.md`, F5 item 5, contains an unfilled placeholder,
   "Empirically: FIXALL_LINE".** The Reproduce section also lists a command producing
   `tromp_illegal.fixall.out`, which does not exist in `raw/c12/`. My
   `raw/tromp_illegal.exact_gen.out.gz` is that run.
3. **Proof write-up, part 1(b).** "Each capture needs remainingCaptures of the captured colour > 0"
   is true for `genMoves` but not for `initSearch1`'s dead-bishop captures. Add: "...and any
   negative rc after `initSearch1` is rejected by `goalPossible()` before `search(0)`
   (`proofkernel.cpp:191, 549-551`); `findAll()` (debug command) is not covered."
4. **Scope.** The GEN check `nAllowedPromotions(oc) <= 0` at `:737` also skips files with *no*
   matching offset (243,728 of 260,100 entries), and none of the switches relaxes those. C12 covers
   only the tie case. Whether `:737` is complete for non-matching files is a separate, unexamined
   question.
5. **`CLAIMS.md` C12** still says OPEN / CONJECTURED / "Not independently re-checked". It needs
   updating to match F5 and this check.

## Reproduce
```bash
cd experiments/007-spotchecks/G-c12-promotion
D:/tools/venv/Scripts/python.exe -I enum_goaldata.py > raw/enum_goaldata.txt
D:/tools/venv/Scripts/python.exe -I leaf_sim.py > raw/leaf_sim.txt          # ~35 s
D:/tools/venv/Scripts/python.exe -I sample300.py "C:/Users/eljay/Music/Chess Positions/experiments/008-texel-false-rejections/raw/c12" raw/vg300.fen
./run_d.sh                                   # D(i)-(iii), ~1 min
gunzip -k raw/tromp_illegal.fen.gz           # or: cat external/ChessPositionRanking/Texel.out.9{4903,5544} | tr -d '\r' | awk '$7=="illegal:"{print $1,$2,$3,$4,$5,$6}'
./run_full_gen.sh                            # 77,693 positions, ~4.5 min at -j 6
./run_small_sets.sh; ./run_1k_stats.sh
```
Python 3.12.16, standard library only.
