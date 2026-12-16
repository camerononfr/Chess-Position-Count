<#
.SYNOPSIS
  Resumable multi-thread post-run shard runner for Experiment 045 (|R_3|, |R_0B|, and full --b2 off |R_2| gate).
.DESCRIPTION
  Executes all 176 balanced shards in manifest.json (64 case 000 shards + 112 other31 subcase shards)
  using out-of-tree binary D:\tools\builds\twoking045\twoking_counter.exe with atomic per-shard JSON
  checkpoints (resume-safe: already-valid JSON checkpoints are skipped automatically).
  NOTE: Run with -Threads 12 ONLY AFTER big9e8 has finished! While big9e8 is running, smoke-test
  strictly with -Threads 1 -UseCappedSlot A.
#>
param(
    [ValidateSet("r3_full", "r0b_full", "b2off_gate", "smoke")]
    [string]$Mode = "r3_full",
    [int]$Threads = 12,
    [string]$ManifestPath = "experiments\045-two-king\post_run_job\manifest.json",
    [string]$CkptDir = "D:\tools\runs\twoking045_ckpt",
    [string]$ExePath = "D:\tools\builds\twoking045\twoking_counter.exe",
    [string]$PythonExe = "D:\tools\venv\Scripts\python.exe",
    [string]$OutJson = "experiments\045-two-king\post_run_job\final_r3_exact_counts.json",
    [string]$UseCappedSlot = "",
    [string]$CapLogFile = "experiments\045-two-king\counter\cpu_cap_verification.log",
    [int]$MaxUnits = 0
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $ExePath)) {
    throw "Binary not found at $ExePath. Compile experiments\045-two-king\counter\twoking_counter.cpp out-of-tree first!"
}
if (-not (Test-Path $ManifestPath)) {
    throw "Manifest not found at $ManifestPath. Run build_manifest.py first!"
}

$man = Get-Content $ManifestPath -Raw | ConvertFrom-Json
$b2Flag = if ($Mode -eq "b2off_gate") { "off" } else { "on" }
$b2Tag = if ($Mode -eq "b2off_gate") { "b2off" } else { "b2on" }
$c000RayFlag = if ($Mode -eq "r0b_full") { "off" } else { "on" }
$c000Sub = if ($Mode -eq "r0b_full") { "case000_nonray" } else { "case000_ray" }

$c000Dir = Join-Path $CkptDir "${c000Sub}_${b2Tag}"
$othDir  = Join-Path $CkptDir "other31_${b2Tag}"
New-Item -ItemType Directory -Force -Path $c000Dir | Out-Null
New-Item -ItemType Directory -Force -Path $othDir  | Out-Null

$queue = New-Object System.Collections.Generic.List[object]

# Queue other31 shards first (fast castling subcases validate early!), then case000 shards
foreach ($u in $man.other31_shards) {
    $outPath = Join-Path $othDir ($u.unit_id + ".json")
    if (Test-Path $outPath) { continue }
    $cmdArgs = "--subcase-shard $($u.wc) $($u.bc) $($u.fixp) $($u.shard_id) $($u.total_shards) --b2 $b2Flag --ma on --out `"$outPath`""
    $queue.Add([PSCustomObject]@{ UnitId = $u.unit_id; OutPath = $outPath; Args = $cmdArgs })
}
foreach ($u in $man.case000_shards) {
    $outPath = Join-Path $c000Dir ($u.unit_id + ".json")
    if (Test-Path $outPath) { continue }
    $cmdArgs = "--shard $($u.shard_id) $($u.total_shards) --ray $c000RayFlag --b2 $b2Flag --ma on --out `"$outPath`""
    $queue.Add([PSCustomObject]@{ UnitId = $u.unit_id; OutPath = $outPath; Args = $cmdArgs })
}

if ($MaxUnits -gt 0 -and $queue.Count -gt $MaxUnits) {
    $trimmed = New-Object System.Collections.Generic.List[object]
    for ($i = 0; $i -lt $MaxUnits; $i++) { $trimmed.Add($queue[$i]) }
    $queue = $trimmed
}

Write-Host "[run_full_045] Mode=$Mode Threads=$Threads Pending=$($queue.Count)/$($man.total_units) CkptDir=$CkptDir"

if ($UseCappedSlot -ne "") {
    if ($Threads -ne 1) { throw "When -UseCappedSlot is set, -Threads must be 1!" }
    foreach ($item in $queue) {
        Write-Host "[run_full_045] (Capped Slot $UseCappedSlot) Running $($item.UnitId) ..."
        & "experiments\045-two-king\run_capped.ps1" `
            -Slot $UseCappedSlot -Exe $ExePath -CmdArgs $item.Args -LogFile $CapLogFile -Label "postjob_$($item.UnitId)"
        if ($LASTEXITCODE -ne 0) { throw "Unit $($item.UnitId) failed with exit code $LASTEXITCODE" }
    }
} else {
    # Native multi-thread pool using Start-Process (BelowNormal priority so workstation stays responsive)
    $active = New-Object System.Collections.Generic.List[object]
    $idx = 0
    $done = 0
    $total = $queue.Count
    $t0 = Get-Date

    while ($idx -lt $total -or $active.Count -gt 0) {
        while ($active.Count -lt $Threads -and $idx -lt $total) {
            $item = $queue[$idx]
            $idx++
            $p = Start-Process -FilePath $ExePath -ArgumentList $item.Args -NoNewWindow -PassThru
            try { $p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal } catch {}
            $active.Add([PSCustomObject]@{ Proc = $p; UnitId = $item.UnitId; OutPath = $item.OutPath })
        }
        Start-Sleep -Milliseconds 500
        for ($i = $active.Count - 1; $i -ge 0; $i--) {
            if ($active[$i].Proc.HasExited) {
                $rc = $active[$i].Proc.ExitCode
                $uid = $active[$i].UnitId
                if ($rc -ne 0) {
                    foreach ($rem in $active) { try { Stop-Process -Id $rem.Proc.Id -Force -ErrorAction SilentlyContinue } catch {} }
                    throw "Shard $uid failed with exit code $rc!"
                }
                if (-not (Test-Path $active[$i].OutPath)) {
                    throw "Shard $uid exited 0 but checkpoint $($active[$i].OutPath) missing!"
                }
                $done++
                $el = ((Get-Date) - $t0).TotalSeconds
                Write-Host ("[run_full_045] [{0}/{1}] DONE {2} (elapsed={3:N1}s)" -f $done, $total, $uid, $el)
                $active.RemoveAt($i)
            }
        }
    }
}

Write-Host "[run_full_045] Running merge_045.py ..."
if ($UseCappedSlot -ne "") {
    $mArgs = "-B -I `"experiments\045-two-king\post_run_job\merge_045.py`" --manifest `"$ManifestPath`" --ckpt-dir `"$CkptDir`" --mode $Mode --out `"$OutJson`""
    & "experiments\045-two-king\run_capped.ps1" `
        -Slot $UseCappedSlot -Exe $PythonExe -CmdArgs $mArgs -LogFile $CapLogFile -Label "postjob_merge_$Mode"
    if ($LASTEXITCODE -ne 0) { throw "merge_045.py failed with rc=$LASTEXITCODE" }
} else {
    & $PythonExe -B -I "experiments\045-two-king\post_run_job\merge_045.py" --manifest $ManifestPath --ckpt-dir $CkptDir --mode $Mode --out $OutJson
    if ($LASTEXITCODE -ne 0) { throw "merge_045.py failed with rc=$LASTEXITCODE" }
}
Write-Host "[run_full_045] COMPLETE."
