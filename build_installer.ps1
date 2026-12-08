$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$iscc = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
if (-not (Test-Path -LiteralPath $iscc)) {
    Write-Host "Inno Setup 6 not found. Installing it with winget..."
    winget install --id JRSoftware.InnoSetup --exact --scope user --silent `
        --accept-package-agreements --accept-source-agreements --disable-interactivity
    if (-not (Test-Path -LiteralPath $iscc)) {
        throw "Inno Setup compiler ISCC.exe was not found after installation."
    }
}

& $iscc installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed" }
Write-Host "Installer written to $PSScriptRoot\release\QuanYi-Setup-1.1.1.exe"
