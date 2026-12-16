"""Exact cell-by-cell reconciliation of Way 1 (formula_subtables.tsv) vs Way 2 (bfs_subtables.tsv).

Verifies exact integer equality on:
  - Grand total (25,452,174)
  - WTM / BTM totals
  - Check-status totals (none, w_in_check, b_in_check)
  - All 16 castling masks x 4 valid (stm, check) cells (= 64 cells, plus 32 structural 0s)
  - All 81 rook states x 4 valid (stm, check) cells (= 324 cells) + all 81 x 4 candidate cells
"""
import csv
import ctypes
import os
import sys

# Rule 2: BELOW_NORMAL_PRIORITY_CLASS (0x00004000)
ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def load_tsv(path: str) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main() -> None:
    f_path = os.path.join(OUT_DIR, "formula_subtables.tsv")
    b_path = os.path.join(OUT_DIR, "bfs_subtables.tsv")

    f_rows = load_tsv(f_path)
    b_rows = load_tsv(b_path)
    assert len(f_rows) == 81 and len(b_rows) == 81, f"Expected 81 rows, got {len(f_rows)} / {len(b_rows)}"

    cols = [
        "WTM_none", "WTM_wchk", "BTM_none", "BTM_bchk",
        "cand_WTM_none", "cand_WTM_wchk", "cand_BTM_none", "cand_BTM_bchk",
    ]
    mismatches = 0
    cells_checked = 0

    castle_f: dict[str, list[int]] = {}
    castle_b: dict[str, list[int]] = {}
    tot_f = [0] * 4
    tot_b = [0] * 4

    for fr, br in zip(f_rows, b_rows):
        assert fr["ri"] == br["ri"] and fr["castle"] == br["castle"]
        cm = fr["castle"]
        if cm not in castle_f:
            castle_f[cm] = [0] * 4
            castle_b[cm] = [0] * 4
        for col in cols:
            fv = int(fr[col])
            bv = int(br[col])
            cells_checked += 1
            if fv != bv:
                mismatches += 1
                print(f"MISMATCH ri={fr['ri']} ({fr['r0']}{fr['r1']}{fr['r2']}{fr['r3']}) {col}: formula={fv} bfs={bv}")
        for idx, col in enumerate(cols[:4]):
            fv = int(fr[col])
            bv = int(br[col])
            castle_f[cm][idx] += fv
            castle_b[cm][idx] += bv
            tot_f[idx] += fv
            tot_b[idx] += bv

    # Verify all 16 castling masks
    assert len(castle_f) == 16 and set(castle_f.keys()) == set(castle_b.keys())
    castle_cells = 0
    for cm in sorted(castle_f.keys()):
        for idx in range(4):
            castle_cells += 1
            if castle_f[cm][idx] != castle_b[cm][idx]:
                mismatches += 1
                print(f"CASTLE MISMATCH {cm} idx={idx}: formula={castle_f[cm][idx]} bfs={castle_b[cm][idx]}")

    grand_f = sum(tot_f)
    grand_b = sum(tot_b)
    wtm_f, btm_f = tot_f[0] + tot_f[1], tot_f[2] + tot_f[3]
    wtm_b, btm_b = tot_b[0] + tot_b[1], tot_b[2] + tot_b[3]
    none_f, none_b = tot_f[0] + tot_f[2], tot_b[0] + tot_b[2]

    print("=== Exact Reconciliation: Way 1 (Formula) vs Way 2 (Exhaustive BFS) ===")
    print(f"Grand total:      formula={grand_f}  bfs={grand_b}  diff={grand_f - grand_b}")
    print(f"WTM total:        formula={wtm_f}  bfs={wtm_b}  diff={wtm_f - wtm_b}")
    print(f"BTM total:        formula={btm_f}  bfs={btm_b}  diff={btm_f - btm_b}")
    print(f"Check=none:       formula={none_f}  bfs={none_b}  diff={none_f - none_b}")
    print(f"Check=w_in_check: formula={tot_f[1]}  bfs={tot_b[1]}  diff={tot_f[1] - tot_b[1]}")
    print(f"Check=b_in_check: formula={tot_f[3]}  bfs={tot_b[3]}  diff={tot_f[3] - tot_b[3]}")
    print(f"Rook-state cells checked (81 x 8, reach + cand): {cells_checked}")
    print(f"Castling-mask cells checked (16 x 4):            {castle_cells}")
    print(f"Total mismatches: {mismatches}")
    if mismatches != 0 or grand_f != grand_b:
        sys.exit(1)
    print("VERDICT: EXACT 100% INTEGER AGREEMENT ACROSS EVERY SINGLE CELL (0 DISCREPANCIES).")


if __name__ == "__main__":
    main()
