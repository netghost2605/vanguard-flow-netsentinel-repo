param(
    [string]$Exe,
    [switch]$Remove,
    [string]$AdminShortcut,
    [string]$TaskName = 'Vanguard Flow NetSentinel',
    [ValidateSet('Highest', 'Limited')][string]$RunLevel = 'Highest'
)
# Start Vanguard Flow NetSentinel at Windows logon, as administrator.
#
# A Run-key or Startup-folder entry cannot start an elevated program without a
# UAC prompt (Windows skips it), so this uses a scheduled task with "Run with
# highest privileges". It starts the installed exe itself - never a copy - so
# it is always the current version.
#
#   nm_autostart.ps1 -Exe "C:\Program Files\NetworkMonitor\SpeedtestMonitor.exe"
#   nm_autostart.ps1 -Remove
#   nm_autostart.ps1 -AdminShortcut "C:\...\Vanguard Flow NetSentinel.lnk"
#
# Registering a Highest task needs an elevated caller (the installer is).
# Exit codes: 0 ok, 2 exe not found, 3 failed.
$ErrorActionPreference = 'Stop'
try {
    if ($Remove) {
        if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
            "removed: $TaskName"
        } else { "not present: $TaskName" }
        exit 0
    }

    if ($AdminShortcut) {
        # Tick "Run as administrator" on a shortcut: bit 0x20 of byte 0x15
        # in the .lnk header (SLDF_RUNAS_USER).
        if (-not (Test-Path $AdminShortcut)) { "shortcut not found: $AdminShortcut"; exit 2 }
        $b = [IO.File]::ReadAllBytes($AdminShortcut)
        $b[0x15] = $b[0x15] -bor 0x20
        [IO.File]::WriteAllBytes($AdminShortcut, $b)
        "run as administrator set: $AdminShortcut"
        exit 0
    }

    if (-not $Exe -or -not (Test-Path $Exe)) { "exe not found: $Exe"; exit 2 }

    # The person signed in at this PC. The installer runs elevated and, with a
    # separate admin account, $env:USERNAME would be that account instead.
    $user = (Get-CimInstance Win32_ComputerSystem).UserName
    if (-not $user) { $user = "$env:USERDOMAIN\$env:USERNAME" }

    $action    = New-ScheduledTaskAction -Execute $Exe -WorkingDirectory (Split-Path $Exe)
    $trigger   = New-ScheduledTaskTrigger -AtLogOn -User $user
    $trigger.Delay = 'PT30S'          # let the network and desktop come up first
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel $RunLevel
    $settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                     -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    # Task Scheduler's defaults would stop the app after 72 hours and run it at
    # below-normal priority (7); 4 is normal.
    $settings.Priority = 4
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal `
        -Settings $settings -Description 'Starts Vanguard Flow NetSentinel at logon with administrator rights (packet capture, firewall).' `
        -Force | Out-Null

    $t = Get-ScheduledTask -TaskName $TaskName
    "registered: {0} | user {1} | run level {2} | exe {3} | delay {4} | time limit {5} | priority {6}" -f `
        $t.TaskName, $t.Principal.UserId, $t.Principal.RunLevel, $t.Actions[0].Execute,
        $t.Triggers[0].Delay, $t.Settings.ExecutionTimeLimit, $t.Settings.Priority
    exit 0
} catch {
    "failed: $($_.Exception.Message)"
    exit 3
}
