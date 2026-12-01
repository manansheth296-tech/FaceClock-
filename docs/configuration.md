# Configuration & Blocklists

Settings are stored in `faceclock_config.json` in the working directory and can be edited either in the **Settings** dialog inside the app or directly as JSON.

## Key Options

| Key | Default | Description |
| :--- | :--- | :--- |
| `detection_mode` | `"landmarker"` | `"landmarker"` (MediaPipe AI attention + presence) or `"presence_only"` (OpenCV face detection) |
| `camera_index` | `0` | Webcam device index |
| `poll_interval_seconds` | `0.5` | Seconds between webcam frames (default 2 FPS for low CPU usage) |
| `away_grace_seconds` | `8.0` | Seconds away before auto-pausing |
| `return_confirm_seconds` | `2.0` | Seconds present before auto-resuming |
| `max_yaw_degrees` | `35.0` | Max left/right head turn before considered looking away |
| `max_pitch_up_degrees` | `25.0` | Max upward head tilt |
| `min_pitch_down_degrees` | `-35.0` | Generous downward tilt so reading a book/notes on your desk still counts |
| `check_all_visible_windows` | `false` | If `false`, checks only the active focused window title for site keywords; if `true`, checks all visible windows |
| `app_poll_interval_seconds` | `2.0` | Seconds between process/window checks |

## Default Blocked Processes

Pauses whenever any of these executables are running:
- `steam.exe`, `epicgameslauncher.exe`, `riotclientservices.exe`, `battle.net.exe`, `eaapp.exe`
- `valorant.exe`, `valorant-win64-shipping.exe`, `leagueclient.exe`, `robloxplayerbeta.exe`
- `discord.exe`

> **Tip**: If you keep Steam in the background system tray and only want to pause when you actually open Steam or launch a game, remove `steam.exe` from `blocked_processes` and keep `"steam"` in `blocked_window_keywords`.

## Default Blocked Sites & Window Keywords

Case-insensitive substrings matched against window titles (Chrome, Edge, Firefox, desktop apps):
- `youtube`, `instagram`, `discord`, `twitch`, `tiktok`, `reddit`, `netflix`, `steam`
