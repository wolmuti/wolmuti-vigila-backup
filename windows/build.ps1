# Build vigila.exe (one folder) with PyInstaller.
# Uso / Usage:  powershell -ExecutionPolicy Bypass -File windows\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

python -m pip install --upgrade pip
python -m pip install ".[build,dev]"
python -m pytest -q

python -m PyInstaller --noconfirm --clean --onedir --name vigila `
  --add-data "vigila\web\templates;vigila\web\templates" `
  --add-data "vigila\web\static;vigila\web\static" `
  --add-data "vigila\i18n\*.json;vigila\i18n" `
  --add-data "config.example.yaml;." `
  --collect-data tzdata `
  --collect-submodules uvicorn `
  windows\launcher.py

$out = "dist\package"
if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory $out | Out-Null
Copy-Item "dist\vigila" "$out\app" -Recurse
Copy-Item "windows\install.ps1", "windows\uninstall.ps1", "config.example.yaml", "README.md" $out
Compress-Archive -Path "$out\*" -DestinationPath "dist\VigilaBackup-windows.zip" -Force
Write-Host "OK: dist\VigilaBackup-windows.zip"
