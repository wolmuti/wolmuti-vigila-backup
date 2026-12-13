# Installa Vigila Backup come attività che parte all'avvio di Windows (account SYSTEM).
# Installs Vigila Backup as a task that starts with Windows (SYSTEM account).
# Esegui da PowerShell come amministratore / Run from an elevated PowerShell:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 [-Port 8420]
param(
  [int]$Port = 8420
)
$ErrorActionPreference = "Stop"

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  throw "Esegui come amministratore / Run as Administrator"
}

$here = $PSScriptRoot
$appDir = Join-Path $env:ProgramFiles "Vigila Backup"
$dataDir = Join-Path $env:ProgramData "Vigila Backup"
$config = Join-Path $dataDir "config.yaml"
$exe = Join-Path $appDir "vigila.exe"
$taskName = "Vigila Backup"

# 1. stop a running copy, then copy the program
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
  Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
}
New-Item -ItemType Directory -Force $appDir | Out-Null
Copy-Item (Join-Path $here "app\*") $appDir -Recurse -Force

# 2. data folder, readable only by Administrators and SYSTEM (it holds passwords)
New-Item -ItemType Directory -Force $dataDir | Out-Null
icacls $dataDir /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" | Out-Null
if (-not (Test-Path $config)) {
  Copy-Item (Join-Path $here "config.example.yaml") $config
  Write-Host "Creato / Created $config - modificalo / edit it, poi / then: Start-ScheduledTask '$taskName'"
}

# 3. scheduled task: at startup, as SYSTEM, restart on failure, no time limit
$action = New-ScheduledTaskAction -Execute $exe -Argument "--config `"$config`" run" -WorkingDirectory $dataDir
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
  -StartWhenAvailable -MultipleInstances IgnoreNew
$principalTask = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
  -Principal $principalTask -Description "Vigila Backup - monitor backup clienti" -Force | Out-Null

# 4. check the configuration before starting
& $exe --config $config test-mailbox
Start-ScheduledTask -TaskName $taskName
Write-Host ""
Write-Host "Vigila Backup installato / installed. Dashboard: http://localhost:$Port"
Write-Host "Log: $dataDir\logs\vigila.log"
