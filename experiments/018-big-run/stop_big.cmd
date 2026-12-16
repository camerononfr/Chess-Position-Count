@echo off
rem Session 6: stop the big run (the runner and all its texel processes). Nothing finished is lost; start it again
rem with start_big_background.cmd (or run_big.cmd) and it continues where it stopped.
rem Session 6b: the sign-in task (autostart_install.ps1) starts it again at the next sign-in or restart.
powershell -NoProfile -Command "$ps = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*pipeline.py run big_run.json*' }); $ids = $ps | ForEach-Object { $_.ProcessId }; $top = @($ps | Where-Object { $ids -notcontains $_.ParentProcessId }); if ($top.Count -eq 0) { 'no big run is running' } else { foreach ($p in $top) { 'stopping runner pid ' + $p.ProcessId + ' and everything it started'; taskkill /F /T /PID $p.ProcessId 2>&1 | Out-Null } }"
echo Note: the sign-in task resumes the run at your next sign-in or restart. To keep it stopped, also run autostart_remove.cmd.
pause
