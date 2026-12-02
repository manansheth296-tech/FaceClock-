Dr. Unslopovich's diagnosis
Verdict: FaceClock's main window, mini clock, settings, and insights now read cleanly across dark and light themes, with only a couple of hardcoded theme colors left on hidden or painted elements.
Stack: Python 3.11 + PySide6 (Qt 6) on Windows 11 (DWM Acrylic backdrop)
Reviewed: MainWindow, MiniClockWindow, SettingsDialog, InsightsDialog (against `.unslop-anything/chart.md`) from live captures in Midnight Glass (dark) and Nordic Frost (Light)
Score: 21/24 Discharged  Task path 4 · Truth 4 · Native fit 4 · States 3 · Access 3 · Specificity 3
Performance: Not profiled. Static lead: `MainWindow._on_preview_frame` scales a `QImage` on the GUI thread every preview frame (`src/faceclock/ui/main_window.py:665`).

Minor
- src/faceclock/ui/main_window.py:240-245 `self.pomo_badge` (hidden until Pomodoro alerts are enabled) hardcodes `#93C5FD` text on `rgba(59, 130, 246, 0.20)` -> bind it to `t.accent_light` / `t.accent_tint_bg` in `_apply_ui_theme()` for light-mode contrast.
- src/faceclock/ui/insights_dialog.py:56-91 `WeeklyBarChart.paintEvent` hardcodes `#282a2e` grid lines, `#adc6ff` goal line, and `#4edea3`/`#00a572` bar gradient -> pass `UITheme` into `WeeklyBarChart` so chart bars and goal line match the active theme.

Waived
- `glass-everywhere`: Semi-translucent Liquid Glass cards and Windows DWM Acrylic kept per `.unslop-anything/chart.md`.

Worth keeping
- Clear light and dark contrast across `MainWindow`, `MiniClockWindow`, `SettingsDialog`, and `InsightsDialog`.
- Single-layer glass cards with borderless inset wells, sentence-case headings, and a pinned bottom action dock.
- Maximized `MainWindow` expands the `Live AI Camera` stage without stretching header badges.

Not checked
- Performance not profiled (no Qt frame-time or startup profiling run).
- `SettingsDialog` and `InsightsDialog` were screenshotted in `Nordic Frost (Light)` after the last edit, while `Midnight Glass` was verified prior to the final dialog edit.
- Keyboard-only tab order, screen-reader accessibility names (`QAccessible`), and 150%/200% Windows DPI scaling were not tested.
- `unslop-anything` JS/Swift/Kotlin static detector (`scripts/detect.js`) does not support `.py` files (`filesScanned: 0`).
