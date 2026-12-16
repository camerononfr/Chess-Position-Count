# Session 6b: test the sign-in task end to end without touching the big run.
# Part A registers a temporary copy of the task whose launcher runs in -StandIn mode (a harmless 8-second cmd + ping
# started exactly like the run: WMI, hidden console), starts it on demand, checks that the stand-in started with no
# window, outside any job object (so the task cannot kill it), and outlived the task; then deletes the temporary task.
# Part B registers the real task and starts it on demand while the run is going: it must log "already running", start
# nothing, open no window, and leave the run's processes unchanged.
# The sign-in trigger itself is not exercised (that needs a sign-out, which would stop the run).
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File test_autostart.ps1 > test_autostart_output.txt
$inst = 'C:\Users\eljay\Music\Chess Positions\experiments\018-big-run\autostart_install.ps1'
Add-Type -Namespace W -Name U -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern System.IntPtr OpenProcess(uint a, bool i, int pid);
[DllImport("kernel32.dll")] public static extern bool IsProcessInJob(System.IntPtr p, System.IntPtr j, out bool r);
[DllImport("kernel32.dll")] public static extern bool CloseHandle(System.IntPtr h);
'@
function In-Job($procId) { $h = [W.U]::OpenProcess(0x1000, $false, $procId); $b = $false; [void][W.U]::IsProcessInJob($h, [IntPtr]::Zero, [ref]$b); [void][W.U]::CloseHandle($h); $b }
function WT-Events($since) { @(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-AppModel-Runtime/Admin'; StartTime = $since } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'WindowsTerminal' }).Count }
function Wait-TaskDone($name, $since) {
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 1
        $info = Get-ScheduledTaskInfo -TaskName $name
        if ($info.LastRunTime -ge $since.AddSeconds(-1) -and (Get-ScheduledTask -TaskName $name).State -ne 'Running') { return $info }
    }
    return $info
}
"test start: $(Get-Date -Format o)"

"`n=== Part A: temporary task in stand-in mode"
$testName = 'ChessPositions big run - autostart TEST'
$testLog = 'D:\tools\tmp\s6\autostart_test.log'
Remove-Item $testLog -ErrorAction SilentlyContinue
& powershell -NoProfile -ExecutionPolicy Bypass -File $inst -TaskName $testName -LogFile $testLog -StandIn
$t0 = Get-Date
Start-ScheduledTask -TaskName $testName
$pidStandIn = $null
for ($i = 0; $i -lt 30 -and -not $pidStandIn; $i++) {
    Start-Sleep -Milliseconds 500
    if (Test-Path $testLog) { $m = Select-String -Path $testLog -Pattern 'cmd pid (\d+)'; if ($m) { $pidStandIn = [int]$m.Matches[0].Groups[1].Value } }
}
"stand-in pid from the task's log: $pidStandIn"
if ($pidStandIn) {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId = $pidStandIn"
    "stand-in: $($p.Name) session $($p.SessionId) in-job $(In-Job $pidStandIn) parent $((Get-CimInstance Win32_Process -Filter "ProcessId = $($p.ParentProcessId)").Name)"
    Get-CimInstance Win32_Process -Filter "ParentProcessId = $pidStandIn" | ForEach-Object {
        $gp = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
        "  child: $($_.Name) pid $($_.ProcessId) main-window $(if ($gp) { $gp.MainWindowHandle } else { 'gone' })" }
}
$info = Wait-TaskDone $testName $t0
"task finished: state $((Get-ScheduledTask -TaskName $testName).State), last run $($info.LastRunTime), result 0x$('{0:X}' -f $info.LastTaskResult)"
"stand-in still running after the task finished: $([bool](Get-Process -Id $pidStandIn -ErrorAction SilentlyContinue))"
"Windows Terminal events since the task started: $(WT-Events $t0)"
"task log:"; Get-Content $testLog | ForEach-Object { "  $_" }
Unregister-ScheduledTask -TaskName $testName -Confirm:$false
"temporary task removed: $(-not (Get-ScheduledTask -TaskName $testName -ErrorAction SilentlyContinue))"

"`n=== Part B: the real task, started on demand while the run is going"
$runBefore = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -match 'pipeline\.py run big_run\.json' } | ForEach-Object ProcessId | Sort-Object
"run python pids before: $($runBefore -join ', ')"
& powershell -NoProfile -ExecutionPolicy Bypass -File $inst
$realName = 'ChessPositions big run - resume at sign-in'
$realLog = 'D:\tools\runs\big9e8_autostart.log'
$n0 = if (Test-Path $realLog) { @(Get-Content $realLog).Count } else { 0 }
$t1 = Get-Date
Start-ScheduledTask -TaskName $realName
$info = Wait-TaskDone $realName $t1
"task finished: state $((Get-ScheduledTask -TaskName $realName).State), last run $($info.LastRunTime), result 0x$('{0:X}' -f $info.LastTaskResult)"
"new log lines:"; Get-Content $realLog | Select-Object -Skip $n0 | ForEach-Object { "  $_" }
$runAfter = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -match 'pipeline\.py run big_run\.json' } | ForEach-Object ProcessId | Sort-Object
"run python pids after: $($runAfter -join ', '); unchanged: $(($runBefore -join ',') -eq ($runAfter -join ','))"
"Windows Terminal events since the task started: $(WT-Events $t1)"
"texel workers: $(@(Get-Process texelutil -ErrorAction SilentlyContinue).Count)"
"test end: $(Get-Date -Format o)"
