# Chart

Stack: Python 3.11, PySide6 (Qt 6), OpenCV, MediaPipe, ONNX Runtime (YOLOv8n), SQLite
Platforms: Windows 11 Desktop (DWM Acrylic backdrop)
Visits: on

## Top tasks
1. Start, pause, mark Time Stops, and save a camera-tracked study session (`MainWindow`)
2. Keep an always-on-top study timer visible while working in other apps (`MiniClockWindow`)
3. Review daily goals, 7-day study insights, audit snapshots, and camera/blocking settings (`MainWindow`, `InsightsDialog`, `SettingsDialog`)

## Users and context
Students and solo desk workers studying at a Windows PC, using a phone virtual camera (5s fallback to integrated webcam) and switching to the Mini Clock HUD while working in full-screen or side-by-side study apps.

## Brand
- Color: 5 full UI themes with built-in accents (`Midnight Glass` `#38BDF8`, `Aurora Forest` `#34D399`, `Warm Espresso` `#F59E0B`, `Nordic Frost (Light)` `#2563EB`, `Obsidian Rose` `#F472B6`) defined in `src/faceclock/ui/glass_theme.py`
- Type: `Segoe UI` for UI labels and controls; `JetBrains Mono` / `Consolas` monospace for timers, counters, and shortcuts
- Keep: Semi-translucent Liquid Glass surfaces (Windows DWM Acrylic + tinted glass cards, not 100% transparent), 5-theme selector without a separate accent toggle, and the bottom action dock (`Start Study`, `Pause`, `+ Time Stop`, `Stop & Save`)

## Accepted
- `glass-everywhere`: Semi-translucent Liquid Glass cards and DWM Acrylic are the requested product look (user decision, 2026-12-02)

## Off limits
- Core session state machine, 5s camera fallback logic, and SQLite schema (UI polish only; never alter tracking or persistence behavior)
