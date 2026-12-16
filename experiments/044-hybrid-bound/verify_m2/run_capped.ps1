param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$false)][string[]]$ArgList = @(),
    [Parameter(Mandatory=$false)][string]$OutFile = "",
    [Parameter(Mandatory=$false)][string]$WorkDir = "c:\Users\eljay\Music\Chess Positions",
    [Parameter(Mandatory=$false)][int]$AffinityMask = 1,
    [Parameter(Mandatory=$false)][string]$AuditLog = "c:\Users\eljay\Music\Chess Positions\experiments\044-hybrid-bound\verify_m2\process_cap_audit.log"
)

$ErrorActionPreference = "Stop"
if ($AffinityMask -ne 1 -and $AffinityMask -ne 2) {
    throw "Forbidden AffinityMask=$AffinityMask (must be 1 or 2 inside swarm 0x3 budget)"
}

# Ensure scratch dir exists on D:
if (-not (Test-Path "D:\tools\tmp\044\v_m2")) {
    New-Item -ItemType Directory -Path "D:\tools\tmp\044\v_m2" -Force | Out-Null
}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $Exe
# Quote arguments safely for Windows CreateProcess
$escapedArgs = foreach ($a in $ArgList) {
    if ($a -match '[\s"]') {
        '"' + ($a -replace '"', '\"') + '"'
    } else {
        $a
    }
}
$psi.Arguments = ($escapedArgs -join " ")
$psi.WorkingDirectory = $WorkDir
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"] = "1"
$psi.EnvironmentVariables["PATH"] = "D:\tools\winlibs\mingw64\bin;" + $env:PATH

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$p = New-Object System.Diagnostics.Process
$p.StartInfo = $psi

if (-not $p.Start()) {
    throw "Failed to start process: $Exe"
}

$procId = $p.Id
$gpConfirm = "PROCESS_EXITED_IMMEDIATELY"
try {
    $p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
    $p.ProcessorAffinity = [IntPtr]$AffinityMask
    $gp = Get-Process -Id $procId -ErrorAction Stop
    $gpConfirm = ("PID={0} Name={1} PriorityClass={2} ProcessorAffinity=0x{3:X} ({3})" -f $gp.Id, $gp.ProcessName, $gp.PriorityClass, [int64]$gp.ProcessorAffinity)
    if ($gp.PriorityClass -ne [System.Diagnostics.ProcessPriorityClass]::BelowNormal -or ([int64]$gp.ProcessorAffinity) -ne $AffinityMask) {
        $p.Kill()
        throw "Cap verification FAILED: $gpConfirm"
    }
} catch {
    if (-not $p.HasExited) {
        throw $_
    }
}

$stdoutTask = $p.StandardOutput.ReadToEndAsync()
$stderrTask = $p.StandardError.ReadToEndAsync()
$p.WaitForExit()
$sw.Stop()

$stdout = $stdoutTask.Result
$stderr = $stderrTask.Result
$exitCode = $p.ExitCode
$ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss.fff K")

$auditLine = "[$ts] $gpConfirm | Elapsed=$([math]::Round($sw.Elapsed.TotalSeconds, 3))s | ExitCode=$exitCode | Cmd=$Exe $($psi.Arguments)"
for ($rt = 0; $rt -lt 5; $rt++) {
    try { Add-Content -Path $AuditLog -Value $auditLine -Encoding UTF8; break }
    catch { Start-Sleep -Milliseconds 120 }
}

Write-Host "[CAP-CHECK] $auditLine"
if ($OutFile -ne "") {
    $combined = $stdout
    if ($stderr.Length -gt 0) {
        $combined = $combined + "`n--- STDERR ---`n" + $stderr
    }
    [System.IO.File]::WriteAllText($OutFile, $combined, (New-Object System.Text.UTF8Encoding($false)))
}
if ($stdout.Length -gt 0) {
    Write-Host $stdout -NoNewline
}
if ($stderr.Length -gt 0) {
    Write-Host $stderr -NoNewline
}
exit $exitCode
