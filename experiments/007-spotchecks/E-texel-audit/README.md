# 007-E: independent audit of experiment 008 (texel stage-1 false rejections)

2026-12-03, verifier subagent (not the author of 008). Own scripts; 008's scripts were read, not reused.
Environment: Windows 11, python-chess 1.11.2 (`D:\tools\venv`, run with `-I`), original
`D:\tools\builds\texel\texelutil.exe` (sha256 73cfd459...) and patched
`D:\tools\builds\texel-patched\texelutil.exe` (sha256 10216b6a...), both `-j 4`, PATH prefixed with
`D:\tools\winlibs\mingw64\bin`. Work dir `D:\tools\tmp\spot-E`.

## Results
| # | Check | Verdict |
|---|---|---|
| 1 | Replay both witnesses (`e1_replay.py`) | PASS (COMPUTED): 61 and 79 plies, all legal; final FENs match; pre-final EP position has exactly one legal EP move, exd6; NFI last move e6xf7 captures a knight. |
| 2 | Original stage 1 on both witnesses (`raw/w.orig.*`) | PASS (COMPUTED): `illegal: No possible last move, all moves rejected` / `illegal: No proof kernel forced: wxLB`. Log: only candidate `f6f7 (-, kq, -, 0)` -> "Move rejected by recursive proof game search"; NFI: checks e6f7xQ and e6f7xR only (loop stops at 2), then "Only irreversible moves possible, assuming move: e6f7 (Q, ...)"; the knight capture is never examined. |
| 3 | Source reading, patch diff, switch table | PASS. Root causes agree with code (revmovegen.cpp getEpMask: `epFileMask = includeAllEpSquares ? 0xff : 0`; proofgame.cpp:257-263). `diff -r --strip-trailing-cr` of the whole texel tree vs texel-patched: only proofgame.cpp and proofgamefilter.cpp differ, exactly the hunks in `texel_session2b.patch`. No-switch run: stdout identical, stderr identical except timing values. F2 table reproduced in all 5 rows. |
| 4 | numlegal.md stage description | PASS (read): stage 1 = `texelutil -j 16 proofgame -f` (no `-o`; `-f` without `-o` = `filterFens` = one `runOneIteration`); 54,507,525 illegal + 6,030,640 unknown; stage 2 `-f -o`: 99,346 legal + 654 unknown, no `illegal:`. Only `computeExtProofKernel` ever sets `illegal` in this source. |
| 5 | F3 recount + 3,000-line re-runs | PASS (COMPUTED): see below. |
| 6 | F4 logic and arithmetic (`e6_bias_check.py`) | PARTIAL: arithmetic exact; logic valid; limits list incomplete and two statements overstated. |

### Item 5 details
- Tromp files: 190,448 lines = 112,754 `legal:` + 77,693 `illegal:` + 1 continuation line of a manual note
  (Texel.out.95544:34063). `illegal:` reasons: 67,565 "No ...", 9,117 Other, 988 Lossy FEN, 23 manual.
- `tromp_legal.orig.out.gz`: 112,754 lines, all `unknown:`, same FENs in the same order as Tromp's `legal:` lines.
- `tromp_illegal.both.out.gz`: 77,693 lines, 77,670 `illegal:` + 23 `unknown:`; same FENs/order as Tromp's
  `illegal:` lines; the 23 = exactly the 23 `illegal: manual...` lines; `flipped23.orig.out` = same 23, all unknown.
- My regenerated inputs reproduce 008's input SHA-256s; decompressed saved outputs match `raw/sha256.txt`.
- Re-runs (seed 20261203, `random.Random(f"{seed}-legal"/"-illegal")`, `e5_sample.py`): original on 3,000 legal
  -> 3,000 `unknown:`; patched (EP+NFI) on 3,000 illegal -> 2,999 `illegal:` + 1 `unknown:` (a Tromp manual line).
  Both 3,000/3,000 lines byte-identical to the saved lines after CRLF->LF (texel writes CRLF; saved files are LF).
- Side check (`e5_lossy_check.py`): all 988 `Lossy FEN conversion` rejections carry an EP square with a
  pseudo-legal but no strictly legal EP capture, so under DECISIONS.md they are not hidden legal positions.

### Item 6 findings
- Numbers reproduce: per-part 95%: 1.30714e40 + 3.49060e38 = 1.34205e40; Bonferroni 97.5% each: 1.60959e40 +
  4.29811e38 = 1.65257e40 = 0.00343% of 4.823692e44 = 4.27% of the half-width. dN = CountChess.hs bound - cpr size.
- Logic OK: bias = |R| because rndfen samples a set S containing each legal position once; (1-p)^n = alpha is
  the exact zero-event bound; m >= 1 gives |R ∩ image| <= N·p; Bonferroni is valid without independence.
- Missing assumptions: (a) the 9,677 of 10,000 ΔU draws were discarded by the project's own `classifier.mjs`
  (004), not Legality.hs, so its soundness is also assumed; (b) every legal position has >= 1 urposition in
  cpr ∪ ΔU (from 004); (c) F3 measured b1883f8. Österlund's build is unknown, so the bound covers his run only
  if his stage-1 verdicts match b1883f8. The README says only that "any version used had both bugs".
- Overstated: "cannot move Österlund's result by more than a few percent" is a 95% confidence statement that
  holds only under these assumptions. "Same bound applies to Tromp" is loose: his verdicts came from a 2022 build
  run with `-o`, and only the cpr part applies to his estimate. The per-part line 1.34e40 is not a 95% bound on |R|.
- Not checkable here: commit 89dc7da / flag dates (`external/texel` is a shallow clone with one commit, b1883f8);
  the 13 min 49 s timing; Legality.hs and classifier.mjs soundness.

## Reproduce
```
python -I e1_replay.py
texelutil -j 4 proofgame -f < raw/witnesses.fen     # original; patched with env TEXEL_PATCH_EP / TEXEL_PATCH_NFI
python -I e5_recount.py "<project root>" D:/tools/tmp/spot-E
python -I e5_sample.py D:/tools/tmp/spot-E "<project root>/experiments/008-texel-false-rejections/raw" 20261203
texelutil -j 4 proofgame -f < s3k_legal.fen > s3k_legal.orig.out                       # original
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 texelutil -j 4 proofgame -f < s3k_illegal.fen > s3k_illegal.both.out  # patched
python -I e5_lossy_check.py "<project root>/external/ChessPositionRanking"
python -I e6_bias_check.py
```
Wall time: 21.4 s (legal 3k), 31.6 s (illegal 3k). Raw files in `raw/`, hashes in `raw_sha256.txt`.
