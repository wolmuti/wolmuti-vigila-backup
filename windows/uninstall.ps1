# Rimuove Vigila. I dati in C:\ProgramData\Vigila restano, a meno di -RemoveData.
# Removes Vigila. Data in C:\ProgramData\Vigila is kept unless -RemoveData is given.
param([switch]$RemoveData)
$ErrorActionPreference = "Stop"
$taskName = "Vigila"
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
  Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
  Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}
Start-Sleep -Seconds 2
Remove-Item (Join-Path $env:ProgramFiles "Vigila") -Recurse -Force -ErrorAction SilentlyContinue
if ($RemoveData) {
  Remove-Item (Join-Path $env:ProgramData "Vigila") -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "Vigila rimosso / removed."
