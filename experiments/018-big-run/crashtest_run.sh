#!/bin/bash
# Run A undisturbed; run B with two hard kills (runner + its texel children) and restarts; compare outputs.
P="/c/Users/eljay/Music/Chess Positions/experiments/018-big-run"
PY=/d/tools/venv/Scripts/python.exe
cd "$P"
$PY -I pipeline.py run /d/tools/runs/crashtest/cfgA.json > /d/tools/runs/crashtest/A_console.txt 2>&1
for k in 1 2; do
  $PY -I pipeline.py run /d/tools/runs/crashtest/cfgB.json >> /d/tools/runs/crashtest/B_console.txt 2>&1 &
  sleep $((25 + 20 * k))
  powershell -NoProfile -Command "\$ps = Get-CimInstance Win32_Process | Where-Object { \$_.CommandLine -like '*cfgB.json*' }; foreach (\$p in \$ps) { Get-CimInstance Win32_Process | Where-Object { \$_.ParentProcessId -eq \$p.ProcessId -and \$_.Name -eq 'texelutil.exe' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }; Stop-Process -Id \$p.ProcessId -Force -ErrorAction SilentlyContinue }"
  echo "=== killed B (round $k) at $(date)" >> /d/tools/runs/crashtest/B_console.txt
  wait
done
$PY -I pipeline.py run /d/tools/runs/crashtest/cfgB.json >> /d/tools/runs/crashtest/B_console.txt 2>&1
cd /d/tools/runs/crashtest
{
for f in $(cd A && ls gen/*.surv.tsv gen/*.surv.fen s1/*.s1.txt s2/selected.tsv results/s2_results.txt); do
  if cmp -s A/$f B/$f; then echo "SAME $f"; else echo "DIFF $f"; fi
done
diff <(grep -v thread-seconds A/results/estimate.txt) <(grep -v thread-seconds B/results/estimate.txt) && echo "SAME estimate.txt (timing line excluded)"
grep -c "killed B" B_console.txt
} > compare.txt
echo DONE >> compare.txt
