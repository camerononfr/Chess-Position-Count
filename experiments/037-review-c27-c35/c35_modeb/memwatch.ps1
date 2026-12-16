# Watchdog for the session-7 review jobs: if free RAM drops below 9 GB, stop my slice_count.py processes
# (never touches anything else). Exits when no slice_count.py process is left.
while ($true) {
  $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*slice_count.py*' }
  if (-not $procs) { "no slice_count jobs left; watchdog exits $(Get-Date)"; break }
  $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
  if ($free -lt 9) {
    "free RAM $([math]::Round($free,1)) GB < 9 GB at $(Get-Date): stopping slice_count jobs"
    $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    break
  }
  Start-Sleep -Seconds 20
}
