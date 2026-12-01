# Build Windows Setup Wizard (FaceClock-v*-win64-Setup.exe) via Inno Setup
param(
    [string]$Version = "v0.1.1"
)

$ErrorActionPreference = "Stop"
$cleanVer = $Version.TrimStart("v")

uv run pytest -v
.\build_app.ps1

New-Item -ItemType Directory -Force -Path "release" | Out-Null

$iscc = (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source)
if (-not $iscc) {
    $candidates = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
        "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe"
    )
    $iscc = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}

if (-not $iscc) {
    throw "Inno Setup (ISCC.exe) not found. Install it with: winget install JRSoftware.InnoSetup"
}

& $iscc "/DAppVersion=$cleanVer" "installer\FaceClock.iss"
Write-Host "`nInstaller ready at: release\FaceClock-v$cleanVer-win64-Setup.exe"
