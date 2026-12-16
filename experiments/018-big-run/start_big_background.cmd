@echo off
rem Start or resume the big run in the background with no window (session 6b). Double-click this; safe to repeat.
rem It runs run_big.cmd detached through WMI with a hidden console (see start_big_background.ps1 for why).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_big_background.ps1"
pause
