<#
Register the QQ NT sync scheduled task (logon + every 2 hours).

Why XML instead of Register-ScheduledTask: on this machine re-registering the
name qq-nt-db-sync through the CIM cmdlet fails with 0x80070005 (Access denied)
even after Unregister-ScheduledTask, while the same parameters register fine
under a new name. schtasks /Create /XML with an explicit SID succeeds.

ASCII only: PowerShell reads this file in the ANSI codepage.
  powershell -NoProfile -ExecutionPolicy Bypass -File impl\register_task.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File impl\register_task.ps1 -Unregister
  powershell -NoProfile -ExecutionPolicy Bypass -File impl\register_task.ps1 -RunNow
#>
param(
  [string]$TaskName = 'qq-nt-db-sync',
  [string]$Python   = 'C:\python\python3-12.3\python.exe',
  [switch]$Unregister,
  [switch]$RunNow
)
$ErrorActionPreference = 'Stop'
$Root   = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $PSScriptRoot 'run_sync.py'

if ($Unregister) {
  schtasks /Delete /TN $TaskName /F | Out-Null
  "UNREGISTERED $TaskName"
  exit 0
}

$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$start = (Get-Date).Date.AddMinutes(5).ToString('yyyy-MM-ddTHH:mm:ss')
$exe = [System.Security.SecurityElement]::Escape($Python)
$arg = [System.Security.SecurityElement]::Escape('"' + $Script + '"')
$wd  = [System.Security.SecurityElement]::Escape($Root)

$xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>QQ NT db sync: snapshot, decrypt, ledger, extract (logon + every 2h)</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger><Enabled>true</Enabled><UserId>$sid</UserId><Delay>PT2M</Delay></LogonTrigger>
    <TimeTrigger><StartBoundary>$start</StartBoundary><Enabled>true</Enabled>
      <Repetition><Interval>PT2H</Interval><Duration>P3650D</Duration><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author"><UserId>$sid</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
    <UseUnifiedSchedulingEngine>true</UseUnifiedSchedulingEngine>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>$exe</Command><Arguments>$arg</Arguments><WorkingDirectory>$wd</WorkingDirectory></Exec>
  </Actions>
</Task>
"@

$tmp = Join-Path $env:TEMP ($TaskName + '.xml')
[System.IO.File]::WriteAllText($tmp, $xml, [System.Text.Encoding]::Unicode)
schtasks /Create /XML $tmp /TN $TaskName /F
$i = Get-ScheduledTaskInfo -TaskName $TaskName
[pscustomobject]@{ task = $TaskName; state = (Get-ScheduledTask -TaskName $TaskName).State;
                   next = $i.NextRunTime; triggers = ((Get-ScheduledTask -TaskName $TaskName).Triggers | ForEach-Object { $_.CimClass.CimClassName }) -join ',' } | ConvertTo-Json -Compress
if ($RunNow) { Start-ScheduledTask -TaskName $TaskName; 'TRIGGERED' }
exit 0
