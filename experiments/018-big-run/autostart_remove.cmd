@echo off
rem Remove the scheduled task that resumes the big run at sign-in (installed by autostart_install.ps1, session 6b).
rem Removing it does not stop a run that is going; use stop_big.cmd for that.
schtasks /Delete /TN "ChessPositions big run - resume at sign-in" /F
pause
