# Build portable ZIP package for GitHub Releases
param(
    [string]$Version = "v0.1.0"
)

$ErrorActionPreference = "Stop"

uv run pytest -v
.\build_app.ps1

# Include a one-click Desktop shortcut helper inside the portable folder
$shortcutBat = @'
@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $ws=New-Object -ComObject WScript.Shell; $sc=$ws.CreateShortcut((Join-Path $d 'FaceClock.lnk')); $sc.TargetPath='%~dp0FaceClock.exe'; $sc.WorkingDirectory='%~dp0'; $sc.Save()"
echo Desktop shortcut created!
pause
'@
Set-Content -Path "dist\FaceClock\Create_Desktop_Shortcut.bat" -Value $shortcutBat -Encoding ASCII

New-Item -ItemType Directory -Force -Path "release" | Out-Null
$zipPath = "release\FaceClock-$Version-win64-portable.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Compress-Archive -Path "dist\FaceClock" -DestinationPath $zipPath

Write-Host "`nPortable release ready at: $zipPath"
