# Session 6b: a read-only snapshot of the big run while it runs: processes, the runner's own `status`, the phase-1
# chunk rate and time left at several rates, stage-1 thread time per chunk, unusual log lines, and what is using the
# CPU over a short sample. Light: reads files and process counters; starts nothing except the runner's read-only
# `pipeline.py status` (it takes no lock).
# Run (from this folder):
#   powershell -NoProfile -ExecutionPolicy Bypass -File snapshot.ps1 > snapshot_YYYYMMDD_HHMM.txt
param([string]$OutDir = 'D:\tools\runs\big9e8', [int]$SampleSeconds = 60)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$runDir = Join-Path (Split-Path -Parent $here) '018-big-run'
$nChunks = 900
$cores = (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
$now = Get-Date
"snapshot at $($now.ToString('yyyy-MM-dd HH:mm:ss')) (local time, +11:00); outdir $OutDir"
""
"== processes"
$py = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -match 'pipeline\.py run big_run\.json' })
"runner python pids: $(($py | ForEach-Object ProcessId) -join ', ')$(if ($py.Count -eq 0) { 'NONE: the run is not running' })"
$tx = @(Get-Process texelutil -ErrorAction SilentlyContinue)
"texelutil processes: $($tx.Count); priority classes: $(($tx | ForEach-Object { "$($_.PriorityClass)" } | Sort-Object -Unique) -join ', ')"
"last boot: $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyy-MM-dd HH:mm:ss'))"
""
"== runner status (pipeline.py status big_run.json; read-only; its rate includes any stop)"
Push-Location $runDir
& 'D:\tools\venv\Scripts\python.exe' -I pipeline.py status big_run.json | ForEach-Object { "  $_" }
Pop-Location
""
"== phase-1 rate (from progress.log; one 's1 cNNNNNN' line per finished chunk, finished in chunk order)"
$plog = Join-Path $OutDir 'progress.log'
$lines = Get-Content $plog
$rx = '^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) s1 c(\d+): .* (\d+) thread-s$'
$fin = @(foreach ($l in $lines) { if ($l -match $rx) { [pscustomobject]@{ T = [datetime]$matches[1]; C = [int]$matches[2]; S = [int]$matches[3] } } })
$starts = @(foreach ($l in $lines) { if ($l -match '^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) start/resume') { [datetime]$matches[1] } })
"start/resume times: $(($starts | ForEach-Object { $_.ToString('yyyy-MM-dd HH:mm:ss') }) -join ', ')"
$done = $fin.Count
$left = $nChunks - $done
"chunks finished: $done of $nChunks ($left left); last: c$('{0:D6}' -f $fin[-1].C) at $($fin[-1].T.ToString('yyyy-MM-dd HH:mm:ss'))"
function Show-Rate($label, [datetime]$from, [datetime]$to) {
    $n = @($fin | Where-Object { $_.T -gt $from -and $_.T -le $to }).Count
    $h = ($to - $from).TotalHours
    if ($h -le 0 -or $n -eq 0) { "  ${label}: no chunks"; return }
    $r = $n / $h
    $eta = $now.AddHours($left / $r)
    "  ${label}: $n chunks in $([math]::Round($h, 2)) h = $([math]::Round($r, 2)) chunks/h -> phase 1 ends ~$($eta.ToString('ddd yyyy-MM-dd HH:mm')) ($([math]::Round($left / $r, 1)) h)"
}
"rates and the phase-1 end they imply (ESTIMATED: assumes the rate stays as it was in the window):"
Show-Rate 'first start to the stop (03:21:27-08:52:28)' ([datetime]'2026-12-05 03:21:27') ([datetime]'2026-12-05 08:52:28')
Show-Rate 'whole run so far (incl. the 13-min stop)' $starts[0] $now
Show-Rate 'since 09:45 (after the chunks that straddled the stop)' ([datetime]'2026-12-05 09:45:00') $now
Show-Rate 'last 6 h' $now.AddHours(-6) $now
Show-Rate 'last 3 h' $now.AddHours(-3) $now
function Get-Median($xs) { $s = @($xs | Sort-Object); if ($s.Count -eq 0) { return 'n/a' }; $m = [math]::Floor($s.Count / 2); if ($s.Count % 2) { $s[$m] } else { ($s[$m - 1] + $s[$m]) / 2 } }
"stage-1 thread-s per chunk (texel wall time summed over batches; rises when texel waits for the CPU):"
$pre = @($fin | Where-Object { $_.C -le 67 })
$post = @($fin | Where-Object { $_.C -ge 71 })
"  chunks 0-67 (before the stop): median $(Get-Median ($pre | ForEach-Object S)), n = $($pre.Count)"
"  chunks 71+ (after the resume): median $(Get-Median ($post | ForEach-Object S)), n = $($post.Count)"
"  last 12 chunks: $(($fin | Select-Object -Last 12 | ForEach-Object { "c$('{0:D6}' -f $_.C)=$($_.S)" }) -join ' ')"
"gaps of more than 20 min between finished chunks (a slow batch at the head of the queue):"
for ($i = 1; $i -lt $fin.Count; $i++) {
    $g = ($fin[$i].T - $fin[$i - 1].T).TotalMinutes
    if ($g -gt 20) { "  $($fin[$i - 1].T.ToString('HH:mm:ss')) -> $($fin[$i].T.ToString('HH:mm:ss')) ($([math]::Round($g)) min) before c$('{0:D6}' -f $fin[$i].C)" }
}
""
"== unusual lines (progress.log lines that are not start/phase/gen/s1-chunk lines; all of console.txt beyond progress.log)"
$lines | Where-Object { $_ -notmatch ' (gen c\d+ done|s1 c\d+:|start/resume|phase 1:|config|code |binary )' } | ForEach-Object { "  $_" }
$clog = Join-Path $OutDir 'console.txt'
$c = @(Get-Content $clog)
"console.txt: $($c.Count) lines, progress.log: $($lines.Count) lines; console lines not in progress.log: $(@($c | Where-Object { $lines -notcontains $_ }).Count)"
""
"== sign-in task"
$alog = 'D:\tools\runs\big9e8_autostart.log'
if (Test-Path $alog) { Get-Content $alog | ForEach-Object { "  log: $_" } } else { '  no autostart log' }
$task = Get-ScheduledTask -TaskName 'ChessPositions big run - resume at sign-in' -ErrorAction SilentlyContinue
"  task state: $(if ($task) { $task.State } else { 'NOT REGISTERED' })"
""
"== CPU use over about $SampleSeconds s ($cores logical processors; shares of the whole CPU)"
function Get-Snap { Get-Process | Where-Object { $_.CPU -ne $null -and $_.ProcessName -ne 'Idle' } | Select-Object Id, ProcessName, CPU }
$a = Get-Snap; $t0 = Get-Date
$ctr = $null
try { $ctr = Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples $SampleSeconds -ErrorAction Stop } catch { Start-Sleep -Seconds $SampleSeconds }
$b = Get-Snap; $sec = ((Get-Date) - $t0).TotalSeconds
$d = foreach ($p in $b) { $q = $a | Where-Object Id -eq $p.Id; if ($q) { [pscustomobject]@{ Name = $p.ProcessName; Pct = 100 * ($p.CPU - $q.CPU) / $sec / $cores } } }
$byName = $d | Group-Object Name | ForEach-Object { [pscustomobject]@{ Name = $_.Name; Pct = ($_.Group | Measure-Object Pct -Sum).Sum } } | Sort-Object Pct -Descending
$others = ($byName | Where-Object Name -ne 'texelutil' | Measure-Object Pct -Sum).Sum
if ($ctr) {
    $total = ($ctr.CounterSamples | Measure-Object CookedValue -Average).Average
    "total CPU busy (performance counter, mean of $($ctr.CounterSamples.Count) samples): $([math]::Round($total, 1))%"
    "all processes other than texel (alive for the whole sample): $([math]::Round($others, 1))%"
    "texel, estimated as total minus the others (texel processes live one batch each, so most are missed by the"
    "per-process method): $([math]::Round([math]::Max(0, $total - $others), 1))%, i.e. about $([math]::Round([math]::Max(0, $total - $others) * $cores / 100, 1)) of $cores threads"
    "idle: $([math]::Round(100 - $total, 1))%"
} else { "performance counter not available; per-process shares only" }
"largest users other than texel:"
$byName | Where-Object Name -ne 'texelutil' | Select-Object -First 5 | ForEach-Object { "  $($_.Name): $([math]::Round($_.Pct, 1))%" }
"free RAM: $([math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1)) GB; free on D: $([math]::Round((Get-PSDrive D).Free / 1GB)) GB"
"snapshot end: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
