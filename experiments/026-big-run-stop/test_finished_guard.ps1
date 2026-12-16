# Session 6b: the launcher must start nothing once the run has finished, so the sign-in task never re-runs a finished
# run. Uses fake output folders (only their progress.log is read); the real run is left alone.
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File test_finished_guard.ps1 > test_finished_guard_output.txt
$l = 'C:\Users\eljay\Music\Chess Positions\experiments\018-big-run\start_big_background.ps1'
$base = 'D:\tools\tmp\s6\finished_guard'
Remove-Item $base -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$base\done", "$base\notdone" | Out-Null
Set-Content "$base\done\progress.log" "2026-12-09 10:00:00 estimate written`n2026-12-09 10:00:01 all phases complete (123 s this invocation); see results/estimate.txt" -Encoding UTF8
Set-Content "$base\notdone\progress.log" "2026-12-05 09:05:38 phase 1: 832 of 900 chunks to do" -Encoding UTF8
"test start: $(Get-Date -Format o)"
$before = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -match 'pipeline\.py run big_run\.json' } | ForEach-Object ProcessId | Sort-Object
"1. finished outdir (expect: finished, nothing started):"
& powershell -NoProfile -ExecutionPolicy Bypass -File $l -OutDir "$base\done" | ForEach-Object { "   $_" }; "   exit $LASTEXITCODE"
"2. unfinished outdir while the real run is going (expect: already running, nothing started):"
& powershell -NoProfile -ExecutionPolicy Bypass -File $l -OutDir "$base\notdone" | ForEach-Object { "   $_" }; "   exit $LASTEXITCODE"
"3. real task on demand with the edited launcher (expect: already running):"
$log = 'D:\tools\runs\big9e8_autostart.log'; $n0 = @(Get-Content $log).Count; $t = Get-Date
Start-ScheduledTask -TaskName 'ChessPositions big run - resume at sign-in'
for ($i = 0; $i -lt 30 -and @(Get-Content $log).Count -le $n0; $i++) { Start-Sleep -Seconds 1 }
Start-Sleep -Seconds 2
Get-Content $log | Select-Object -Skip $n0 | ForEach-Object { "   log: $_" }
"   task result 0x$('{0:X}' -f (Get-ScheduledTaskInfo -TaskName 'ChessPositions big run - resume at sign-in').LastTaskResult)"
$after = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -match 'pipeline\.py run big_run\.json' } | ForEach-Object ProcessId | Sort-Object
"run python pids before $($before -join ', '), after $($after -join ', '): unchanged $(($before -join ',') -eq ($after -join ','))"
"Windows Terminal events since step 3: $(@(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-AppModel-Runtime/Admin'; StartTime = $t } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'WindowsTerminal' }).Count)"
Remove-Item $base -Recurse -Force
"test end: $(Get-Date -Format o)"
