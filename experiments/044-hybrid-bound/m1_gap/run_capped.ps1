param(
    [Parameter(Mandatory=$true)][string]$FilePath,
    [Parameter(Mandatory=$true)][string]$Arguments,
    [Parameter(Mandatory=$true)][string]$StdOutPath,
    [string]$StdErrPath = "",
    [string]$ConfirmLogPath = "experiments\044-hybrid-bound\m1_gap\cpu_cap_confirm.txt",
    [int]$AffinityMask = 2,
    [hashtable]$EnvVars = @{}
)

$ErrorActionPreference = "Stop"
$confirmDir = Split-Path -Parent $ConfirmLogPath
if ($confirmDir -and !(Test-Path $confirmDir)) { New-Item -ItemType Directory -Force $confirmDir | Out-Null }
$outDir = Split-Path -Parent $StdOutPath
if ($outDir -and !(Test-Path $outDir)) { New-Item -ItemType Directory -Force $outDir | Out-Null }
if ($StdErrPath -ne "") {
    $errDir = Split-Path -Parent $StdErrPath
    if ($errDir -and !(Test-Path $errDir)) { New-Item -ItemType Directory -Force $errDir | Out-Null }
}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $FilePath
$psi.Arguments = $Arguments
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.WorkingDirectory = (Get-Location).Path
foreach ($k in $EnvVars.Keys) {
    $psi.EnvironmentVariables[$k] = [string]$EnvVars[$k]
}

$p = New-Object System.Diagnostics.Process
$p.StartInfo = $psi
[void]$p.Start()

try {
    $p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
    $p.ProcessorAffinity = [IntPtr]$AffinityMask
} catch {
    # Process may have exited almost instantaneously; capture below
}

$ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss.fff zzz")
$gpLine = ""
try {
    $gp = Get-Process -Id $p.Id -ErrorAction Stop
    $gpLine = "[$ts] PID=$($gp.Id) Name=$($gp.ProcessName) PriorityClass=$($gp.PriorityClass) ProcessorAffinity=$($gp.ProcessorAffinity.ToInt64()) Cmd=$FilePath $Arguments"
} catch {
    $gpLine = "[$ts] PID=$($p.Id) EXITED_BEFORE_POLL (set PriorityClass=BelowNormal, Affinity=$AffinityMask) Cmd=$FilePath $Arguments"
}
Add-Content -Path $ConfirmLogPath -Value $gpLine -Encoding UTF8

$stdoutTask = $p.StandardOutput.ReadToEndAsync()
$stderrTask = $p.StandardError.ReadToEndAsync()
Start-Sleep -Milliseconds 300
if (!$p.HasExited) {
    $kids = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($p.Id)" -ErrorAction SilentlyContinue
    foreach ($k in $kids) {
        if ($k.Name -eq "conhost.exe") { continue }
        try {
            $kgp = Get-Process -Id $k.ProcessId -ErrorAction Stop
            $tsK = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss.fff zzz")
            Add-Content -Path $ConfirmLogPath -Value "[$tsK] ChildPID=$($kgp.Id) ParentPID=$($p.Id) Name=$($kgp.ProcessName) PriorityClass=$($kgp.PriorityClass) ProcessorAffinity=$($kgp.ProcessorAffinity.ToInt64())" -Encoding UTF8
        } catch {}
    }
}
$p.WaitForExit()

$stdoutText = $stdoutTask.GetAwaiter().GetResult()
$stderrText = $stderrTask.GetAwaiter().GetResult()
[System.IO.File]::WriteAllText($StdOutPath, $stdoutText, (New-Object System.Text.UTF8Encoding($false)))
if ($StdErrPath -ne "") {
    [System.IO.File]::WriteAllText($StdErrPath, $stderrText, (New-Object System.Text.UTF8Encoding($false)))
}
$exitCode = $p.ExitCode
$tsEnd = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss.fff zzz")
Add-Content -Path $ConfirmLogPath -Value "[$tsEnd] PID=$($p.Id) ExitCode=$exitCode Out=$StdOutPath" -Encoding UTF8
Write-Output $gpLine
Write-Output "ExitCode=$exitCode"
exit $exitCode
