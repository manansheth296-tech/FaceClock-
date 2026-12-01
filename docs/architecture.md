# FaceClock Architecture

## Overview

FaceClock separates pure timer/state logic, background detection workers, SQLite persistence, and the PySide6 desktop UI so each layer can be tested independently.

```text
PresenceWorker (QThread, ~2 FPS) ──► StudyController ──► StudyStateMachine
AppBlockerWorker (QThread, ~0.5 Hz) ──┘        │
                                               ├──► SessionDatabase (SQLite)
                                               └──► MainWindow / MiniClockWindow
```

## Study State Machine

`src/faceclock/core/state_machine.py` implements `StudyStateMachine` with five explicit states:

| State | Meaning | Counts Toward |
| :--- | :--- | :--- |
| `IDLE` | Session not started | Nothing |
| `STUDYING` | Present/attentive and no blocked apps | `active_study_seconds` |
| `PAUSED_AWAY` | No face / not attentive past grace period | `paused_away_seconds` |
| `PAUSED_BLOCKED_APP` | Blocked process or window keyword detected | `paused_blocked_seconds` |
| `PAUSED_MANUAL` | User clicked **Pause** | `paused_manual_seconds` |

### Precedence Rules
1. **Manual Pause**: `PAUSED_MANUAL` is never overridden by camera presence or app-unblocking until the user clicks **Resume**.
2. **Blocked App / Site**: `PAUSED_BLOCKED_APP` takes precedence over `STUDYING` and `PAUSED_AWAY`. Closing the blocked app/site automatically returns to `STUDYING` (if present) or `PAUSED_AWAY`.
3. **Hysteresis**: Transitioning `STUDYING -> PAUSED_AWAY` requires `away_grace_seconds` of continuous absence; transitioning `PAUSED_AWAY -> STUDYING` requires `return_confirm_seconds` of continuous presence.

## AI Vision Pipeline

`src/faceclock/detectors/presence.py` supports two modes:
- **`landmarker` (default)**: Uses `mediapipe.tasks.vision.FaceLandmarker` (`models/face_landmarker.task`) to extract 2D facial landmarks (nose tip, chin, eye corners, mouth corners), solves 3D head pose via `cv2.solvePnP`, and checks Euler angles (`yaw`, `pitch`) against configurable thresholds.
- **`presence_only`**: Uses OpenCV's built-in `haarcascade_frontalface_default.xml` for simple face presence without head-pose angle checks.
