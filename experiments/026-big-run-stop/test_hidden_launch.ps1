# Session 6b: does a WMI launch with a hidden window (Win32_ProcessStartup.ShowWindow = 0) keep the console away from
# Windows Terminal (no window that can be closed), and do console children (like texelutil) stay in that hidden console?
# Harmless stand-in for the run: cmd -> venv python -> subprocess 'ping' (a console program, like texelutil), ~20 s.
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File test_hidden_launch.ps1 > test_hidden_launch_output.txt
$py = 'D:\tools\venv\Scripts\python.exe'
$code = "import subprocess,time; subprocess.run(['ping','-n','20','127.0.0.1'],stdout=subprocess.DEVNULL); time.sleep(1)"
$cmdline = "cmd.exe /c `"`"$py`" -I -c `"$code`" >> `"$env:TEMP\hidden_launch_test.txt`" 2>&1`""
$t0 = Get-Date
"test start: $($t0.ToString('o'))"
"command line: $cmdline"
$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmdline; CurrentDirectory = $env:TEMP; ProcessStartupInformation = $si }
"Create: ReturnValue $($r.ReturnValue), pid $($r.ProcessId)"
Start-Sleep -Seconds 6
Add-Type -Namespace W -Name U -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool IsWindowVisible(System.IntPtr h);
[DllImport("kernel32.dll")] public static extern System.IntPtr OpenProcess(uint a, bool i, int pid);
[DllImport("kernel32.dll")] public static extern bool IsProcessInJob(System.IntPtr p, System.IntPtr j, out bool r);
[DllImport("kernel32.dll")] public static extern bool CloseHandle(System.IntPtr h);
'@
function Get-Kids($ppid) { Get-CimInstance Win32_Process -Filter "ParentProcessId = $ppid" }
function In-Job($procId) { $h = [W.U]::OpenProcess(0x1000, $false, $procId); $b = $false; [void][W.U]::IsProcessInJob($h, [IntPtr]::Zero, [ref]$b); [void][W.U]::CloseHandle($h); $b }
$root = Get-CimInstance Win32_Process -Filter "ProcessId = $($r.ProcessId)"
"root: $($root.Name) pid $($root.ProcessId) session $($root.SessionId) in-job $(In-Job $root.ProcessId)"
$queue = @($root.ProcessId)
while ($queue.Count) {
    $p = $queue[0]; $queue = @($queue | Select-Object -Skip 1)
    foreach ($k in Get-Kids $p) {
        $gp = Get-Process -Id $k.ProcessId -ErrorAction SilentlyContinue
        $h = if ($gp) { $gp.MainWindowHandle } else { [IntPtr]::Zero }
        "  child of {0}: {1} pid {2} session {3} in-job {4} main-window {5} visible {6}" -f $p, $k.Name, $k.ProcessId, $k.SessionId, (In-Job $k.ProcessId), $h, $(if ($h -ne [IntPtr]::Zero) { [W.U]::IsWindowVisible($h) } else { 'n/a' })
        $queue += $k.ProcessId
    }
}
"Windows Terminal processes started since the test began:"
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'WindowsTerminal|OpenConsole' -and $_.CreationDate -ge $t0 } | ForEach-Object { "  $($_.Name) pid $($_.ProcessId)" }
"(end)"
Start-Sleep -Seconds 20
"Windows Terminal (AppModel-Runtime) events since the test began:"
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-AppModel-Runtime/Admin'; StartTime = $t0 } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'WindowsTerminal' } | ForEach-Object { '  {0:HH:mm:ss.fff} {1}' -f $_.TimeCreated, $_.Message }
"(end)"
"root still running after ~26 s: $([bool](Get-Process -Id $r.ProcessId -ErrorAction SilentlyContinue))"
"test end: $((Get-Date).ToString('o'))"
