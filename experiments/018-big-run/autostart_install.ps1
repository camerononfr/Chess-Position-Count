# Register a Windows scheduled task that resumes the big run when the owner signs in (session 6b, owner's request
# 2026-12-05: "Yes, add it"). After a restart (for example a Windows Update restart), Windows signs the user in again
# (automatically after an update if "use my sign-in info to finish setting up" is on, otherwise at the next sign-in),
# the task fires one minute later and runs start_big_background.ps1, which starts the run with a hidden console through
# WMI. If the run is already going, or has finished ("all phases complete"), it does nothing. Every firing appends one
# line to D:\tools\runs\big9e8_autostart.log.
# The run itself is created through WMI, so it is not part of the task: the task's 10-minute time limit, or ending the
# task, never touches the run.
# Remove the task with autostart_remove.cmd (or Task Scheduler -> Task Scheduler Library -> the task -> Delete).
# Parameters (the defaults are the real task; experiments/026-big-run-stop/test_autostart.ps1 uses the others):
param(
    [string]$TaskName = 'ChessPositions big run - resume at sign-in',
    [string]$LogFile = 'D:\tools\runs\big9e8_autostart.log',
    [switch]$StandIn
)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$ps1 = Join-Path $here 'start_big_background.ps1'
$user = "$env:USERDOMAIN\$env:USERNAME"
# conhost --headless: the task's own PowerShell gets a console with no window (a plain powershell.exe would be handed
# to a Windows Terminal window on this PC).
$arg = "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$ps1`" -LogFile `"$LogFile`""
if ($StandIn) { $arg += ' -StandIn' }
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\conhost.exe" -Argument $arg -WorkingDirectory $here
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger.Delay = 'PT1M'
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
$desc = 'Resumes the chess-position big run (D:\tools\runs\big9e8) after a restart or sign-in, with no window. ' +
        "Does nothing if it is already running or has finished. Log: $LogFile. " +
        "Installed by $here\autostart_install.ps1; remove with autostart_remove.cmd."
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings `
    -Description $desc -Force | Out-Null
$t = Get-ScheduledTask -TaskName $TaskName
"registered: $($t.TaskPath)$($t.TaskName); state $($t.State)"
"action: $($t.Actions[0].Execute) $($t.Actions[0].Arguments)"
"trigger: at logon of $($t.Triggers[0].UserId), delay $($t.Triggers[0].Delay); principal $($t.Principal.UserId) $($t.Principal.LogonType) $($t.Principal.RunLevel)"
"settings: time limit $($t.Settings.ExecutionTimeLimit), multiple instances $($t.Settings.MultipleInstances), on batteries: start $(-not $t.Settings.DisallowStartIfOnBatteries), keep $(-not $t.Settings.StopIfGoingOnBatteries)"
