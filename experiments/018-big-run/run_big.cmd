@echo off
rem Start or resume the big run (session 6 version: stage-2 fix). Safe to run again after a crash, a restart or
rem Ctrl+C: finished work is kept and the run continues where it stopped.
rem   run_big.cmd            runs in this console window and waits for a key at the end
rem   run_big.cmd detached   no window interaction; console output is appended to D:\tools\runs\big9e8\console.txt
rem                          (used by session 6 to start the run as a process independent of the Claude session)
rem To run it in the background with no window, double-click start_big_background.cmd instead (session 6b).
rem Closing a window that runs this script stops the run (resume is safe; work in flight is redone).
cd /d "%~dp0"
if /i "%~1"=="detached" goto detached
"D:\tools\venv\Scripts\python.exe" -I pipeline.py run big_run.json
pause
goto :eof
:detached
if not exist "D:\tools\runs\big9e8" mkdir "D:\tools\runs\big9e8"
"D:\tools\venv\Scripts\python.exe" -I pipeline.py run big_run.json >> "D:\tools\runs\big9e8\console.txt" 2>&1
