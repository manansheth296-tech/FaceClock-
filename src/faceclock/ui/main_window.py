"""Main PySide6 window for FaceClock (Stitch Fluent Focus Kinetic UI)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, Qt
from PySide6.QtGui import QCloseEvent, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QProgressBar,
    QPushButton,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from faceclock.core.controller import StudyController, UIStateSnapshot, format_duration
from faceclock.core.state_machine import StudyState
from faceclock.storage.database import StudySessionRecord
from faceclock.ui.insights_dialog import InsightsDialog
from faceclock.ui.mini_window import MiniClockWindow
from faceclock.ui.settings_dialog import SettingsDialog

_WM_HOTKEY = 0x0312
_HOTKEY_ID = 0xFA01
_MOD_ALT = 0x0001
_MOD_CONTROL = 0x0002
_VK_F = 0x46


class _GlobalHotkeyFilter(QAbstractNativeEventFilter):
    """Listens for Windows WM_HOTKEY (Ctrl+Alt+F) to toggle Pause/Resume."""

    def __init__(self, callback) -> None:
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, event_type, message):  # type: ignore[override]
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == _WM_HOTKEY and msg.wParam == _HOTKEY_ID:
                self._callback()
                return True, 0
        return False, 0


def _make_stat_well(title: str, dot_color: str) -> tuple[QFrame, QLabel]:
    well = QFrame()
    well.setStyleSheet(
        "QFrame { background-color: #0c0e12; border: 1px solid #282a2e; border-radius: 10px; }"
    )
    lay = QVBoxLayout(well)
    lay.setContentsMargins(10, 7, 10, 7)
    lay.setSpacing(2)

    t_lbl = QLabel(f"● {title}")
    t_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    t_lbl.setStyleSheet(
        f"font-size: 10px; font-weight: 700; color: {dot_color};"
        "border: none; background: transparent; letter-spacing: 0.4px;"
    )

    v_lbl = QLabel("00:00:00")
    v_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    v_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        "font-size: 13px; font-weight: 700; color: #e2e2e8; border: none; background: transparent;"
    )

    lay.addWidget(t_lbl)
    lay.addWidget(v_lbl)
    return well, v_lbl


def _build_session_item_widget(rec: StudySessionRecord) -> QWidget:
    widget = QWidget()
    widget.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(widget)
    lay.setContentsMargins(6, 5, 6, 5)
    lay.setSpacing(4)

    total = max(
        1.0,
        rec.active_study_seconds + rec.paused_away_seconds + rec.paused_blocked_seconds,
    )
    eff_pct = int(round((rec.active_study_seconds / total) * 100))

    top = QHBoxLayout()
    ts_lbl = QLabel(f"{rec.started_at.replace('T', ' ')}  •  {rec.subject}")
    ts_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        "font-size: 11px; color: #c2c6d6; font-weight: 600;"
    )
    act_lbl = QLabel(f"{format_duration(rec.active_study_seconds)} active")
    act_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        "font-size: 11px; color: #4edea3; font-weight: 700;"
    )
    top.addWidget(ts_lbl)
    top.addStretch()
    top.addWidget(act_lbl)
    lay.addLayout(top)

    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(eff_pct)
    bar.setTextVisible(False)
    bar.setFixedHeight(5)
    bar.setStyleSheet(
        """
        QProgressBar { background-color: #282a2e; border: none; border-radius: 2px; }
        QProgressBar::chunk { background-color: #4edea3; border-radius: 2px; }
        """
    )
    lay.addWidget(bar)

    bot = QHBoxLayout()
    det_lbl = QLabel(
        f"Away: {format_duration(rec.paused_away_seconds)}   "
        f"Blocked: {format_duration(rec.paused_blocked_seconds)}"
    )
    det_lbl.setStyleSheet("font-size: 10px; color: #8c909f;")
    eff_lbl = QLabel(f"{eff_pct}% Eff.")
    eff_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #4edea3;")
    bot.addWidget(det_lbl)
    bot.addStretch()
    bot.addWidget(eff_lbl)
    lay.addLayout(bot)

    return widget


class MainWindow(QMainWindow):
    """Primary desktop window for FaceClock."""

    def __init__(self, controller: StudyController) -> None:
        super().__init__()
        self.controller = controller
        self.mini_window = MiniClockWindow(always_on_top=controller.config.always_on_top_mini)

        self.setWindowTitle("FaceClock — AI Study Timer")
        self.resize(560, 790)
        self._apply_theme()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(11)

        # Header & Today / Streak badges
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title = QLabel("FaceClock")
        title.setStyleSheet("font-size: 20px; font-weight: 800; color: #e2e2e8;")
        subtitle = QLabel("Automated Focus Audit • Hotkey: Ctrl+Alt+F")
        subtitle.setStyleSheet("font-size: 11px; font-weight: 600; color: #8c909f;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)

        self.streak_label = QLabel("0d streak")
        self.streak_label.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #f59e0b;"
            "background-color: #1a1c20; border: 1px solid #282a2e;"
            "border-radius: 10px; padding: 6px 10px;"
        )
        self.today_label = QLabel("TODAY: 00:00:00")
        self.today_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 11px; font-weight: 700; color: #4edea3;"
            "background-color: #1a1c20; border: 1px solid #282a2e;"
            "border-radius: 10px; padding: 6px 12px;"
        )
        header_row.addLayout(title_col)
        header_row.addStretch()
        header_row.addWidget(self.streak_label)
        header_row.addWidget(self.today_label)
        root.addLayout(header_row)

        # Main Timer Card
        clock_card = QFrame()
        clock_card.setObjectName("card")
        card_layout = QVBoxLayout(clock_card)
        card_layout.setContentsMargins(18, 14, 18, 14)
        card_layout.setSpacing(9)

        top_badge_row = QHBoxLayout()
        self.status_badge = QLabel("●  IDLE — Ready to study")
        self.pomo_badge = QLabel("")
        self.pomo_badge.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #adc6ff;"
            "background-color: #00285d; border-radius: 10px; padding: 4px 10px;"
        )
        self.pomo_badge.setVisible(False)
        self.subject_combo = QComboBox()
        for tag in controller.config.subject_tags:
            self.subject_combo.addItem(tag)
        self.subject_combo.setCurrentText(controller.config.active_subject)
        self.subject_combo.currentTextChanged.connect(self.controller.set_active_subject)
        self.subject_combo.setStyleSheet(
            "background-color: #0c0e12; color: #c2c6d6; border: 1px solid #282a2e;"
            "border-radius: 8px; padding: 3px 8px; font-size: 11px; font-weight: 600;"
        )

        self.target_combo = QComboBox()
        for label, mins in (("Target: Off", 0), ("Stop: 25m", 25), ("Stop: 45m", 45), ("Stop: 60m", 60), ("Stop: 90m", 90)):
            self.target_combo.addItem(label, mins)
        self.target_combo.currentIndexChanged.connect(
            lambda: self.controller.set_target_stop_minutes(int(self.target_combo.currentData() or 0))
        )
        self.target_combo.setStyleSheet(
            "background-color: #0c0e12; color: #c2c6d6; border: 1px solid #282a2e;"
            "border-radius: 8px; padding: 3px 8px; font-size: 11px; font-weight: 600;"
        )

        top_badge_row.addWidget(self.status_badge)
        top_badge_row.addStretch()
        top_badge_row.addWidget(self.pomo_badge)
        top_badge_row.addWidget(self.target_combo)
        top_badge_row.addWidget(self.subject_combo)
        card_layout.addLayout(top_badge_row)

        self.clock_label = QLabel("00:00:00")
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 52px; font-weight: 700; letter-spacing: 1px; color: #e2e2e8;"
            "background: transparent; border: none;"
        )
        card_layout.addWidget(self.clock_label)

        # Daily Goal Progress Bar (full-width below label)
        goal_col = QVBoxLayout()
        goal_col.setSpacing(4)
        self.goal_lbl = QLabel("Daily Goal: 0% of 120m")
        self.goal_lbl.setStyleSheet(
            "font-size: 10px; font-weight: 600; color: #8c909f; background: transparent; border: none;"
        )
        self.goal_bar = QProgressBar()
        self.goal_bar.setRange(0, 100)
        self.goal_bar.setTextVisible(False)
        self.goal_bar.setFixedHeight(6)
        self.goal_bar.setStyleSheet(
            """
            QProgressBar { background-color: #282a2e; border: none; border-radius: 3px; }
            QProgressBar::chunk { background-color: #4edea3; border-radius: 3px; }
            """
        )
        goal_col.addWidget(self.goal_lbl)
        goal_col.addWidget(self.goal_bar)
        card_layout.addLayout(goal_col)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(8)
        away_chip, self.away_val_label = _make_stat_well("AWAY", "#f59e0b")
        blocked_chip, self.blocked_val_label = _make_stat_well("BLOCKED", "#ffb4ab")
        manual_chip, self.manual_val_label = _make_stat_well("MANUAL", "#d0bcff")
        chips_row.addWidget(away_chip)
        chips_row.addWidget(blocked_chip)
        chips_row.addWidget(manual_chip)
        card_layout.addLayout(chips_row)

        self.stops_label = QLabel("")
        self.stops_label.setWordWrap(True)
        self.stops_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 10px; font-weight: 600; color: #adc6ff;"
            "background-color: #0c0e12; border: 1px solid #282a2e;"
            "border-radius: 8px; padding: 5px 8px;"
        )
        self.stops_label.setVisible(False)
        card_layout.addWidget(self.stops_label)

        root.addWidget(clock_card)

        # Live Landmark Wireframe / Camera Preview Card
        self.preview_card = QFrame()
        self.preview_card.setObjectName("card")
        prev_lay = QVBoxLayout(self.preview_card)
        prev_lay.setContentsMargins(14, 10, 14, 10)
        prev_lay.setSpacing(6)

        prev_hdr = QHBoxLayout()
        prev_title = QLabel("LIVE AI CAMERA")
        prev_title.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #c2c6d6; border: none; background: transparent;"
        )
        self.ollama_badge = QLabel("● Ollama: Off")
        self.ollama_badge.setStyleSheet(
            "font-size: 9px; font-weight: 700; color: #8c909f; background-color: #282a2e;"
            "border-radius: 6px; padding: 2px 7px;"
        )
        inf_badge = QLabel("ON-DEVICE INFERENCE")
        inf_badge.setStyleSheet(
            "font-size: 9px; font-weight: 700; color: #4edea3; background-color: #003824;"
            "border-radius: 6px; padding: 2px 7px;"
        )
        prev_hdr.addWidget(prev_title)
        prev_hdr.addStretch()
        prev_hdr.addWidget(self.ollama_badge)
        prev_hdr.addWidget(inf_badge)
        prev_lay.addLayout(prev_hdr)

        self.preview_label = QLabel("Camera preview will appear here when started")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setFixedHeight(150)
        self.preview_label.setStyleSheet(
            "background-color: #0c0e12; border: 1px solid #282a2e;"
            "border-radius: 10px; color: #8c909f; font-size: 11px; font-weight: 600;"
        )
        prev_lay.addWidget(self.preview_label)

        prev_ftr = QHBoxLayout()
        self.priv_note_lbl = QLabel("No frames saved to disk • Zero cloud")
        self.priv_note_lbl.setStyleSheet(
            "font-size: 10px; color: #8c909f; border: none; background: transparent;"
        )
        self.ai_label = QLabel("AI Vision: Camera idle")
        self.ai_label.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #4edea3; border: none; background: transparent;"
        )
        prev_ftr.addWidget(self.priv_note_lbl)
        prev_ftr.addStretch()
        prev_ftr.addWidget(self.ai_label)
        prev_lay.addLayout(prev_ftr)

        self.preview_card.setVisible(controller.config.show_camera_preview)
        root.addWidget(self.preview_card)

        # Primary Controls
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)
        self.start_btn = QPushButton("Start Study")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self.controller.start_session)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setObjectName("blueBtn")
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._on_pause_resume)

        self.lap_btn = QPushButton("+ Time Stop")
        self.lap_btn.setEnabled(False)
        self.lap_btn.clicked.connect(lambda: self.controller.record_time_stop())

        self.stop_btn = QPushButton("Stop && Save")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.controller.stop_and_save)

        ctrl_row.addWidget(self.start_btn, stretch=2)
        ctrl_row.addWidget(self.pause_btn, stretch=1)
        ctrl_row.addWidget(self.lap_btn, stretch=1)
        ctrl_row.addWidget(self.stop_btn, stretch=1)
        root.addLayout(ctrl_row)

        # Secondary Toolbar
        tool_row = QHBoxLayout()
        self.preview_chk = QCheckBox("Preview")
        self.preview_chk.setChecked(controller.config.show_camera_preview)
        self.preview_chk.toggled.connect(self._on_preview_toggled)

        self.insights_btn = QPushButton("Insights && Photos")
        self.insights_btn.clicked.connect(self._open_insights)

        self.mini_btn = QPushButton("Mini Clock")
        self.mini_btn.clicked.connect(self._switch_to_mini)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.clicked.connect(self._open_settings)

        tool_row.addWidget(self.preview_chk)
        tool_row.addStretch()
        tool_row.addWidget(self.insights_btn)
        tool_row.addWidget(self.mini_btn)
        tool_row.addWidget(self.settings_btn)
        root.addLayout(tool_row)

        # Recent Sessions Header
        hist_hdr = QHBoxLayout()
        hist_title = QLabel("RECENT STUDY SESSIONS")
        hist_title.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #c2c6d6; letter-spacing: 0.5px;"
        )
        self.session_count_lbl = QLabel("0 recorded")
        self.session_count_lbl.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #c2c6d6;"
            "background-color: #282a2e; border-radius: 8px; padding: 2px 8px;"
        )
        sqlite_lbl = QLabel("Auto-saved to SQLite")
        sqlite_lbl.setStyleSheet("font-size: 10px; color: #8c909f;")
        hist_hdr.addWidget(hist_title)
        hist_hdr.addWidget(self.session_count_lbl)
        hist_hdr.addStretch()
        hist_hdr.addWidget(sqlite_lbl)
        root.addLayout(hist_hdr)

        self.sessions_list = QListWidget()
        self.sessions_list.setStyleSheet(
            """
            QListWidget {
                background-color: #1a1c20;
                border: 1px solid #282a2e;
                border-radius: 12px;
                padding: 4px;
                color: #c2c6d6;
            }
            QListWidget::item { border-bottom: 1px solid #282a2e; }
            QListWidget::item:selected { background-color: #282a2e; }
            """
        )
        root.addWidget(self.sessions_list, stretch=1)

        # Signals
        self.controller.snapshot_changed.connect(self._on_snapshot)
        self.controller.preview_frame_ready.connect(self._on_preview_frame)
        self.controller.sessions_changed.connect(self._on_sessions_changed)
        self.controller.pomodoro_alert.connect(self._show_tray_alert)
        self.controller.distraction_nudge.connect(self._show_tray_alert)
        self.controller.target_stop_reached.connect(self._show_tray_alert)
        self.controller.ollama_status_changed.connect(self._on_ollama_status)
        self.mini_window.expand_requested.connect(self._switch_to_main)
        self.mini_window.pause_resume_requested.connect(self.controller.toggle_pause)
        self.mini_window.time_stop_requested.connect(lambda: self.controller.record_time_stop())
        self.mini_window.stop_requested.connect(self.controller.stop_and_save)

        self._setup_tray()
        self._register_global_hotkey()

        self._on_sessions_changed(self.controller.get_recent_sessions())
        self.controller._emit_snapshot()

    def _setup_tray(self) -> None:
        self.tray_icon = QSystemTrayIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon),
            self,
        )
        self.tray_icon.setToolTip("FaceClock — AI Study Timer")
        menu = QMenu()
        menu.addAction("Show Main Window", self._switch_to_main)
        menu.addAction("Mini Clock", self._switch_to_mini)
        menu.addAction("Pause / Resume", self.controller.toggle_pause)
        menu.addSeparator()
        menu.addAction("Quit", self.close)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(
            lambda reason: self._switch_to_main()
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick
            else None
        )
        self.tray_icon.show()

    def _register_global_hotkey(self) -> None:
        self._hotkey_registered = False
        self._hotkey_filter = _GlobalHotkeyFilter(self.controller.toggle_pause)
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._hotkey_filter)
        try:
            ok = ctypes.windll.user32.RegisterHotKey(  # type: ignore[attr-defined]
                None,
                _HOTKEY_ID,
                _MOD_CONTROL | _MOD_ALT,
                _VK_F,
            )
            self._hotkey_registered = bool(ok)
        except Exception:
            self._hotkey_registered = False

    def _show_tray_alert(self, msg: str) -> None:
        if self.tray_icon.isVisible():
            self.tray_icon.showMessage("FaceClock", msg, QSystemTrayIcon.MessageIcon.Information, 4000)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #111317;
                color: #e2e2e8;
                font-family: 'Segoe UI', sans-serif;
            }
            QFrame#card {
                background-color: #1a1c20;
                border: 1px solid #282a2e;
                border-radius: 14px;
            }
            QCheckBox { color: #c2c6d6; font-size: 12px; font-weight: 600; }
            QPushButton {
                background-color: #1e2024;
                color: #e2e2e8;
                border: 1px solid #333539;
                border-radius: 10px;
                padding: 9px 12px;
                font-weight: 600;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #282a2e; border-color: #424754; }
            QPushButton:disabled {
                color: #555966;
                background-color: #16181c;
                border-color: #24262b;
            }
            QPushButton#primaryBtn {
                background-color: #00a572;
                color: #002113;
                border: none;
                font-weight: 700;
            }
            QPushButton#primaryBtn:hover { background-color: #4edea3; }
            QPushButton#primaryBtn:disabled { background-color: #1e2024; color: #555966; }
            QPushButton#blueBtn {
                background-color: #adc6ff;
                color: #001a42;
                border: none;
                font-weight: 700;
            }
            QPushButton#blueBtn:hover { background-color: #d8e2ff; }
            QPushButton#blueBtn:disabled { background-color: #1e2024; color: #555966; }
            """
        )

    def _on_pause_resume(self) -> None:
        if self.controller.machine.state == StudyState.PAUSED_MANUAL:
            self.controller.resume_manual()
        else:
            self.controller.pause_manual()

    def _on_preview_toggled(self, checked: bool) -> None:
        self.preview_card.setVisible(checked)
        self.controller.set_show_preview(checked)

    def _switch_to_mini(self) -> None:
        self.hide()
        self.mini_window.show()

    def _switch_to_main(self) -> None:
        self.mini_window.hide()
        self.show()
        self.raise_()

    def _open_insights(self) -> None:
        InsightsDialog(self.controller, self).exec()

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.controller.config, self)
        self.controller.calibration_updated.connect(dlg.update_calibration)
        try:
            if dlg.exec():
                self.controller.apply_config(dlg.build_config())
        finally:
            self.controller.calibration_updated.disconnect(dlg.update_calibration)

    def _on_preview_frame(self, q_image: object) -> None:
        if isinstance(q_image, QImage):
            pix = QPixmap.fromImage(q_image).scaled(
                self.preview_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.preview_label.setPixmap(pix)
        else:
            self.preview_label.setText("Camera preview hidden")

    def _on_sessions_changed(self, records: list[StudySessionRecord]) -> None:
        self.sessions_list.clear()
        self.session_count_lbl.setText(f"{len(records)} recorded")
        if not records:
            self.sessions_list.addItem("No saved sessions yet. Click Start Study!")
            return
        for rec in records:
            item = QListWidgetItem()
            widget = _build_session_item_widget(rec)
            item.setSizeHint(widget.sizeHint())
            self.sessions_list.addItem(item)
            self.sessions_list.setItemWidget(item, widget)

    def _on_snapshot(self, snap: UIStateSnapshot) -> None:
        self.clock_label.setText(format_duration(snap.active_seconds))
        self.today_label.setText(f"TODAY: {format_duration(snap.today_total_seconds)}")
        self.streak_label.setText(f"{snap.streak_days}d streak")
        self.away_val_label.setText(format_duration(snap.away_seconds))
        self.blocked_val_label.setText(format_duration(snap.blocked_seconds))
        self.manual_val_label.setText(format_duration(snap.manual_seconds))
        self.ai_label.setText(snap.ai_status)
        if self.controller.config.enable_study_snapshots:
            interval_s = int(self.controller.config.snapshot_interval_seconds)
            self.priv_note_lbl.setText(f"Local audit snapshots every {interval_s}s • Zero cloud")
        else:
            self.priv_note_lbl.setText("No frames saved to disk • Zero cloud")

        if snap.daily_goal_seconds > 0:
            pct = min(100, int((snap.today_total_seconds / snap.daily_goal_seconds) * 100))
            done_m = int(snap.today_total_seconds // 60)
            goal_mins = int(snap.daily_goal_seconds // 60)
            rem_m = max(0, goal_mins - done_m)
            self.goal_lbl.setText(
                f"Daily Goal: {pct}% of {goal_mins}m  •  {done_m}m done, {rem_m}m left"
            )
            self.goal_bar.setValue(pct)
        else:
            self.goal_lbl.setText("Daily Goal: Off")
            self.goal_bar.setValue(0)

        if snap.pomodoro_enabled and snap.state != StudyState.IDLE:
            phase = "BREAK" if snap.pomodoro_is_break else "FOCUS"
            self.pomo_badge.setText(f"{phase} {format_duration(snap.pomodoro_remaining_seconds)}")
            self.pomo_badge.setVisible(True)
        else:
            self.pomo_badge.setVisible(False)

        badge_styles = {
            StudyState.IDLE: ("●  IDLE — Ready to study", "#282a2e", "#8c909f"),
            StudyState.STUDYING: ("●  STUDYING — Timer active", "#003824", "#4edea3"),
            StudyState.PAUSED_AWAY: ("●  PAUSED — Left desk / not attentive", "#3b2800", "#f59e0b"),
            StudyState.PAUSED_BLOCKED_APP: (
                f"●  PAUSED — Blocked ({snap.blocked_reason or 'Distraction'})",
                "#690005",
                "#ffb4ab",
            ),
            StudyState.PAUSED_MANUAL: ("●  PAUSED — Manual pause", "#340080", "#d0bcff"),
        }
        text, bg, fg = badge_styles[snap.state]
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: none; border-radius: 12px;"
            "padding: 5px 12px; font-weight: 700; font-size: 11px;"
        )

        is_idle = snap.state == StudyState.IDLE
        self.start_btn.setEnabled(is_idle)
        self.stop_btn.setEnabled(not is_idle)
        self.lap_btn.setEnabled(not is_idle)
        self.pause_btn.setEnabled(not is_idle)
        self.pause_btn.setText("Resume" if snap.state == StudyState.PAUSED_MANUAL else "Pause")

        if snap.time_stops:
            recent = snap.time_stops[-3:]
            summary = "  •  ".join(
                f"{s.label} {format_duration(s.elapsed_seconds)} (+{format_duration(s.split_seconds)})"
                for s in recent
            )
            self.stops_label.setText(f"Stops ({len(snap.time_stops)}):  {summary}")
            self.stops_label.setVisible(True)
        else:
            self.stops_label.setVisible(False)

        self._on_ollama_status(snap.ollama_status)
        self.mini_window.update_snapshot(snap)

    def _on_ollama_status(self, status: str) -> None:
        if status.startswith("Connected"):
            bg, fg = "#003824", "#4edea3"
        elif status.startswith("Starting"):
            bg, fg = "#3b2800", "#f59e0b"
        elif status == "Offline":
            bg, fg = "#690005", "#ffb4ab"
        else:
            bg, fg = "#282a2e", "#8c909f"
        self.ollama_badge.setText(f"● Ollama: {status}")
        self.ollama_badge.setStyleSheet(
            f"font-size: 9px; font-weight: 700; color: {fg}; background-color: {bg};"
            "border-radius: 6px; padding: 2px 7px;"
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        if getattr(self, "_hotkey_registered", False):
            try:
                ctypes.windll.user32.UnregisterHotKey(None, _HOTKEY_ID)  # type: ignore[attr-defined]
            except Exception:
                pass
        self.tray_icon.hide()
        self.mini_window.close()
        self.controller.shutdown()
        super().closeEvent(event)
