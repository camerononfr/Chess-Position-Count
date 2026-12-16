# Experiment 032: Read-Only Consistency Checks for `notes/writeup-draft.md`

## Purpose
Lightweight, read-only arithmetic and text-consistency check verifying every exact big integer, ratio, CI width, 3-man partition sum, claim reference (`C1`–`C26`), verbatim GitHub `#10` quote/metadata (against `experiments/028-side-research/upstream_github_20261206.txt`), and non-leakage of pending big-run progress in `notes/writeup-draft.md`.

## Exact Command & Environment
- Command:
  ```powershell
  & "D:\tools\venv\Scripts\python.exe" -I "experiments\032-writeup-checks\check_writeup_numbers.py" | Tee-Object -FilePath "experiments\032-writeup-checks\check_writeup_numbers_output.txt"
  ```
- Environment: Windows 11, CPython 3.12.16 (`D:\tools\venv`), stdlib only, single thread, <1 s runtime, zero randomness (no seed).

## Files
- `check_writeup_numbers.py`: consistency check script.
- `check_writeup_numbers_output.txt`: saved raw output (`ALL CHECKS PASSED.`).
