# Session 6b: evidence for the owner's shutdown of the PC on 2026-12-06 and the sign-in task's automatic resume.
# Read-only (event logs, task info, processes, run files).
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File shutdown_check.ps1 > shutdown_20261206_output.txt
$o = 'D:\tools\runs\big9e8'
"check at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') (local, +11:00)"
""
"== System log: shutdown and boot (2026-12-06 08:00 on)"
$t = [datetime]'2026-12-06 08:00'
Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 1074, 6005, 6006, 6008, 41; StartTime = $t } -ErrorAction SilentlyContinue | Sort-Object TimeCreated | ForEach-Object { "$($_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')) id $($_.Id): $($_.Message -replace '\s+', ' ')" }
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General', 'Microsoft-Windows-Kernel-Power', 'Microsoft-Windows-Kernel-Boot'; StartTime = $t } -ErrorAction SilentlyContinue | Sort-Object TimeCreated | Select-Object -First 12 | ForEach-Object { "$($_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')) $($_.ProviderName) id $($_.Id): $((($_.Message -split "`n")[0]).Trim())" }
"LastBootUpTime (unchanged by a Fast Startup shutdown): $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyy-MM-dd HH:mm:ss'))"
$hb = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -ErrorAction SilentlyContinue).HiberbootEnabled
"Fast Startup (HiberbootEnabled): $hb"
""
"== sign-in task"
$i = Get-ScheduledTaskInfo -TaskName 'ChessPositions big run - resume at sign-in'
"last run $($i.LastRunTime.ToString('yyyy-MM-dd HH:mm:ss')), result 0x$('{0:X}' -f $i.LastTaskResult)"
Get-Content 'D:\tools\runs\big9e8_autostart.log' | ForEach-Object { "  log: $_" }
"logon events for this user since 15:00 (Winlogon 7001):"
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Winlogon'; Id = 7001; StartTime = [datetime]'2026-12-06 15:00' } -ErrorAction SilentlyContinue | ForEach-Object { "  $($_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')) id 7001 (user logon notification)" }
""
"== resumed run's processes"
Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'cmd.exe'" | Where-Object { $_.CommandLine -match 'pipeline\.py run|run_big' } | ForEach-Object {
    $par = Get-CimInstance Win32_Process -Filter "ProcessId = $($_.ParentProcessId)"
    "$($_.Name) pid $($_.ProcessId), parent $($_.ParentProcessId) ($($par.Name)), created $($_.CreationDate.ToString('yyyy-MM-dd HH:mm:ss'))" }
"Windows Terminal events since 16:00: $(@(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-AppModel-Runtime/Admin'; StartTime = [datetime]'2026-12-06 16:00' } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'WindowsTerminal' }).Count)"
"texelutil processes now: $(@(Get-Process texelutil -ErrorAction SilentlyContinue).Count)"
""
"== progress.log around the stop"
Get-Content "$o\progress.log" | Select-String -Pattern '^2026-12-06 0[89]:|^2026-12-06 1[0-9]:' | ForEach-Object { "  $($_.Line)" }
""
"== chunks in flight (s1/tmp_c*): batch inputs vs finished outputs"
Get-ChildItem "$o\s1" -Directory -Filter 'tmp_c*' | Sort-Object Name | ForEach-Object {
    $n_in = @(Get-ChildItem $_.FullName -Filter 'b*.in' | Where-Object { $_.Name -match '^b\d+\.in$' }).Count
    $n_out = @(Get-ChildItem $_.FullName -Filter 'b*.out' | Where-Object { $_.Name -match '^b\d+\.out$' }).Count
    $extra = (Get-ChildItem $_.FullName | Where-Object { $_.Name -notmatch '^b\d+\.(in|out)$' } | ForEach-Object { "$($_.Name) ($($_.LastWriteTime.ToString('HH:mm:ss')))" }) -join ', '
    "  $($_.Name): $n_in inputs, $n_out finished$(if ($extra) { "; other: $extra" })" }
"done chunks: $(@(Get-ChildItem "$o\s1" -Filter 'c*.done.json').Count)"
