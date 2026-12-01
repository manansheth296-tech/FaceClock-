# Development & Testing

## Project Layout

```text
FaceClock/
├── models/
│   └── face_landmarker.task       # Lightweight MediaPipe Face Landmarker model
├── docs/                          # Architecture, configuration, development docs
├── src/faceclock/
│   ├── config.py                  # AppConfig JSON load/save
│   ├── main.py                    # Qt application entry point
│   ├── core/
│   │   ├── state_machine.py       # Pure state machine & time accounting
│   │   └── controller.py          # Qt workers & session orchestration
│   ├── detectors/
│   │   ├── presence.py            # Local webcam + MediaPipe/OpenCV detection
│   │   └── app_blocker.py         # Process & window-title blocklist matcher
│   ├── storage/
│   │   └── database.py            # SQLite session persistence
│   └── ui/
│       ├── main_window.py         # Main desktop UI
│       ├── mini_window.py         # Compact always-on-top floating clock
│       └── settings_dialog.py     # Settings & blocklist editor
└── tests/                         # Pytest unit tests
```

## Running Tests

```powershell
uv run pytest
```

## Running the App

```powershell
uv run faceclock
```

## Building the Standalone Windows App

```powershell
.\build_app.ps1
```

This outputs `dist\FaceClock\FaceClock.exe` with the MediaPipe `face_landmarker.task` model bundled. When run as a packaged `.exe`, configuration and SQLite session history are stored in `%LOCALAPPDATA%\FaceClock`.
