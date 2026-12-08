$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = (Get-Command python).Source
& $python -m PyInstaller --noconfirm --clean QuanYi.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
Write-Host "Build output: $PSScriptRoot\dist\QuanYi\QuanYi.exe"
