<#
.SYNOPSIS
    Strict CPU-capped single-slot launcher for Experiment 045 (experiments/045-two-king/).
.DESCRIPTION
    Enforces at most 1 process per slot (Slot A -> CPU 0 / AffinityMask 1 / Local\ChessPos045_SlotA;
    Slot B -> CPU 1 / AffinityMask 2 / Local\ChessPos045_SlotB), BelowNormal priority, truly
    STARTED CAPPED via Win32 CreateProcessW(BELOW_NORMAL_PRIORITY_CLASS | CREATE_SUSPENDED) +
    SetProcessAffinityMask BEFORE ResumeThread. Captures stdout/stderr asynchronously without
    deadlock, takes a live Get-Process snapshot mid-run, and logs verification to -LogFile.
.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\run_capped.ps1 `
        -Slot A -Exe "D:\tools\venv\Scripts\python.exe" -CmdArgs "-B -I script.py" `
        -OutFile "experiments\045-two-king\m1_theory\out.txt" `
        -LogFile "experiments\045-two-king\m1_theory\cpu_cap_verification.log" `
        -Label "my-run"
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("A", "B")]
    [string]$Slot,

    [Parameter(Mandatory = $true)]
    [string]$Exe,

    [string]$CmdArgs = "",

    [string]$OutFile = "",

    [string]$ErrFile = "",

    [string]$LogFile = "experiments\045-two-king\cpu_cap_verification.log",

    [string]$Label = "",

    [string]$WorkDir = "",

    [switch]$MergeStderr
)

$ErrorActionPreference = "Stop"

# Slot configuration: Slot A = CPU 0 (mask 1), Slot B = CPU 1 (mask 2)
if ($Slot -eq "A") {
    [uint64]$affMask = 1
    $mutexName = "Local\ChessPos045_SlotA"
} else {
    [uint64]$affMask = 2
    $mutexName = "Local\ChessPos045_SlotB"
}

if ([string]::IsNullOrWhiteSpace($Label)) {
    $Label = [System.IO.Path]::GetFileNameWithoutExtension($Exe)
}
if ([string]::IsNullOrWhiteSpace($WorkDir)) {
    $WorkDir = (Get-Location).Path
} else {
    $WorkDir = (Resolve-Path $WorkDir).Path
}

# Cap this wrapper process itself before Add-Type (so even csc.exe inherits BelowNormal + 1 CPU)
try {
    $selfProc = [System.Diagnostics.Process]::GetCurrentProcess()
    $selfProc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
    $selfProc.ProcessorAffinity = [IntPtr]([int64]$affMask)
} catch {
    throw "Failed to cap wrapper PowerShell process: $_"
}

# Ensure parent directories exist
function Ensure-ParentDir([string]$path) {
    if (-not [string]::IsNullOrWhiteSpace($path)) {
        $dir = Split-Path -Parent $path
        if (-not [string]::IsNullOrWhiteSpace($dir) -and -not (Test-Path -LiteralPath $dir)) {
            New-Item -ItemType Directory -Force -Path $dir | Out-Null
        }
    }
}
Ensure-ParentDir $OutFile
Ensure-ParentDir $ErrFile
Ensure-ParentDir $LogFile

# Force single-thread BLAS/OMP and prevent Python bytecode caches in inherited child env
$envBackup = @{}
$forcedEnv = @{
    "OMP_NUM_THREADS"          = "1"
    "OPENBLAS_NUM_THREADS"     = "1"
    "MKL_NUM_THREADS"          = "1"
    "NUMEXPR_NUM_THREADS"      = "1"
    "PYTHONDONTWRITEBYTECODE"  = "1"
}

# Acquire OS mutex for the chosen slot (serializes Slot A or Slot B across all processes)
$mutex = New-Object System.Threading.Mutex($false, $mutexName)
$acquired = $false

try {
    try {
        $acquired = $mutex.WaitOne()
    } catch [System.Threading.AbandonedMutexException] {
        $acquired = $true
    }
    if (-not $acquired) {
        throw "Could not acquire OS mutex $mutexName"
    }

    foreach ($k in $forcedEnv.Keys) {
        $envBackup[$k] = [System.Environment]::GetEnvironmentVariable($k, "Process")
        [System.Environment]::SetEnvironmentVariable($k, $forcedEnv[$k], "Process")
    }

    if (-not ("ChessPos045.CappedLauncher" -as [type])) {
        $csCode = @'
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Win32.SafeHandles;

namespace ChessPos045 {
    public class CappedHandle : IDisposable {
        public int Pid;
        public IntPtr ProcessHandle;
        public uint PrePriorityClass;
        public ulong PreAffinityMask;
        public Task<string> StdOutTask;
        public Task<string> StdErrTask;
        private bool _disposed;

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern uint WaitForSingleObject(IntPtr hHandle, uint dwMilliseconds);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool GetExitCodeProcess(IntPtr hProcess, out uint lpExitCode);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CloseHandle(IntPtr hObject);

        private const uint INFINITE = 0xFFFFFFFF;
        private const uint WAIT_OBJECT_0 = 0x00000000;

        public bool WaitMilliseconds(uint ms) {
            return WaitForSingleObject(ProcessHandle, ms) == WAIT_OBJECT_0;
        }

        public int WaitAndClose(out string stdOut, out string stdErr) {
            WaitForSingleObject(ProcessHandle, INFINITE);
            uint code = 0;
            if (!GetExitCodeProcess(ProcessHandle, out code)) {
                code = 0xFFFFFFFF;
            }
            // Wait for pipe readers to drain completely after process exit
            Task.WaitAll(new Task[] { StdOutTask, StdErrTask }, 30000);
            stdOut = StdOutTask.IsCompleted ? StdOutTask.Result : "";
            stdErr = StdErrTask.IsCompleted ? StdErrTask.Result : "";
            Dispose();
            return unchecked((int)code);
        }

        public void Dispose() {
            if (!_disposed) {
                _disposed = true;
                if (ProcessHandle != IntPtr.Zero) {
                    CloseHandle(ProcessHandle);
                    ProcessHandle = IntPtr.Zero;
                }
            }
        }
    }

    public static class CappedLauncher {
        [StructLayout(LayoutKind.Sequential)]
        private struct SECURITY_ATTRIBUTES {
            public int nLength;
            public IntPtr lpSecurityDescriptor;
            public int bInheritHandle;
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct STARTUPINFOW {
            public int cb;
            public string lpReserved;
            public string lpDesktop;
            public string lpTitle;
            public int dwX;
            public int dwY;
            public int dwXSize;
            public int dwYSize;
            public int dwXCountChars;
            public int dwYCountChars;
            public int dwFillAttribute;
            public uint dwFlags;
            public short wShowWindow;
            public short cbReserved2;
            public IntPtr lpReserved2;
            public IntPtr hStdInput;
            public IntPtr hStdOutput;
            public IntPtr hStdError;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct PROCESS_INFORMATION {
            public IntPtr hProcess;
            public IntPtr hThread;
            public int dwProcessId;
            public int dwThreadId;
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CreatePipe(out IntPtr hReadPipe, out IntPtr hWritePipe, ref SECURITY_ATTRIBUTES lpPipeAttributes, uint nSize);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetHandleInformation(IntPtr hObject, uint dwMask, uint dwFlags);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        private static extern IntPtr CreateFileW(
            string lpFileName, uint dwDesiredAccess, uint dwShareMode,
            ref SECURITY_ATTRIBUTES lpSecurityAttributes, uint dwCreationDisposition,
            uint dwFlagsAndAttributes, IntPtr hTemplateFile);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        private static extern bool CreateProcessW(
            string lpApplicationName,
            StringBuilder lpCommandLine,
            IntPtr lpProcessAttributes,
            IntPtr lpThreadAttributes,
            bool bInheritHandles,
            uint dwCreationFlags,
            IntPtr lpEnvironment,
            string lpCurrentDirectory,
            ref STARTUPINFOW lpStartupInfo,
            out PROCESS_INFORMATION lpProcessInformation);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetProcessAffinityMask(IntPtr hProcess, UIntPtr dwProcessAffinityMask);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool GetProcessAffinityMask(IntPtr hProcess, out UIntPtr lpProcessAffinityMask, out UIntPtr lpSystemAffinityMask);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetPriorityClass(IntPtr hProcess, uint dwPriorityClass);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern uint GetPriorityClass(IntPtr hProcess);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern uint ResumeThread(IntPtr hThread);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool TerminateProcess(IntPtr hProcess, uint uExitCode);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CloseHandle(IntPtr hObject);

        private const uint HANDLE_FLAG_INHERIT = 0x00000001;
        private const uint STARTF_USESHOWWINDOW = 0x00000001;
        private const uint STARTF_USESTDHANDLES = 0x00000100;
        private const uint CREATE_SUSPENDED = 0x00000004;
        private const uint BELOW_NORMAL_PRIORITY_CLASS = 0x00004000;
        private const uint CREATE_NO_WINDOW = 0x08000000;
        private const uint GENERIC_READ = 0x80000000;
        private const uint FILE_SHARE_READ = 0x00000001;
        private const uint FILE_SHARE_WRITE = 0x00000002;
        private const uint OPEN_EXISTING = 3;
        private static readonly IntPtr INVALID_HANDLE_VALUE = new IntPtr(-1);

        private static Task<string> StartPipeReader(IntPtr hRead) {
            var safeHandle = new SafeFileHandle(hRead, ownsHandle: true);
            return Task.Run(() => {
                using (var fs = new FileStream(safeHandle, FileAccess.Read, 65536, false))
                using (var sr = new StreamReader(fs, new UTF8Encoding(false), true, 65536)) {
                    return sr.ReadToEnd();
                }
            });
        }

        public static CappedHandle Start(string exe, string cmdArgs, string workDir, ulong affinityMask) {
            var sa = new SECURITY_ATTRIBUTES();
            sa.nLength = Marshal.SizeOf(typeof(SECURITY_ATTRIBUTES));
            sa.lpSecurityDescriptor = IntPtr.Zero;
            sa.bInheritHandle = 1;

            IntPtr hOutRead = IntPtr.Zero, hOutWrite = IntPtr.Zero;
            IntPtr hErrRead = IntPtr.Zero, hErrWrite = IntPtr.Zero;
            IntPtr hNul = INVALID_HANDLE_VALUE;

            if (!CreatePipe(out hOutRead, out hOutWrite, ref sa, 0)) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "CreatePipe(stdout) failed");
            }
            if (!CreatePipe(out hErrRead, out hErrWrite, ref sa, 0)) {
                CloseHandle(hOutRead); CloseHandle(hOutWrite);
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "CreatePipe(stderr) failed");
            }

            try {
                if (!SetHandleInformation(hOutRead, HANDLE_FLAG_INHERIT, 0) ||
                    !SetHandleInformation(hErrRead, HANDLE_FLAG_INHERIT, 0)) {
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "SetHandleInformation failed");
                }

                hNul = CreateFileW("NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, ref sa, OPEN_EXISTING, 0, IntPtr.Zero);
                if (hNul == INVALID_HANDLE_VALUE) {
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "CreateFileW(NUL) failed");
                }

                var si = new STARTUPINFOW();
                si.cb = Marshal.SizeOf(typeof(STARTUPINFOW));
                si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
                si.wShowWindow = 0;
                si.hStdInput = hNul;
                si.hStdOutput = hOutWrite;
                si.hStdError = hErrWrite;

                string appName = File.Exists(exe) ? Path.GetFullPath(exe) : null;
                string quotedExe = (exe.Contains(" ") && !(exe.StartsWith("\"") && exe.EndsWith("\"")))
                    ? ("\"" + exe + "\"")
                    : exe;
                string fullCmd = string.IsNullOrEmpty(cmdArgs) ? quotedExe : (quotedExe + " " + cmdArgs);
                var cmdSb = new StringBuilder(fullCmd);

                uint creationFlags = BELOW_NORMAL_PRIORITY_CLASS | CREATE_SUSPENDED | CREATE_NO_WINDOW;
                PROCESS_INFORMATION pi;
                if (!CreateProcessW(appName, cmdSb, IntPtr.Zero, IntPtr.Zero, true, creationFlags, IntPtr.Zero, workDir, ref si, out pi)) {
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "CreateProcessW failed for: " + fullCmd);
                }

                // Close parent-owned ends of child handles immediately
                CloseHandle(hOutWrite); hOutWrite = IntPtr.Zero;
                CloseHandle(hErrWrite); hErrWrite = IntPtr.Zero;
                CloseHandle(hNul); hNul = INVALID_HANDLE_VALUE;

                // Apply affinity & priority BEFORE ResumeThread (process has executed 0 instructions)
                if (!SetProcessAffinityMask(pi.hProcess, new UIntPtr(affinityMask))) {
                    int err = Marshal.GetLastWin32Error();
                    TerminateProcess(pi.hProcess, 1);
                    CloseHandle(pi.hThread);
                    CloseHandle(pi.hProcess);
                    throw new System.ComponentModel.Win32Exception(err, "SetProcessAffinityMask failed");
                }
                if (!SetPriorityClass(pi.hProcess, BELOW_NORMAL_PRIORITY_CLASS)) {
                    int err = Marshal.GetLastWin32Error();
                    TerminateProcess(pi.hProcess, 1);
                    CloseHandle(pi.hThread);
                    CloseHandle(pi.hProcess);
                    throw new System.ComponentModel.Win32Exception(err, "SetPriorityClass failed");
                }

                UIntPtr procAff, sysAff;
                if (!GetProcessAffinityMask(pi.hProcess, out procAff, out sysAff)) {
                    int err = Marshal.GetLastWin32Error();
                    TerminateProcess(pi.hProcess, 1);
                    CloseHandle(pi.hThread);
                    CloseHandle(pi.hProcess);
                    throw new System.ComponentModel.Win32Exception(err, "GetProcessAffinityMask failed");
                }
                uint prePrio = GetPriorityClass(pi.hProcess);
                if (procAff.ToUInt64() != affinityMask || prePrio != BELOW_NORMAL_PRIORITY_CLASS) {
                    TerminateProcess(pi.hProcess, 1);
                    CloseHandle(pi.hThread);
                    CloseHandle(pi.hProcess);
                    throw new InvalidOperationException(
                        string.Format("Pre-resume cap check failed: aff={0} (want {1}), prio=0x{2:X}", procAff.ToUInt64(), affinityMask, prePrio));
                }

                // Start async pipe readers BEFORE resuming thread so buffers never deadlock
                var outTask = StartPipeReader(hOutRead); hOutRead = IntPtr.Zero;
                var errTask = StartPipeReader(hErrRead); hErrRead = IntPtr.Zero;

                uint prevSuspend = ResumeThread(pi.hThread);
                CloseHandle(pi.hThread);
                if (prevSuspend == 0xFFFFFFFF) {
                    int err = Marshal.GetLastWin32Error();
                    TerminateProcess(pi.hProcess, 1);
                    CloseHandle(pi.hProcess);
                    throw new System.ComponentModel.Win32Exception(err, "ResumeThread failed");
                }

                return new CappedHandle {
                    Pid = pi.dwProcessId,
                    ProcessHandle = pi.hProcess,
                    PrePriorityClass = prePrio,
                    PreAffinityMask = procAff.ToUInt64(),
                    StdOutTask = outTask,
                    StdErrTask = errTask
                };
            } catch {
                if (hOutRead != IntPtr.Zero) CloseHandle(hOutRead);
                if (hOutWrite != IntPtr.Zero) CloseHandle(hOutWrite);
                if (hErrRead != IntPtr.Zero) CloseHandle(hErrRead);
                if (hErrWrite != IntPtr.Zero) CloseHandle(hErrWrite);
                if (hNul != INVALID_HANDLE_VALUE) CloseHandle(hNul);
                throw;
            }
        }
    }
}
'@
        Add-Type -TypeDefinition $csCode -Language CSharp
    }

    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $handle = [ChessPos045.CappedLauncher]::Start($Exe, $CmdArgs, $WorkDir, $affMask)

    $livePriority = "EXITED_FAST(pre=BelowNormal)"
    $liveAffinity = "EXITED_FAST(pre=$($handle.PreAffinityMask))"
    $procName = [System.IO.Path]::GetFileNameWithoutExtension($Exe)

    # Take live Get-Process snapshot immediately, and if still alive after 150ms take a mid-run snapshot
    try {
        $gp = Get-Process -Id $handle.Pid -ErrorAction Stop
        $procName = $gp.ProcessName
        $livePriority = "$($gp.PriorityClass)"
        $liveAffinity = "$($gp.ProcessorAffinity.ToInt64())"
    } catch {
        # Very fast process may have already exited; pre-resume values already verified strictly before ResumeThread
    }

    if (-not $handle.WaitMilliseconds(150)) {
        try {
            $gp2 = Get-Process -Id $handle.Pid -ErrorAction Stop
            $procName = $gp2.ProcessName
            $livePriority = "$($gp2.PriorityClass)"
            $liveAffinity = "$($gp2.ProcessorAffinity.ToInt64())"
        } catch {}
    }

    $stdOut = ""
    $stdErr = ""
    $rc = $handle.WaitAndClose([ref]$stdOut, [ref]$stdErr)
    $sw.Stop()
    $elapsedSec = [Math]::Round($sw.Elapsed.TotalSeconds, 3)

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    if (-not [string]::IsNullOrWhiteSpace($OutFile)) {
        if ($MergeStderr -and -not [string]::IsNullOrEmpty($stdErr)) {
            [System.IO.File]::WriteAllText($OutFile, ($stdOut + $stdErr), $utf8NoBom)
        } else {
            [System.IO.File]::WriteAllText($OutFile, $stdOut, $utf8NoBom)
        }
    } elseif (-not [string]::IsNullOrEmpty($stdOut)) {
        [Console]::Out.Write($stdOut)
    }

    if (-not [string]::IsNullOrWhiteSpace($ErrFile)) {
        [System.IO.File]::WriteAllText($ErrFile, $stdErr, $utf8NoBom)
    } elseif (-not $MergeStderr -and -not [string]::IsNullOrEmpty($stdErr)) {
        [Console]::Error.Write($stdErr)
    }

    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss.fff zzz")
    $logLine = "[$ts] [Slot $Slot] [$Label] rc=$rc PriorityClass=$livePriority ProcessorAffinity=$liveAffinity prePriority=BelowNormal(0x$($handle.PrePriorityClass.ToString('X'))) preAffinity=$($handle.PreAffinityMask) PID=$($handle.Pid) Name=$procName elapsed=${elapsedSec}s"
    Add-Content -Path $LogFile -Value $logLine -Encoding UTF8
    Write-Output $logLine

    exit $rc
} finally {
    foreach ($k in $envBackup.Keys) {
        [System.Environment]::SetEnvironmentVariable($k, $envBackup[$k], "Process")
    }
    if ($acquired) {
        try { $mutex.ReleaseMutex() } catch {}
    }
    if ($null -ne $mutex) {
        $mutex.Dispose()
    }
}
