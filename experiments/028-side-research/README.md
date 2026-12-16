# Experiment 028: Side Research (Upstream GitHub, 2025–2026 Literature, Overlooked Ideas)

## Purpose
1. Record read-only upstream GitHub API snapshots for `peterosterlund2/texel` (specifically issue `#10`, comments, recent commits, and issues) and `tromp/ChessPositionRanking` (recent commits and issues, including the 2026 en-passant fix `e7882b74f4` and open issues `#927`–`#929`).
2. Conduct and log a primary-source-verified literature survey of 2025–2026 work on chess position counting/bounding/estimation, retrograde legality, proof games, exact endgame/chess position counts, and related board-game state-space estimation.
3. Run lightweight (1-thread, <25s) read-only verification scripts on saved project data (`sortedRnd1mFENs`, `Texel.out.94903`, `feat1m.tsv.gz`) to support the technical analysis and ranked evaluation in `notes/overlooked-ideas.md`.

## Files
- `upstream_github_20261206.txt`: Exact `curl.exe` commands and raw HTTP headers + JSON responses from GitHub REST API on 2026-12-06 UTC for `peterosterlund2/texel` (`#10`, `#10/comments`, commits, issues) and `tromp/ChessPositionRanking` (commits, issues).
- `upstream_tromp_ep_20261206.txt`: Follow-up read-only GitHub API snapshot on 2026-12-06 UTC of `tromp/ChessPositionRanking` commit `e7882b74f4` and issues `#927`–`#929` (+ comments), plus recent `peterosterlund2/texel` commits `265c55f51e`, `0c13851f54`, and `89dc7dae8f`.
- `literature_2025_2026.txt`: Complete log of search queries, primary API/HTTP URLs, read-depth tags (`FULL`/`ABSTRACT`/`API`/`LOCAL`), and verified summaries of 2025–2026 literature (Ishii & Tanaka 2026 v2, Gourion v2 Jan 2025, Pavlov Apr 2026, Pricope Oct 2026, Yim Aug 2026, Taniai & Irie AIIDE 2026, ICGA Journal 2025–2026 Crossref audit, OEIS `A083276`/`A318266`/`A048987`/`A089957`, Kryukov NULP, TalkChess `t=86785`).
- `analyze_overlooked_bounds.py` & `analyze_overlooked_bounds_output.txt`: Read-only 1-thread Python verification script and saved raw output computing:
  1. Brute-force verification (8/8 exact matches) of the 5-zone local-check piece-placement formula (`BC + adjK + local`) and its fixed-distant-checker extension, plus exact single-side army state sizes (`26,298` White / `4,614` collapsed Black).
  2. Full 1,000,000-row survival shares, approximate upper-bound projections, direct-sampling variance ratios, and real-cost CPU ratios (`c_u = 9.3 µs`, `c_rules = 0.65 µs`, `c_s1 ∈ {32, 35, 40} ms`).
  3. Uniform strided 200,000-draw (every 5th row of `sortedRnd1mFENs`) distribution of distant checking rays $K_{\text{far}}$ on `budC_adjK_local` survivors and Bonferroni-2/4 upper-bound projections (`≈ 1.245 × 10^45`).
  4. Exact OLS $R^2$ of 1-, 2-, and 3-feature control variates `(I_loc, I_loc·K_far, I_loc·C(K_far, 2))` on the strided 200k sample (`R^2 = 35.57%`, equivalent `1.552×` Stage-1 speedup, capturing `99.05%` of the check-free oracle).
  5. Inverse-variance pooling arithmetic for Österlund (`SD = 1.9743e41`) + projected `9 × 10^8` big run (`C26`).

## Exact Commands & Environment
- OS: Windows 11, CPython 3.12, `curl.exe` (read-only HTTPS GET; zero installs; zero external posts/submissions; single-thread lightweight scripts only so the running `big9e8` job is unaffected).
- Commands:
  - GitHub API queries: embedded verbatim inside `upstream_github_20261206.txt` and `upstream_tromp_ep_20261206.txt`.
  - Analysis script: `python "c:\Users\eljay\Music\Chess Positions\experiments\028-side-research\analyze_overlooked_bounds.py" | Tee-Object -FilePath "c:\Users\eljay\Music\Chess Positions\experiments\028-side-research\analyze_overlooked_bounds_output.txt"`
