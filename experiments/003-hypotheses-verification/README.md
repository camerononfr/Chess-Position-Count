# Experiment 003: Verification & Constructive Proof Games for Hypotheses 5(a) and 5(b)

## Objective
Quantify the impact of Hypothesis 5(a) (`bBh8` with `bPg7` and symmetries) on Tromp's raw and filtered datasets, and construct machine-verified legal chess proof games from the standard starting position for:
1. Contrast example for 5(a): White bishop on `h8` with black pawn on `g7` (13 plies).
2. Refutation of 5(b)-A and 5(b)-E: All 8 White pawns on rank 7 (`a7..h7`) AND all 8 Black pawns on rank 2 (`a2..h2`) simultaneously (159 plies).
3. Sharpness of 5(b)-B ($c_p = 0$): 4 White pawns on rank 5 and 4 Black pawns on rank 4 with 0 captures / 32 pieces (16 plies).
4. Refutation of 5(b)-D (single file, one colour): 6 White pawns on the `d`-file (`d2..d7`) (67 plies).
5. Refutation of 5(b)-C (4-file half `a..d`) and sharpness of exact simultaneous cap 7: 7 White + 7 Black pawns in `a..d` simultaneously (132 plies).

## Environment & Exact Command
- **Runtime**: Node.js `v26.12.1` on Windows 11
- **Seeds**: N/A (deterministic)
- **Command**:
  ```powershell
  node experiments/003-hypotheses-verification/verify_hypotheses.mjs | Tee-Object -FilePath experiments/003-hypotheses-verification/raw_output.txt
  ```

## Outputs
- `raw_output.txt`: Full quantitative audit and move lists (Session 1, Node.js).
- `proof_games.json`: Machine-readable UCI move lists and resulting FENs.
- `verify_python_chess.py`, `python_chess_output.txt`, `python_chess_verification.json` (Session 2): Independent replay of all 5 Session 1 hypothesis proof games plus the 10-ply Claim C6 EP counterexample in `python-chess 1.11.2` (`D:\tools\venv\Scripts\python.exe experiments/003-hypotheses-verification/verify_python_chess.py`).

## Session 2 Independent `python-chess` Verification (`COMPUTED`)

All **6 / 6** proof games replayed cleanly from the standard starting position in `python-chess 1.11.2` with every move FIDE-legal and exact final-position assertions verified:

| Game | Plies | Verified Final FEN | Key Assertions |
|---|---|---|---|
| `contrast_5a_wBh8_bPg7` | 13 | `rnbqkbnB/ppppppp1/5r2/8/8/5P2/PPPPP1p1/RNBQKBNR b KQq - 0 7` | `h8 = White Bishop`, `g7 = Black Pawn` |
| `counterexample_5b_all8_rank7_rank2` | 159 | `1r3b1r/PPPPPPPP/8/k7/8/K7/pppppppp/R1B2B2 b - - 0 80` | `8` White pawns on rank 7, `8` Black pawns on rank 2 |
| `sharpness_5b_0cap_4perColour` | 16 | `rnbqkbnr/pppp4/8/PPPP4/4pppp/8/4PPPP/RNBQKBNR w KQkq - 0 9` | `32` pieces (`0` captures), `4` W in ranks 5–7, `4` B in ranks 2–4 |
| `counterexample_5b_6white_dfile` | 67 | `5b1r/p2P2kp/3P1pp1/3P4/3P4/3P1N2/3P2PP/RNBQKB1R b KQ - 0 34` | `6` White pawns on `d2..d7` |
| `counterexample_5b_7perColour_queenside` | 132 | `8/pppP4/k1pP4/3P3p/3p3P/1KPp4/PPPp4/8 w - - 0 67` | `7` White + `7` Black pawns in `a..d` simultaneously |
| `c6_10ply_ep_counterexample` | 10 | `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6 0 6` | `has_legal_en_passant = True` (`['exd6']`), `31` pieces, `16` pawns |

Full SAN notation for every game is recorded in `python_chess_output.txt` and `python_chess_verification.json`.
