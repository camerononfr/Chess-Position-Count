<#
.SYNOPSIS
    Clean-room post-run independent verification runner for Experiment 045 (Two-King Rule B2).
.DESCRIPTION
    Run ONLY AFTER big9e8 finishes (or pass -CappedSlot B to run single-threaded under BelowNormal cap).
    Compiles the independent clean-room C++20 counter (verify_exact/clean_twoking_fast.cpp) out-of-tree
    under D:\tools\tmp\045\v_exact\, runs orthogonal verification slices/shards (including full --b2 off
    |R_2| reproduction and --b2 on spot-check shards + full s_k=a1/h1 symmetry), and invokes
    verify_exact/compare_045_exact.py for 0-digit reconciliation against the main post_run_job results.
.EXAMPLE
    # Post-big9e8 fast spot-check verification (parallel across 6 independent shard workers):
    powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\verify_exact\verify_post_run_clean.ps1 -Mode SpotCheck -Threads 6

    # Post-big9e8 full clean-room --b2 off |R_2| gate + full s_k=a1/h1 exact 8-ray verification:
    powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\verify_exact\verify_post_run_clean.ps1 -Mode FullM2AndFamilies -Threads 6
#>
param(
    [ValidateSet("SpotCheck", "FullM2AndFamilies", "FullExact")]
    [string]$Mode = "SpotCheck",

    [int]$Threads = 4,

    [ValidateSet("", "A", "B")]
    [string]$CappedSlot = "",

    [string]$ScratchDir = "D:\tools\tmp\045\v_exact",
    [string]$GppPath = "D:\tools\winlibs\mingw64\bin\g++.exe",
    [string]$PythonPath = "D:\tools\venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$VerifyDir = $PSScriptRoot
$OutDir = Join-Path $VerifyDir "post_run_verify_outputs"
New-Item -ItemType Directory -Force -Path $ScratchDir | Out-Null
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$SrcCpp = Join-Path $VerifyDir "clean_twoking_fast.cpp"
$BinExe = Join-Path $ScratchDir "clean_twoking_fast.exe"
$RunCapped = Join-Path $RepoRoot "experiments\045-two-king\run_capped.ps1"
$CapLog = Join-Path $VerifyDir "cpu_cap_verification.log"

Write-Host "[verify_post_run_clean] Mode=$Mode Threads=$Threads CappedSlot='$CappedSlot'"
Write-Host "[verify_post_run_clean] Compiling clean-room C++20 counter -> $BinExe"

$CompileArgs = "-O3 -std=c++20 -Wall -Wextra -static -o `"$BinExe`" `"$SrcCpp`""
if ($CappedSlot -ne "") {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $RunCapped `
        -Slot $CappedSlot -Exe $GppPath -CmdArgs $CompileArgs `
        -OutFile (Join-Path $OutDir "build_post_run_clean.txt") -MergeStderr `
        -LogFile $CapLog -Label "postrun-clean-build"
    if ($LASTEXITCODE -ne 0) { throw "Clean-room compile failed (rc=$LASTEXITCODE)" }
} else {
    $p = Start-Process -FilePath $GppPath -ArgumentList $CompileArgs -NoNewWindow -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Clean-room compile failed (rc=$($p.ExitCode))" }
}

function Invoke-CleanTask {
    param([string]$Label, [string]$CmdArgs, [string]$OutPath)
    if ($CappedSlot -ne "") {
        & powershell -NoProfile -ExecutionPolicy Bypass -File $RunCapped `
            -Slot $CappedSlot -Exe $BinExe -CmdArgs $CmdArgs `
            -OutFile $OutPath -MergeStderr -LogFile $CapLog -Label $Label
        if ($LASTEXITCODE -ne 0) { throw "Clean task $Label failed (rc=$LASTEXITCODE)" }
    } else {
        Write-Host "  [RUN] $Label : $CmdArgs -> $OutPath"
        $p = Start-Process -FilePath $BinExe -ArgumentList $CmdArgs `
            -RedirectStandardOutput $OutPath -NoNewWindow -Wait -PassThru
        if ($p.ExitCode -ne 0) { throw "Clean task $Label failed (rc=$($p.ExitCode))" }
    }
}

# Build job list for chosen mode
$Jobs = @()
if ($Mode -eq "SpotCheck") {
    # Stratified independent clean-room spot-checks across canonical 1,806 pairs:
    # shard ranges spanning corner (a1), edge (b1/a4), interior (c3/d4) + all 9 fixed-king castling + 8 fixed-attacker edges
    $Jobs += @{ Label = "clean_edges_castling9"; Args = "--mode edges"; Out = (Join-Path $OutDir "clean_edges_castling9.txt") }
    $Jobs += @{ Label = "clean_shard_0_15_r3"; Args = "--mode shard --pair-start 0 --pair-end 15 --b2 on --rays on"; Out = (Join-Path $OutDir "clean_shard_0_15_r3.txt") }
    $Jobs += @{ Label = "clean_shard_60_72_r3"; Args = "--mode shard --pair-start 60 --pair-end 72 --b2 on --rays on"; Out = (Join-Path $OutDir "clean_shard_60_72_r3.txt") }
    $Jobs += @{ Label = "clean_shard_500_510_r3"; Args = "--mode shard --pair-start 500 --pair-end 510 --b2 on --rays on"; Out = (Join-Path $OutDir "clean_shard_500_510_r3.txt") }
    $Jobs += @{ Label = "clean_shard_1790_1806_r3"; Args = "--mode shard --pair-start 1790 --pair-end 1806 --b2 on --rays on"; Out = (Join-Path $OutDir "clean_shard_1790_1806_r3.txt") }
} elseif ($Mode -eq "FullM2AndFamilies") {
    # Full clean-room --b2 off reproduction + full s_k=a1 & direct mirror s_k=h1 exact 8-ray families
    $Jobs += @{ Label = "clean_m2_all32_b2off_r2"; Args = "--mode all32 --b2 off --rays on"; Out = (Join-Path $OutDir "clean_m2_all32_b2off_r2.txt") }
    $Jobs += @{ Label = "clean_family_a1_b2on_r3"; Args = "--mode family_on --sk a1 --rays on"; Out = (Join-Path $OutDir "clean_family_a1_b2on_r3.txt") }
    $Jobs += @{ Label = "clean_family_h1_b2on_r3"; Args = "--mode family_on --sk h1 --rays on"; Out = (Join-Path $OutDir "clean_family_h1_b2on_r3.txt") }
} elseif ($Mode -eq "FullExact") {
    # Full independent clean-room exact |R_3| (all 1,806 canonical pairs in 36 shards + other 31)
    $Jobs += @{ Label = "clean_other31_b2on"; Args = "--mode other31 --b2 on --rays off"; Out = (Join-Path $OutDir "clean_other31_b2on.txt") }
    $Step = 50
    for ($s = 0; $s -lt 1806; $s += $Step) {
        $e = [Math]::Min(1806, $s + $Step)
        $Jobs += @{
            Label = ("clean_shard_{0:D4}_{1:D4}_r3" -f $s, $e)
            Args = "--mode shard --pair-start $s --pair-end $e --b2 on --rays on"
            Out = (Join-Path $OutDir ("clean_shard_{0:D4}_{1:D4}_r3.txt" -f $s, $e))
        }
    }
}

if ($CappedSlot -ne "" -or $Threads -le 1) {
    foreach ($j in $Jobs) {
        Invoke-CleanTask -Label $j.Label -CmdArgs $j.Args -OutPath $j.Out
    }
} else {
    Write-Host "[verify_post_run_clean] Running $($Jobs.Count) clean-room tasks with max concurrency $Threads..."
    $Running = [System.Collections.ArrayList]::new()
    $Idx = 0
    while ($Idx -lt $Jobs.Count -or $Running.Count -gt 0) {
        while ($Idx -lt $Jobs.Count -and $Running.Count -lt $Threads) {
            $j = $Jobs[$Idx]
            $Idx++
            Write-Host "  [LAUNCH] $($j.Label): $($j.Args)"
            $p = Start-Process -FilePath $BinExe -ArgumentList $j.Args `
                -RedirectStandardOutput $j.Out -NoNewWindow -PassThru
            [void]$Running.Add(@{ Job = $j; Proc = $p })
        }
        Start-Sleep -Milliseconds 500
        for ($k = $Running.Count - 1; $k -ge 0; $k--) {
            $item = $Running[$k]
            if ($item.Proc.HasExited) {
                $rc = $item.Proc.ExitCode
                Write-Host "  [DONE] $($item.Job.Label) rc=$rc"
                if ($rc -ne 0) { throw "Clean-room task $($item.Job.Label) failed with rc=$rc" }
                $Running.RemoveAt($k)
            }
        }
    }
}

# Invoke exact 0-digit comparison script if present
$ComparePy = Join-Path $VerifyDir "compare_045_exact.py"
if (Test-Path $ComparePy) {
    Write-Host "[verify_post_run_clean] Running exact 0-digit comparator..."
    $CmpArgs = "-B -I `"$ComparePy`" --post-run-verify-dir `"$OutDir`""
    if ($CappedSlot -ne "") {
        & powershell -NoProfile -ExecutionPolicy Bypass -File $RunCapped `
            -Slot $CappedSlot -Exe $PythonPath -CmdArgs $CmpArgs `
            -OutFile (Join-Path $OutDir "compare_post_run_output.txt") -MergeStderr `
            -LogFile $CapLog -Label "postrun-clean-compare"
    } else {
        & $PythonPath -B -I $ComparePy --post-run-verify-dir $OutDir | Tee-Object -FilePath (Join-Path $OutDir "compare_post_run_output.txt")
    }
    if ($LASTEXITCODE -ne 0) { throw "Post-run comparison failed (rc=$LASTEXITCODE)" }
}

Write-Host "[verify_post_run_clean] ALL CLEAN-ROOM POST-RUN VERIFICATION CHECKS PASSED!"
