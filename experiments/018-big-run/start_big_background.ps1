# Start or resume the big run in the background, with NO window (session 6b).
# Why: on Windows 11 a console program started without a window is handed to Windows Terminal, which opens a window;
# closing that window ends every process in it (that is how the first start stopped at 08:52 on 2026-12-05, see
# experiments/026-big-run-stop). Here the run is created through WMI with a hidden console window: nothing to close,
# and it does not depend on any terminal, Claude session or scheduled task staying open (a WMI-created process is in no
# job object). It stops only on a restart, a sign-out, or stop_big.cmd. Resuming is always safe: finished work is kept,
# and a lock refuses a second runner.
#   -LogFile <path>  also append every message, time-stamped, to this file (used by the sign-in task, which has no
#                    console; see autostart_install.ps1)
#   -StandIn         test mode: start a harmless 8-second stand-in (cmd + ping) the same way instead of the run, and
#                    skip the already-running / finished checks (used to test the scheduled task end to end)
#   -OutDir <path>   the run's output folder, only read for the "finished" check (default D:\tools\runs\big9e8; another
#                    value is for testing that check)
param([string]$LogFile = '', [switch]$StandIn, [string]$OutDir = 'D:\tools\runs\big9e8')
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$outdir = $OutDir
function Say($msg) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg"
    $line
    if ($LogFile) { Add-Content -Path $LogFile -Value $line -Encoding UTF8 }
}
if ($StandIn) {
    $cmdline = 'cmd.exe /c ping -n 8 127.0.0.1 >nul'
} else {
    $plog = Join-Path $outdir 'progress.log'
    if ((Test-Path $plog) -and (Select-String -Path $plog -Pattern 'all phases complete' -SimpleMatch -Quiet)) {
        Say "The big run has finished ('all phases complete' in $plog). Nothing started. (To re-run its last phases on purpose, use run_big.cmd.)"
        exit 0
    }
    $running = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
        Where-Object { $_.CommandLine -match 'pipeline\.py run big_run\.json' }
    if ($running) {
        Say "The big run is already running (python pid $(($running | ForEach-Object ProcessId) -join ', ')). Nothing started."
        exit 0
    }
    $cmdline = "cmd.exe /c `"`"$here\run_big.cmd`" detached`""
}
$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = $cmdline; CurrentDirectory = $here; ProcessStartupInformation = $si }
if ($r.ReturnValue -ne 0) {
    Say "Could not start (Win32_Process.Create returned $($r.ReturnValue)). Command: $cmdline"
    exit 1
}
if ($StandIn) {
    Say "Stand-in started (cmd pid $($r.ProcessId)). Command: $cmdline"
    exit 0
}
Say "Started the big run in the background (cmd pid $($r.ProcessId)). Command: $cmdline"
"It has no window. Watch it with status.cmd or $outdir\progress.log; stop it with stop_big.cmd."
