# Session 6b: why did the big run stop at ~08:52 on 2026-12-05? Read-only evidence collection.
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File diagnose.ps1 > diagnose_output.txt
$o = 'D:\tools\runs\big9e8'
"collected: $(Get-Date -Format o)"
"last boot: $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime)"
$os = Get-CimInstance Win32_OperatingSystem
"free RAM GB: {0:N1} of {1:N1}; free commit GB: {2:N1} of {3:N1}" -f ($os.FreePhysicalMemory/1MB), ($os.TotalVisibleMemorySize/1MB), ($os.FreeVirtualMemory/1MB), ($os.TotalVirtualMemorySize/1MB)
Get-PSDrive C, D | ForEach-Object { "drive {0}: free {1:N1} GB" -f $_.Name, ($_.Free/1GB) }

"`n=== run processes now (python/texelutil/cprgen)"
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python|texel|cprgen' } | ForEach-Object { '{0} {1} {2}' -f $_.ProcessId, $_.Name, $_.CommandLine }

"`n=== progress.log tail"
Get-Content "$o\progress.log" -Tail 8
"`n=== console.txt: lines not also in progress.log (errors, tracebacks)"
$p = @{}; Get-Content "$o\progress.log" | ForEach-Object { $p[$_] = 1 }
$extra = Get-Content "$o\console.txt" | Where-Object { -not $p.ContainsKey($_) }
"count: $(@($extra).Count)"; $extra

"`n=== newest files under the outdir (when did the workers stop writing?)"
Get-ChildItem $o -Recurse -File | Sort-Object LastWriteTime -Descending | Select-Object -First 8 | ForEach-Object { '{0:HH:mm:ss.fff} {1,8} {2}' -f $_.LastWriteTime, $_.Length, $_.FullName }
"in-flight stage-1 dirs:"
Get-ChildItem "$o\s1" -Directory | ForEach-Object { $n = (Get-ChildItem $_.FullName -Filter *.out).Count; $t = (Get-ChildItem $_.FullName -Filter *.out.tmp).Count; '{0}: {1} finished batches, {2} partial' -f $_.Name, $n, $t }
"done chunks: $((Get-ChildItem "$o\s1" -Filter *.done.json).Count)"

$s = [datetime]'2026-12-05 08:40'; $e = [datetime]'2026-12-05 08:57'
function Show-Log($name, $from, $to, $filter) {
    $ev = Get-WinEvent -FilterHashtable @{LogName = $name; StartTime = $from; EndTime = $to} -ErrorAction SilentlyContinue
    if ($filter) { $ev = $ev | Where-Object $filter }
    "`n=== $name, $($from.ToString('HH:mm'))-$($to.ToString('HH:mm')): $(@($ev).Count) events"
    $ev | Sort-Object TimeCreated | ForEach-Object { $m = ($_.Message -replace '\s+', ' '); '{0:HH:mm:ss.fff} {1} {2} :: {3}' -f $_.TimeCreated, $_.Id, $_.ProviderName, $m.Substring(0, [math]::Min(200, $m.Length)) }
}
Show-Log 'System' $s $e $null
Show-Log 'Application' $s $e $null
Show-Log 'Microsoft-Windows-Resource-Exhaustion-Detector/Operational' ([datetime]'2026-12-05') $e $null
Show-Log 'Microsoft-Windows-Windows Defender/Operational' $s $e $null
"`n=== Application crash events (1000/1001/1002/1026) today"
Get-WinEvent -FilterHashtable @{LogName = 'Application'; StartTime = [datetime]'2026-12-05'; Id = 1000, 1001, 1002, 1026} -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1}' -f $_.TimeCreated, $_.Id }
"(end of list)"
# The decisive log: Windows 11 hands a new console to Windows Terminal ("default terminal"); each WT window is an AppX container.
Show-Log 'Microsoft-Windows-AppModel-Runtime/Admin' ([datetime]'2026-12-05 03:15') ([datetime]'2026-12-05 09:05') { $_.Message -match 'WindowsTerminal' }

"`n=== default terminal setting (HKCU\Console\%%Startup; empty or {0000...} = let Windows decide, which on Win 11 is Windows Terminal)"
Get-ItemProperty 'HKCU:\Console\%%Startup' -ErrorAction SilentlyContinue | Select-Object DelegationConsole, DelegationTerminal | Format-List | Out-String

"=== pending restart indicators (read-only)"
"RebootRequired key: $(Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired')"
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings' -ErrorAction SilentlyContinue | Select-Object ActiveHoursStart, ActiveHoursEnd, SmartActiveHoursState | Format-List | Out-String
Get-ScheduledTask -TaskPath '\Microsoft\Windows\UpdateOrchestrator\' -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -match 'Reboot' } | ForEach-Object { $i = $_ | Get-ScheduledTaskInfo; '{0}: state {1}, next run {2}, last run {3}' -f $_.TaskName, $_.State, $i.NextRunTime, $i.LastRunTime }
