# Rimuove Vigila Backup. I dati in C:\ProgramData\Vigila Backup restano, a meno di -RemoveData.
# Removes Vigila Backup. Data in C:\ProgramData\Vigila Backup is kept unless -RemoveData is given.
param([switch]$RemoveData)
$ErrorActionPreference = "Stop"
$taskName = "Vigila Backup"
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
  Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
  Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}
Start-Sleep -Seconds 2
Remove-Item (Join-Path $env:ProgramFiles "Vigila Backup") -Recurse -Force -ErrorAction SilentlyContinue
if ($RemoveData) {
  Remove-Item (Join-Path $env:ProgramData "Vigila Backup") -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "Vigila Backup rimosso / removed."
