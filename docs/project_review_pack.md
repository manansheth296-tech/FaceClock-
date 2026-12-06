# FaceClock — Complete Project Overview, V1 Summary, V2 Roadmap & Feedback Pack

> **Purpose of this document:** A single, self-contained pack you can share with a UI/UX designer, developer, or product reviewer to get comprehensive feedback on **FaceClock**—covering the product vision, **Version 1** (current build), **Version 2** (planned roadmap), UI/UX architecture, and specific areas where feedback is most helpful.

---

## 1. Product Vision & Problem Statement
**FaceClock** is a **100% local, privacy-first Windows desktop study timer**.
Traditional study timers (Pomodoro apps, screen-time trackers) only count elapsed wall-clock time or keyboard/mouse activity—which fails when you are reading a physical book, writing in a notebook, watching a lecture, or when you walk away without pausing.

FaceClock solves this by:
1. **Verifying real desk presence & attention** via on-device AI vision (webcam frames are processed in memory and discarded unless optional local audit snapshots are enabled).
2. **Automatically pausing** when you leave your desk, look away past a grace period, pick up/use your phone, or open distracting apps/websites (games, Steam, Discord, YouTube, Instagram, etc.).
3. **Keeping you in flow** with an always-on-top Mini Clock HUD, built-in Ambient Soundscape Mixer, Pomodoro cycle alerts, daily goals/streaks, and weekly analytics.

### Tech Stack & Platform Constraints
* **OS:** Windows 10 / 11 (packaged as a standalone `.exe` + Windows Installer Wizard via PyInstaller)
* **UI Framework:** Python **PySide6 (Qt 6 Widgets)** styled with **QSS (Qt Style Sheets)**, native `QPainter` charts, and Windows 11 DWM Acrylic/glass effects (`glass_theme.py`).
* **AI / Vision:** MediaPipe FaceLandmarker, OpenCV YuNet, Haar Cascade fallback, YOLOv8n ONNX (phone detection), optional local Ollama VLM (`moondream`).
* **Storage & Audio:** Local SQLite (`faceclock_sessions.db`), `sounddevice` / Qt audio for the Ambient Mixer.

---

## 2. Version 1 — What Is Built Today (Git tag `v1.0`)

### A. Core AI Presence, Attention & Safety Nets
* **Multi-Tier Local Face & Attention Detection (`presence.py`):**
  * **MediaPipe FaceLandmarker (`VIDEO` mode)** + `cv2.solvePnP` 3D head-pose estimation (`yaw` / `pitch`) and Eye Aspect Ratio (`ear`) eye-closure detection.
  * Automatic fallbacks: **OpenCV YuNet** → **Haar Cascade**.
* **Phone Detection (`phone_detector.py`):**
  * Local **YOLOv8n ONNX** via OpenCV DNN, interleaved every 4th frame with 2-tick smoothing to catch phone distractions.
* **Optional Local GPU VLM Check (`vlm_checker.py`):**
  * Optional Ollama vision check (`moondream` pinned to VRAM with `num_gpu: 99`, `num_ctx: 1024`, `keep_alive: 15m`) for deeper context checks.
* **Eye-Closed Wake-Up Alarm (`controller.py`):**
  * Keeps the study timer running if your eyes close, then plays an ascending chime + Windows tray alert after a configurable number of seconds (prevents accidental napping at the desk).
* **Smart Debouncing & Precedence (`state_machine.py`):**
  * `away_grace_seconds` (default `8s`) prevents false pauses from brief glances; `return_confirm_seconds` (default `2s`) confirms you are back before resuming.
  * **5 Explicit States:**
    1. `IDLE` — Session not started
    2. `STUDYING` — Present/attentive and no blocked apps (`active_study_seconds`)
    3. `PAUSED_AWAY` — Left desk / not attentive past grace period (`paused_away_seconds`)
    4. `PAUSED_BLOCKED_APP` — Blocked process or window keyword active (`paused_blocked_seconds`, takes precedence over `STUDYING` & `PAUSED_AWAY`)
    5. `PAUSED_MANUAL` — User clicked Pause or pressed `Ctrl+Alt+F` (`paused_manual_seconds`, never auto-overridden)
* **Camera Fallback (`controller.py`):**
  * 5-second timeout fallback from primary camera to backup integrated webcam on disconnect, black frames, or frozen frames (e.g., Phone Link virtual camera stalls).

### B. Distraction Blocking, Persistence & Audio
* **App & Multi-Monitor Window Blocker (`app_blocker.py`):**
  * Monitors running `.exe` processes (e.g., `steam.exe`, `valorant.exe`, `discord.exe`) and visible window titles across all monitors (e.g., `youtube`, `instagram`, `reddit`, `netflix`).
  * Includes **Focus Profiles**: `Deep Study`, `Light Focus` / `Coding`, and `Custom`.
  * Distraction nudge notification if a blocked app remains open past `15s`.
* **SQLite Session Persistence & Analytics (`database.py`):**
  * Stores sessions with subject tags (`General`, `Coding`, `Math`, `Reading`, `Exam Prep`) and proportional midnight day-splitting for overnight sessions.
  * Tracks daily totals, daily goal progress, and multi-day streaks.
  * **Study Photo Audit (`snapshots/`):** Periodic local webcam snapshots tagged with state (`Studying`, `Away`, `Blocked`) and reason so users can review their focus.
  * **Exports:** CSV and Markdown session exports.
* **Ambie-Style Ambient Mixer (`ambient_mixer.py`, `ambient_view.py`):**
  * 6 simultaneous looping soundscapes (*Deep Focus Mask*, *Ocean & Pier*, *Fireplace*, *Book Library*, *Coffee Shop*, *Gentle Rain*) with real field recordings, 16:9 cover art cards, floating shadows, per-track volume sliders, master volume, and a sleep/listening timer.

### C. Current UI & Desktop Experience (Focus Studio)
* **Main Window (`main_window.py`) — Left Navigation Rail Architecture:**
  * 4 top-level views: **Focus Studio** (timer, live camera wireframe preview, daily goal, stat wells, recent sessions), **Ambient Mixer**, **Insights & Audit** (7-day bar chart, KPIs, CSV/MD export, 3-column Study Photo Audit grid), and **Preferences**.
  * **5 Built-in Themes (`glass_theme.py`):** `Midnight Glass` (dark), `Aurora Forest` (dark), `Warm Espresso` (dark), `Nordic Frost (Light)`, and `Obsidian Rose` (dark).
  * **Desktop Integration:** Global `Ctrl+Alt+F` Pause/Resume hotkey, Windows System Tray icon & menu, streak reminder, notification toggle, and minimize-to-mini-clock toggle.
* **Mini Clock HUD (`mini_window.py`):**
  * Always-on-top, frameless, multi-monitor draggable floating pill showing active timer, status dot, Today's total, Pause/Resume, End, **Time Stops (`+ Stop`)**, and `↗ Main` restore button.

---

## 3. Version 2 — Planned Roadmap & Improvements

### 1. Smooth Preview & Performance
* Decouple **live camera preview rendering** (`24–30 fps`) from **AI inference cadence** (`~5–8 fps`), and pre-scale frames off the GUI thread to eliminate UI/preview lag.

### 2. "Enhanced CPU Vision" Mode (No GPU / No Ollama Required)
* Upgrade the `YuNet` + `MediaPipe` CPU pipeline into a calibrated **Enhanced CPU Vision** tier:
  * Use **YuNet 5-point geometry** (eye-nose symmetry & vertical nose-mouth ratio) as a pose-aware partner to MediaPipe rather than a bare bounding-box fallback.
  * Desk-realistic default tolerances (`yaw ±48°`, `pitch down -50°`) + an optional **1-click "Calibrate My Desk Posture"** button so looking at a 2nd monitor or writing in a notebook doesn't falsely pause.
  * Keep Ollama GPU VLM strictly optional and off by default so FaceClock runs smoothly on any laptop without a dedicated GPU.

### 3. Direct Phone Camera & Multi-Camera Angles
* **Direct Phone Link / IP Camera (`http://.../video` or RTSP):** Built-in support for using old Android/iOS phones directly over Wi-Fi/USB (like DroidCam / IP Webcam) without flaky virtual camera drivers.
* **Improved Virtual-Cam Failure Detection:** Catch washed-out/clipped white gradient placeholder frames (`> 92%` bright/saturated or low edge entropy) in addition to black and frozen frames.
* **Optional Dual-Camera ("Either Angle") Mode:** Connect a secondary camera angle; if Primary loses your face (e.g., turned toward a 2nd monitor), Secondary confirms you're still at your desk.

### 4. Redesigned Preferences: Grouped, Auto-Saving & Per-Category Presets
* **Grouped Cards & Auto-Save:** Reorganize Preferences into clean cards (**Cameras**, **CPU Vision & Alerts**, **Focus & Notifications**, **Profiles & Blocking**) that auto-save on change (removing the manual "Save" button).
* **Per-Category Presets (`General`, `Coding`, `Math`, `Reading`):** Each subject tag stores its own preset (e.g., `Coding`: wider yaw, VLM off, strict app blocker; `Reading`/`Math`: wider downward pitch, eye wake-up alarm on).
* **Dynamic Ollama Model Picker:** Auto-populate available local vision models from `ollama list` + custom model input when VLM is enabled.

### 5. Bug Fixes & Refinements
* **Streak Stability:** Separate the streak-qualification minimum (e.g., `15 min` or `30 min` studied) from the stretch `Daily Goal` (`120 min`) so raising/lowering your goal never wipes an active streak.
* **Prediction-Tagged Snapshot Filenames:** Quietly include `present` / `away` in saved snapshot filenames (no extra UI).

---

## 4. What We Want Your Feedback On

When reviewing FaceClock (and any attached screenshots), please share honest thoughts on:

### UI & Visual Design
1. **First Impression & Visual Hierarchy:** On the Focus Studio home screen, is the active timer, current AI state, and daily goal immediately clear, or does it feel cluttered?
2. **Themes & Contrast:** How do the 5 themes (especially `Midnight Glass` vs. `Nordic Frost (Light)`) feel? Are any badges, labels, or cards hard to read?
3. **Mini Clock HUD:** Is the floating pill compact enough to stay pinned over a browser/IDE while still showing everything you need (`timer`, `state`, `Time Stops`, `Today`)?
4. **Preferences & Insights:** Does the V2 plan to split Preferences into auto-saving grouped cards solve the density of the current Settings page? What would make **Weekly Insights** or **Study Photo Audit** more useful?

### Features & Product Scope
5. **Feature Fit vs. Bloat:** Which features feel essential vs. distracting or unnecessary? (e.g., *Ambient Mixer*, *Study Photo Audit*, *Eye-Closed Wake-Up Alarm*, *Time Stops*, *Phone Detection*, *VLM Check*).
6. **Desk Ergonomics & False Pauses:** Do the V2 ideas (*1-click "Calibrate My Desk Posture"*, *per-subject presets* for Coding vs. Reading, *Dual-Camera Either Angle*) solve real-world study habits, or is anything missing?
7. **Privacy & Trust:** Does the UI communicate clearly enough that video/audio/snapshots stay 100% local on the user's machine?
8. **What's Missing?** If you were using FaceClock daily to study or work, what is the #1 thing you would change, remove, or add?
