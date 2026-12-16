param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [string]$CmdArgs = "",
    [string]$OutFile = "",
    [string]$LogFile = "experiments\044-hybrid-bound\m2_exact\cpu_cap_verification.log",
    [int]$AffinityMask = 1,
    [string]$Label = ""
)

$ErrorActionPreference = "Stop"

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $Exe
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.Arguments = $CmdArgs

$p = New-Object System.Diagnostics.Process
$p.StartInfo = $psi
[void]$p.Start()

$procId = $p.Id
$capApplied = $false
$gpSnapshot = ""
try {
    $p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
    $p.ProcessorAffinity = [IntPtr]$AffinityMask
    $capApplied = $true
    $gp = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($null -ne $gp) {
        $gpSnapshot = "PID=$($gp.Id) Name=$($gp.ProcessName) PriorityClass=$($gp.PriorityClass) ProcessorAffinity=$($gp.ProcessorAffinity)"
    } else {
        $gpSnapshot = "PID=$procId exited_before_GetProcess_snapshot (PriorityClass=BelowNormal Affinity=$AffinityMask set)"
    }
} catch {
    $gpSnapshot = "PID=$procId exited_during_cap: $($_.Exception.Message)"
}

# Read stdout & stderr asynchronously to prevent pipe deadlock
$stdoutTask = $p.StandardOutput.ReadToEndAsync()
$stderrTask = $p.StandardError.ReadToEndAsync()

# If still running after 150ms, take a live mid-run Get-Process check as well
if (-not $p.HasExited) {
    Start-Sleep -Milliseconds 150
    $gp2 = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($null -ne $gp2) {
        $gpSnapshot = "LIVE_CHECK PID=$($gp2.Id) Name=$($gp2.ProcessName) PriorityClass=$($gp2.PriorityClass) ProcessorAffinity=$($gp2.ProcessorAffinity)"
    }
}

$p.WaitForExit()
$stdout = $stdoutTask.Result
$stderr = $stderrTask.Result
$rc = $p.ExitCode

$ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss zzz")
$tag = if ($Label -ne "") { $Label } else { [System.IO.Path]::GetFileName($Exe) }
$logDir = Split-Path -Parent $LogFile
if ($logDir -and -not (Test-Path $logDir)) { New-Item -ItemType Directory -Force $logDir | Out-Null }
Add-Content -Path $LogFile -Value "[$ts] [$tag] rc=$rc $gpSnapshot | cmd=$Exe $($psi.Arguments)" -Encoding UTF8

if ($OutFile -ne "") {
    $outDir = Split-Path -Parent $OutFile
    if ($outDir -and -not (Test-Path $outDir)) { New-Item -ItemType Directory -Force $outDir | Out-Null }
    $combined = $stdout
    if ($stderr -ne "") { $combined += "`n[STDERR]`n" + $stderr }
    [System.IO.File]::WriteAllText($OutFile, $combined, [System.Text.UTF8Encoding]::new($false))
} else {
    if ($stdout -ne "") { Write-Output $stdout }
    if ($stderr -ne "") { [Console]::Error.WriteLine($stderr) }
}

exit $rc
