# Build FaceClock.exe standalone Windows desktop application
$ErrorActionPreference = "Stop"

uv run pyinstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name FaceClock `
    --add-data "models;models" `
    --add-data "assets;assets" `
    --collect-all mediapipe `
    --collect-data cv2 `
    src/faceclock/main.py

Write-Host "`nBuilt standalone app at: dist\FaceClock\FaceClock.exe"
