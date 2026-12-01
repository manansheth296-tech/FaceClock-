# FaceClock

**FaceClock** is a privacy-first, local Windows study timer that tracks your real study time using lightweight on-device AI presence & head-pose detection and automatically pauses whenever you leave your desk or open distracting apps/sites (Steam, games, Discord, YouTube, Instagram, etc.).

## Features

- **100% Local AI Presence & Attention Detection**:
  - Uses Google's lightweight **MediaPipe Face Landmarker** (`models/face_landmarker.task`, ~3.6 MB) + OpenCV `solvePnP` head-pose estimation to verify you are present and attentive at your desk.
  - Works even when reading a physical book or watching a lecture without touching your mouse or keyboard.
  - **Privacy Guarantee**: All frames are processed in memory and immediately discarded. Nothing is ever saved to disk or sent over the network.
- **Smart Debouncing (No Flicker)**:
  - `away_grace_seconds` (default `8s`): Brief glances away or grabbing water won't pause your timer.
  - `return_confirm_seconds` (default `2s`): Confirms you are back at your desk before resuming.
- **App, Game & Website Distraction Blocking**:
  - Pauses automatically when blocked processes (e.g., `steam.exe`, `valorant.exe`, `discord.exe`, `epicgameslauncher.exe`) are running.
  - Pauses automatically when distracting sites or windows (e.g., **YouTube**, **Instagram**, **Discord**, **Twitch**, **TikTok**, **Reddit**, **Netflix**, **Steam**) are active in your browser or desktop.
- **Mini Floating Clock, Tray & Insights**:
  - Draggable always-on-top **Mini Clock** widget, Windows System Tray icon, and global `Ctrl+Alt+F` Pause/Resume hotkey.
  - **Daily Goal & Streak Tracker**, **Subject Tags**, and optional **Pomodoro** work/break alerts.
  - **Weekly Dashboard & CSV/Markdown Export** + **Study Photo Audit** timeline (periodic local snapshots labeled with `Studying`, `Away`, or `Blocked` so you can review your focus).
  - **Focus Profiles** (*Deep Study* vs. *Coding*) and **Live Calibration** readout in Settings.

## Quick Start

### Option 1: Portable Windows Download (GitHub Releases)
1. Download `FaceClock-v*-win64-portable.zip` from the **Releases** tab on GitHub.
2. Extract the ZIP anywhere on your PC and double-click `FaceClock.exe` *(optional: run `Create_Desktop_Shortcut.bat` to add a Desktop shortcut)*.

### Option 2: Run from Source with `uv`

1. **Install dependencies** using [`uv`](https://docs.astral.sh/uv/):
   ```powershell
   uv sync
   ```
2. **Verify the AI model is present** at `models/face_landmarker.task` (already included; if missing, FaceClock automatically falls back to OpenCV Haar Cascade face detection).
3. **Launch FaceClock**:
   ```powershell
   uv run faceclock
   ```
4. **Or build / run the standalone Windows app (`FaceClock.exe`)**:
   ```powershell
   .\build_app.ps1
   .\dist\FaceClock\FaceClock.exe
   ```

## Documentation

- [Architecture & State Machine](docs/architecture.md)
- [Configuration & Blocklists](docs/configuration.md)
- [Development & Testing](docs/development.md)
