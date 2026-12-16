param(
    [Parameter(Mandatory=$true)][string]$FilePath,
    [Parameter(Mandatory=$false)][string]$Arguments = "",
    [Parameter(Mandatory=$false)][string]$WorkingDirectory = "c:\Users\eljay\Music\Chess Positions",
    [Parameter(Mandatory=$false)][string]$OutFile = "",
    [Parameter(Mandatory=$false)][string]$ErrFile = "",
    [Parameter(Mandatory=$false)][string]$CapLogFile = "c:\Users\eljay\Music\Chess Positions\experiments\044-hybrid-bound\verify_m1_m3_m4\process_cap_audit.log",
    [Parameter(Mandatory=$false)][hashtable]$EnvVars = @{}
)

$ErrorActionPreference = "Stop"

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $FilePath
$psi.Arguments = $Arguments
$psi.WorkingDirectory = $WorkingDirectory
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true

foreach ($k in $EnvVars.Keys) {
    if ($null -eq $EnvVars[$k]) {
        if ($psi.EnvironmentVariables.ContainsKey($k)) {
            $psi.EnvironmentVariables.Remove($k)
        }
    } else {
        $psi.EnvironmentVariables[$k] = [string]$EnvVars[$k]
    }
}

$p = New-Object System.Diagnostics.Process
$p.StartInfo = $psi

$null = $p.Start()
$procId = $p.Id
$capConfirmed = $false
$capLine = ""

try {
    if (-not $p.HasExited) {
        $p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
        $p.ProcessorAffinity = [IntPtr]2
    }
} catch {
    # Process may have exited within microseconds
}

$outTask = $p.StandardOutput.ReadToEndAsync()
$errTask = $p.StandardError.ReadToEndAsync()

Start-Sleep -Milliseconds 30
if (-not $p.HasExited) {
    $gp = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($null -ne $gp) {
        $ts = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffK")
        $capLine = "[$ts] PID=$($gp.Id) Name=$($gp.ProcessName) PriorityClass=$($gp.PriorityClass) ProcessorAffinity=$($gp.ProcessorAffinity) Cmd=`"$FilePath $Arguments`""
        $capConfirmed = ($gp.PriorityClass -eq 'BelowNormal') -and ([int64]$gp.ProcessorAffinity -eq 2)
    }
}

$p.WaitForExit()
$stdout = $outTask.GetAwaiter().GetResult()
$stderr = $errTask.GetAwaiter().GetResult()

if ($capLine -eq "") {
    $ts = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffK")
    $capLine = "[$ts] PID=$procId (exited <30ms after BelowNormal/Affinity=2 set) ExitCode=$($p.ExitCode) Cmd=`"$FilePath $Arguments`""
}

Add-Content -Path $CapLogFile -Value $capLine -Encoding UTF8

if ($OutFile -ne "") {
    [System.IO.File]::WriteAllText($OutFile, $stdout, (New-Object System.Text.UTF8Encoding($false)))
} else {
    if ($stdout.Length -gt 0) { Write-Output $stdout.TrimEnd("`r", "`n") }
}

if ($ErrFile -ne "") {
    [System.IO.File]::WriteAllText($ErrFile, $stderr, (New-Object System.Text.UTF8Encoding($false)))
} else {
    if ($stderr.Length -gt 0) { Write-Error $stderr }
}

if ($p.ExitCode -ne 0) {
    exit $p.ExitCode
}
