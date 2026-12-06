# FaceClock — Version 1 Summary & Version 2 Roadmap

## Version 1 (Archived at `M:\Dev\backup\FaceClock-v1`, Git tag `v1.0`)
- MediaPipe FaceLandmarker + YuNet + Haar fallback, YOLOv8n phone detector, optional Ollama VLM, eye-closed wake-up chime, 5s camera fallback.
- App/window blocker, SQLite sessions & snapshots, CSV/Markdown export, Focus Studio 5-theme UI, Ambient Mixer, Mini Clock HUD.

---

## Version 2 Plan (Tightened Cut)

### Milestone 1A — Data Correctness, Transparency & Safe Defaults
1. **Streak Fix & Migration:** Decouple `streak_minimum_minutes` (default `20m`) from stretch `daily_goal_minutes` (`120m`), recompute streaks from existing history, and earn 1 streak freeze per 7-day streak.
2. **Exact Timestamped Study Intervals:** Store `(started_at, ended_at, state)` intervals in SQLite (`session_intervals`) so overnight sessions credit exact active minutes per calendar date.
3. **Pause Event Telemetry:** Log every pause with `(timestamp, reason, yaw, pitch, ear, corrected)` to `pause_events` for threshold tuning.
4. **Plain-Language Pause Reason:** Show clear reasons on Focus Studio & Mini Clock (`"Looking away"`, `"Blocked: YouTube"`), with diagnostic details (`yaw`/`pitch`/`ear`) on hover/demand.
5. **Explicit `Lecture` Profile & Whole-Word Allowlist:** Add a `Lecture` focus profile (where YouTube/learning platforms aren't blocked) and whole-word matching (`lecture`, `course`, `tutorial`, `opencourseware`, `khan academy`, `nptel`) instead of broad substrings.
6. **Privacy-First Audit Defaults:** Set `enable_study_snapshots = False` by default, add **Pause-only capture** opt-in, retention auto-cleanup, and 1-click **Delete All Audit Data**.

### Milestone 1B — Detection, Preview Performance & Virtual-Cam Fallback
1. **Smooth 24–30 fps Preview:** Decouple preview rendering from ~5–8 fps AI inference and pre-scale off the GUI thread.
2. **Adaptive Low-Power Mode:** Sample at ~1 fps when state is stable, waking up immediately to full rate the moment face presence or state changes.
3. **Provisional Pitch-Scaled Eye Alarm:** Instead of disabling the eye-closed alarm when looking down (nodding-off blind spot), apply a longer delay when `pitch` is down; finalize thresholds after testing reading/writing/screen postures.
4. **Washed-Out Virtual-Cam Fallback:** Detect bright/low-edge washed-out gradient placeholder frames from Phone Link in the 5s camera fallback.
5. **Recorded Benchmark Harness:** Evaluate false-pause rate and pause/resume latency across reading, coding, 2nd monitor, and notebook test clips.

### Milestone 2 — Guided Calibration, Recovery & Grouped Preferences (Pure PySide6)
1. **Guided Activity Calibration:** Short multi-posture onboarding/calibration (main screen, 2nd monitor, **reading down at notebook** for EAR baseline) with live pause-threshold preview.
2. **1-Click Pause Recovery:** **"Add Time Back"** (updating `session_intervals` without double-counting) and **"Allow for this session"** right on Focus Studio & Mini Clock.
3. **Grouped, Auto-Saving Preferences:** Pure PySide6 grouped cards (no GPL `PySide6-Fluent-Widgets` dependency, full 5-theme compatibility), auto-save on change, **Reset to Defaults**, **Advanced** section, per-subject overrides, and persistent `"Camera on · Processed locally · Zero cloud"` privacy banner.
4. **Clarify "Time Stops":** Rename/subtitle to **Checkpoints (`+ Checkpoint`)**.

### Milestone 3 — Direct Phone Camera
1. **Built-in IP / MJPEG / RTSP Phone Camera:** Direct connection (DroidCam / IP Webcam style) with local-network privacy explainer during setup.
