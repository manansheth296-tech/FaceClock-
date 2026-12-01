# FaceClock — UI Design Brief & Handoff Document

## 1. What Is FaceClock?
**FaceClock** is a privacy-first, local Windows desktop study timer. It uses on-device AI vision (MediaPipe Face Landmarker + YuNet/OpenCV head-pose & eye-closure detection, plus optional local Ollama VLM check) to verify that the user is present and attentive at their desk. It automatically pauses when the user leaves or opens distracting apps/websites (Steam, games, Discord, YouTube, Instagram, etc.), tracks daily goals & streaks, supports Pomodoro cycles, and provides a weekly analytics dashboard and local Study Photo Audit timeline.

**Core Brand Feel:** Focused, kinetic, calm, trustworthy, and privacy-respecting (on-device inference, zero cloud transmission).

---

## 2. Technical Constraints & Current Visual Direction
* **Platform:** Windows Desktop (includes System Tray icon, tray notifications, and global hotkey `Ctrl+Alt+F`).
* **UI Framework:** Python **PySide6 (Qt 6 Widgets)** styled with **QSS (Qt Style Sheets)** and native `QPainter` (for the weekly bar chart).
* **Typography:**
  * UI text: `Segoe UI` (or clean sans-serif)
  * Timers, KPIs, calibration & timestamps: `JetBrains Mono` / `Consolas` (monospace/tabular numerals so digits do not jitter while ticking).
* **Styling Notes for Qt (QSS):**
  * Prefer crisp 1px borders (`#282a2e`), subtle surface layering (`#111317` base, `#1a1c20` card, `#0c0e12` inset well), and rounded corners (`8px–12px`) over heavy CSS drop shadows or backdrop blurs (limited in Qt Widgets).
* **Current Aesthetic:** Dark kinetic focus theme ("Fluent Focus Kinetic"):
  * **Background:** `#111317` | **Card:** `#1a1c20` | **Inset Well:** `#0c0e12` | **Border:** `#282a2e`
  * **Primary Accent (Studying / Emerald):** `#4edea3` (button `#00a572`)
  * **Secondary Accent (Manual Pause / Blue):** `#adc6ff` / `#4d8eff` | **Purple Badge:** `#d0bcff`
  * **Warning (Away / Streak / Amber):** `#f59e0b`
  * **Danger (Blocked / Coral Red):** `#ffb4ab` (badge bg `#690005`)
* **Target Window Sizes:**
  * **Main Window:** `560 × 790 px`
  * **Mini Floating Clock:** `268 × 114 px` (frameless, draggable, always-on-top)
  * **Insights & Study Photos Dialog:** `680 × 560 px` (tabbed modal)
  * **Settings Dialog:** `520 × 680 px` (scrollable modal)

---

## 3. Screens & Required UI Components

### Screen 1: Main Window (`560 × 790 px`)
1. **Header Bar**
   * **Title & Subtitle:** `FaceClock` + `Automated Focus Audit • Hotkey: Ctrl+Alt+F`
   * **Streak Pill:** e.g., `0d streak` (amber accent)
   * **Today's Total Pill:** `TODAY: 00:00:00` (monospace, emerald accent)
2. **Primary Timer Card**
   * **Top Badge Row:**
     * **Live State Badge** (5 states — see Section 4)
     * **Pomodoro Phase Badge** *(visible when Pomodoro is enabled & session is active)*: `FOCUS 00:00:00` or `BREAK 00:00:00`
     * **Subject Tag Dropdown:** `General`, `Coding`, `Math`, `Reading`, `Exam Prep`
   * **Main Active Timer:** Large `00:00:00` display (active study time only).
   * **Daily Goal Progress Row:** `Daily Goal: X% of 120m` (or `Daily Goal: Off`) + horizontal progress bar.
   * **3 Stat Wells (Breakdown):**
     * `● AWAY` (`00:00:00`, amber)
     * `● BLOCKED` (`00:00:00`, coral red)
     * `● MANUAL` (`00:00:00`, purple)
3. **Live Landmark Wireframe / Camera Preview Card** *(collapsible via `Preview` toggle)*
   * **Header:** `LIVE LANDMARK WIREFRAME` + `ON-DEVICE INFERENCE` pill.
   * **Video Feed Container:** `~150 px` height, 4:3 aspect-ratio webcam feed with annotated face/pose overlay.
   * **Footer:** `Raw feed not stored • Zero cloud transmission` + live `ai_status` text (e.g., `AI Vision: Camera idle`).
4. **Primary Action Controls**
   * **Start Study** (primary emerald CTA; enabled only when `IDLE`)
   * **Pause** / **Resume** (blue CTA; toggles label on manual pause; disabled when `IDLE`)
   * **Stop & Save** (neutral button; ends session & saves to SQLite; disabled when `IDLE`)
5. **Secondary Toolbar**
   * **Preview** checkbox (toggles Camera Preview card)
   * **Insights & Photos** button (opens Screen 3)
   * **Mini Clock** button (hides Main Window, shows Screen 2)
   * **Settings** button (opens Screen 4)
6. **Recent Study Sessions List**
   * **Header:** `RECENT STUDY SESSIONS` + count pill (`0 recorded`) + `Auto-saved to SQLite` caption.
   * **Session Item Card:**
     * Top row: `YYYY-MM-DD HH:MM:SS  •  <Subject>` and `<HH:MM:SS> active`
     * Middle: Mini efficiency progress bar (`0–100%`)
     * Bottom row: `Away: HH:MM:SS   Blocked: HH:MM:SS` and `<X>% Eff.`

---

### Screen 2: Mini Floating Clock (`268 × 114 px`, Frameless, Always-on-Top, Draggable)
A compact HUD users keep pinned over their work:
* **Top Row:** Status dot + label (`● Idle`, `● Studying`, `● Away`, `● Blocked`, `● Paused`) + `↗ Main` restore button.
* **Middle Row:** Large `00:00:00` active timer + right-aligned `TODAY` (`0h 00m`).
* **Bottom Row:** `Pause` / `Resume` button, `End` (Stop & Save) button, and right-aligned status hint (`Standby`, etc.).

---

### Screen 3: Insights & Study Photos Dialog (`680 × 560 px`, Tabbed Modal)
1. **Tab 1 — Weekly Dashboard & Export**
   * **3 KPI Cards:** `LAST 7 DAYS` (`HH:MM:SS`), `DAILY AVERAGE` (`HH:MM:SS`), `CURRENT STREAK` (`N days`).
   * **Weekly Bar Chart Card:** `ACTIVE STUDY MINUTES (LAST 7 DAYS)` — 7-day bar chart (`MM-DD` x-axis, minutes y-axis).
   * **Export Actions:** `Export CSV...` and `Export Markdown...` buttons.
2. **Tab 2 — Study Photo Audit**
   * **Info Banner:** Explains periodic local snapshots captured during sessions to verify studying vs. distracted moments.
   * **3-Column Scrollable Grid:** Each snapshot card displays:
     * Thumbnail (`185 × 120 px`)
     * Timestamp + color-coded state (`STUDYING`, `PAUSED_AWAY`, `PAUSED_BLOCKED_APP`)
     * Reason caption (e.g., `Attentive`, `Looking away`, `Blocked: YouTube`)

---

### Screen 4: Settings Dialog (`520 × 680 px`, Scrollable Modal)
1. **AI Vision & Calibration**
   * **Detection Model** dropdown: `AI Attention + Presence (MediaPipe + YuNet)` / `Presence Only (YuNet / OpenCV)`
   * **Live Calibration Readout:** Monospace status bar updating in real time (`Live Calibration: Yaw +X.X°  |  Pitch +Y.Y°  |  Eye Z.ZZ`, or `No face detected in frame`)
   * **3 Timing/Camera Cards:** `Camera Index` (`0–10`), `Away Grace` (`1.0–120.0 s`), `Return Confirm` (`0.5–30.0 s`)
   * **Auto-Start Toggle:** `Hands-free Auto-Start when seated at desk (3s)`
   * **GPU VLM Check Row:** `Enable GPU VLM Smart Check (Ollama)` checkbox + `Model:` text input (default `moondream`)
2. **Goals, Pomodoro & Study Photo Audit**
   * **3 Spin Cards:** `Daily Goal` (`10–720 min`), `Pomodoro Work` (`5–180 min`), `Break` (`1–60 min`)
   * **Pomodoro Toggle:** `Enable Pomodoro Work / Break Cycle Alerts`
   * **Photo Audit Row:** `Capture periodic Study Audit Photos locally` checkbox + `Every:` interval (`10–600 s`)
3. **Focus Profiles & Distraction Blocking**
   * **Focus Profile** dropdown: `Deep Study`, `Coding`, `Custom` (auto-populates the blocklists below)
   * **Background Window Toggle:** `Pause even if blocked site/app is in a background window`
   * **Side-by-Side Editors:** `Blocked Executables (N)` and `Blocked Sites / Keywords (N)`
4. **Dialog Footer:** `Reset Defaults` (left), `Cancel` & `Save Changes` (right).

---

### System Tray & Notifications (Windows)
* **System Tray Icon & Context Menu:** Show/Hide Main Window, Pause/Resume, Stop & Save, Quit.
* **Toast / Tray Alerts:** Distraction nudge when a blocked app stays open past `15s`, and Pomodoro work/break transition alerts.

---

## 4. Application States & Edge Cases (Must Design All)

| State | Main Window Badge Text | Mini Clock Text | Primary Controls State |
| :--- | :--- | :--- | :--- |
| **IDLE** | `●  IDLE — Ready to study` | `● Idle` | `Start Study` enabled; `Pause` & `Stop & Save` disabled |
| **STUDYING** | `●  STUDYING — Timer active` | `● Studying` | `Start Study` disabled; `Pause` & `Stop & Save` enabled |
| **PAUSED_AWAY** | `●  PAUSED — Left desk / not attentive` | `● Away` | `Start Study` disabled; `Pause` & `Stop & Save` enabled |
| **PAUSED_BLOCKED_APP** | `●  PAUSED — Blocked (<reason>)` | `● Blocked` | `Start Study` disabled; `Pause` & `Stop & Save` enabled |
| **PAUSED_MANUAL** | `●  PAUSED — Manual pause` | `● Paused` | `Start Study` disabled; `Resume` & `Stop & Save` enabled |

### Required Edge / Empty States
* **Empty Session History:** `"No saved sessions yet. Click Start Study!"`
* **Empty Photo Audit:** `"No study photos captured yet. Start a session with Study Snapshots enabled in Settings!"`
* **Missing Snapshot Image:** `"Image deleted"` placeholder inside the `185 × 120` thumbnail frame.
* **Camera Unavailable / Read Failed:** Clear error state in the AI Vision status line.
* **Long Blocked Reason:** Handle long app/window names inside the `PAUSED — Blocked (<reason>)` badge without overflowing or clipping the card.

---

## 5. Deliverables Requested from Designer
1. **Figma (or design file)** covering all 4 screens + all 5 state variants + empty/error states.
2. **Design Token Sheet:** Hex colors (surfaces, borders, text, and all 5 state accents), font families/sizes/weights, spacing, and border radii.
3. **Exported Assets (SVG / PNG / `.ico`):** App icon (for Windows `.exe` & System Tray) and UI icons (Start, Pause, Resume, Stop, Insights/Chart, Camera/Preview, Mini Clock, Settings, Streak flame, Export).
