Dr. Unslopovich's diagnosis
Verdict: The dark main window holds together well, but the light theme breaks contrast in the mini clock, settings, and combo boxes while cards inside cards and tracked-caps headers give the layout a generated template accent.
Stack: Python 3.11 + PySide6 (Qt 6) on Windows 11 (DWM Acrylic backdrop)
Reviewed: MainWindow, MiniClockWindow, SettingsDialog, InsightsDialog (core tasks: starting/pausing a camera-tracked study session and checking breakdown/insights) from a running app in Midnight Glass (dark) and Nordic Frost (Light)
Score: 17/24 Outpatient  Task path 4 · Truth 4 · Native fit 3 · States 3 · Access 1 · Specificity 2
Performance: Not profiled. Static leads: `MainWindow._on_preview_frame` scales a `QImage` on the GUI thread every preview frame (`main_window.py:665`); `InsightsDialog` queries SQLite synchronously during `__init__`.

Critical
- src/faceclock/ui/mini_window.py:76-85 `self.time_label` and `self.today_val` hardcode `color: #e2e2e8;` instead of `t.text_primary`, making the timer and today total nearly unreadable white-on-white in `Nordic Frost (Light)` -> apply `t.text_primary` and `t.text_secondary` inside `_apply_card_style` (and update `today_cap` and `hint_label` too).
- src/faceclock/ui/settings_dialog.py:116 `title` hardcodes `color: #e2e2e8;` and `settings_dialog.py` QSS was not inspected/verified in light mode -> bind `title` and dialog labels to `get_theme(...).text_primary` so `SettingsDialog` stays legible in `Nordic Frost (Light)`.

Noticeable
- src/faceclock/ui/glass_theme.py (`QComboBox`) `Target: Off` and `General` combo boxes in `MainWindow` keep dark charcoal backgrounds inside `Nordic Frost (Light)` -> style `QComboBox` and `QComboBox QAbstractItemView` from `t.btn_bg`, `t.text_primary`, and `t.btn_border`.
- src/faceclock/ui/insights_dialog.py:180-210 The `Done` button renders with the default pale-blue system focus fill while `Export CSV...` and `Export Markdown...` use dark glass pills, and KPI values hardcode `#34D399` instead of `t.accent_light` -> use consistent button roles (`setAutoDefault(False)` or themed primary style) and theme tokens.
- src/faceclock/ui/main_window.py:420-476 Cards inside cards (`nested-cards`): `SESSION BREAKDOWN` wraps 3 bordered `glassWell` boxes, `RECENT SESSIONS` wraps a bordered `QListWidget`, and `LIVE AI CAMERA` wraps a bordered `preview_label` -> drop the inner borders or use subtle divider hairlines / background contrast without double 1px borders.
- src/faceclock/ui/main_window.py:415-456 & settings_dialog.py:153-210 Tracked uppercase section headers (`SESSION BREAKDOWN`, `RECENT SESSIONS`, `LIVE AI CAMERA`, `01. AI VISION & CALIBRATION`) and decorative dots (`● AWAY`, `● BLOCKED`, `● MANUAL`) read like a generated dashboard template -> use sentence-case headings without `01.`/`02.` prefixes and remove static dots on non-status breakdown categories.
- src/faceclock/ui/main_window.py:665 (suspected) `QPixmap.fromImage(q_image).scaled(...)` runs on the main UI thread for every camera preview frame -> move scaling or keep frame rate capped if UI lag appears during high-res webcam capture.

Minor
- src/faceclock/ui/settings_dialog.py:117 Subtitle `"Configure AI vision, calibration, Pomodoro, photo audit, and blocklists"` repeats the `"Settings & Detection Preferences"` title -> remove the subtitle or replace it with a single concise scope note.
- src/faceclock/ui/mini_window.py:130-142 In `QWidget.grab()` (and when DWM Acrylic is unavailable), `MiniClockWindow` disabled `Start` button blends into the translucent surface in dark mode -> give `disabled` buttons at least 35% contrast against `t.card_top` / `t.well_bg`.

Worth keeping
- Primary action path (`Start Study`, `Pause`, `+ Time Stop`, `Stop & Save`) stays pinned along the bottom dock with clear disabled states when idle.
- `LIVE AI CAMERA` preview expands cleanly when maximized while header badges (`Ollama: Off`, `ON-DEVICE AI`) stay fixed-height and aligned.
- `MainWindow` top bar (`FaceClock`, `Ctrl+Alt+F`, `Insights & Photos`, `Mini Clock`, `Settings`) keeps every core destination one click away.

Not checked
- Performance not profiled (no Qt frame-time or startup profiling run).
- `SettingsDialog` and `InsightsDialog` were not screenshotted in `Nordic Frost (Light)`.
- Keyboard-only tab order, screen-reader accessibility names (`QAccessible`), and 150%/200% Windows DPI text scaling were not tested.
- `unslop-anything` JS/Swift/Kotlin static detector (`scripts/detect.js`) does not support `.py` files (`filesScanned: 0`).
