@echo off
rem Session 4: show the progress of the big run (read-only; safe while the run is going).
cd /d "%~dp0"
"D:\tools\venv\Scripts\python.exe" -I pipeline.py status big_run.json
pause
