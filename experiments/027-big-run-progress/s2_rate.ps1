# Read-only stage-2 (phase 3) progress for the big run. Safe while the run goes: it only reads files.
# Usage (from this folder):
#   powershell -NoProfile -ExecutionPolicy Bypass -File s2_rate.ps1 > s2_YYYYMMDD_HHMM.txt
# A batch is finished when its folder has meta.json ({"rc", "seconds", "n"}), written by pipeline.py.
param([string]$OutDir = 'D:\tools\runs\big9e8')

$ErrorActionPreference = 'Stop'
$now = Get-Date
$batches = Join-Path $OutDir 's2\batches'
"stage-2 check at {0:yyyy-MM-dd HH:mm:ss} (local time); outdir {1}" -f $now, $OutDir

$log = Join-Path $OutDir 'progress.log'
$p3 = Select-String -Path $log -Pattern 'phase 3 \(stage 2\)' | Select-Object -First 1
$p2 = Select-String -Path $log -Pattern 'phase 2: selected' | Select-Object -First 1
if ($p2) { "progress.log: " + $p2.Line }
if ($p3) { "progress.log: " + $p3.Line }
$later = Select-String -Path $log -Pattern 'phase (3|4|5|6)|stage 2:|retry|fallback|complete' | Where-Object { $_.LineNumber -gt $p3.LineNumber }
if ($later) { "later phase/stage-2 lines in progress.log:"; $later | ForEach-Object { "  " + $_.Line } }
if (-not $p3) { "stage 2 has not started"; return }
$start = [datetime]::ParseExact($p3.Line.Substring(0, 19), 'yyyy-MM-dd HH:mm:ss', $null)

$dirs = Get-ChildItem $batches -Directory
$meta = foreach ($d in $dirs) {
    $mf = Join-Path $d.FullName 'meta.json'
    if (Test-Path $mf) {
        $o = Get-Content $mf -Raw | ConvertFrom-Json
        [pscustomobject]@{ b = $d.Name; rc = "$($o.rc)"; s = [double]$o.seconds; n = [int]$o.n; t = (Get-Item $mf).LastWriteTime }
    }
}
$meta = @($meta)
$total = $dirs.Count
$done = $meta.Count
$posDone = ($meta | Measure-Object n -Sum).Sum
$elapsed = ($now - $start).TotalHours
""
"batches finished: {0} of {1} ({2:N1}%); positions in them: {3}" -f $done, $total, (100.0 * $done / $total), $posDone
"rc values: " + (($meta | Group-Object rc | ForEach-Object { "$($_.Name) x$($_.Count)" }) -join ', ')
$s = $meta.s | Sort-Object
if ($s.Count -gt 0) {
    "batch seconds (finished batches only, so biased low while long batches run): mean {0:N1}, median {1:N1}, max {2:N1}; per position {3:N1}" -f ($s | Measure-Object -Average).Average, $s[[int]($s.Count / 2)], $s[-1], (($s | Measure-Object -Sum).Sum / [math]::Max(1, $posDone))
}
"rates and the stage-2 end they imply (ESTIMATED: assumes the rate stays as it was in the window):"
$windows = @(@{ name = "since stage 2 started ($($start.ToString('ddd HH:mm')))"; from = $start }, @{ name = 'last 6 h'; from = $now.AddHours(-6) }, @{ name = 'last 3 h'; from = $now.AddHours(-3) }, @{ name = 'last 1 h'; from = $now.AddHours(-1) })
foreach ($w in $windows) {
    $from = if ($w.from -lt $start) { $start } else { $w.from }
    $h = ($now - $from).TotalHours
    if ($h -le 0.05) { continue }
    $k = @($meta | Where-Object { $_.t -ge $from }).Count
    $r = $k / $h
    if ($r -gt 0) {
        $left = ($total - $done) / $r
        "  {0}: {1} batches in {2:N2} h = {3:N0} batches/h -> stage 2 ends ~{4:ddd yyyy-MM-dd HH:mm} ({5:N1} h)" -f $w.name, $k, $h, $r, $now.AddHours($left), $left
    }
}
"finished batches per hour:"
$meta | Group-Object { $_.t.ToString('MM-dd HH:00') } | Sort-Object Name | ForEach-Object { "  {0}  {1}" -f $_.Name, $_.Count }

$running = foreach ($d in $dirs) {
    if (-not (Test-Path (Join-Path $d.FullName 'meta.json'))) {
        $fs = Get-ChildItem $d.FullName -File | Where-Object Name -ne 'in.txt'
        if ($fs) { [pscustomobject]@{ b = $d.Name; first = ($fs | Measure-Object LastWriteTime -Minimum).Minimum; files = $fs.Count } }
    }
}
$running = @($running)
""
"batches running now (have outputs, no meta.json): {0}" -f $running.Count
$running | Sort-Object first | ForEach-Object { "  {0}: running about {1:N0} min (first output {2:HH:mm:ss}), {3} files" -f $_.b, ($now - $_.first).TotalMinutes, $_.first, $_.files }
"longest finished batches:"
$meta | Sort-Object s -Descending | Select-Object -First 5 | ForEach-Object { "  {0}: {1:N0} s, n = {2}, rc {3}, finished {4:HH:mm:ss}" -f $_.b, $_.s, $_.n, $_.rc, $_.t }
"check end: {0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date)
