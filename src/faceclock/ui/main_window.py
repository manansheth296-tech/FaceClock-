"""Cockpit Instrument Focus Studio shell (asymmetric layout, Ctrl+K palette, zero gradients)."""

from __future__ import annotations

import ctypes
from dataclasses import replace
from datetime import datetime
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QByteArray, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QImage, QKeySequence, QPixmap, QShortcut, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from faceclock.audio.ambient_mixer import AmbientMixer
from faceclock.config import AppConfig
from faceclock.core.controller import StudyController, UIStateSnapshot, format_duration
from faceclock.core.state_machine import StudyState
from faceclock.storage.database import StudySessionRecord
from faceclock.ui.ambient_view import AmbientView
from faceclock.ui.command_palette import CommandPaletteDialog, PaletteCommand
from faceclock.ui.glass_theme import THEMES, UITheme, build_studio_qss, enable_windows_acrylic, get_theme
from faceclock.ui.insights_dialog import InsightsView
from faceclock.ui.mini_window import MiniClockWindow
from faceclock.ui.settings_dialog import SettingsView
from faceclock.ui.widgets import AIPipelineStrip, CockpitClockWidget, ToggleSwitch


class _GlobalHotkeyFilter(QAbstractNativeEventFilter):
    """Windows WM_HOTKEY filter for Ctrl+Alt+P (pause/resume) & Ctrl+Alt+S (mini toggle)."""

    def __init__(self, on_pause_toggle: object, on_mini_toggle: object) -> None:
        super().__init__()
        self._on_pause = on_pause_toggle
        self._on_mini = on_mini_toggle

    def nativeEventFilter(self, event_type: QByteArray | bytes, message: object) -> tuple[bool, int]:
        if sys.platform != "win32":
            return False, 0
        try:
            msg = ctypes.wintypes.MSG.from_address(int(message))  # type: ignore[arg-type]
            if msg.message == 0x0312:
                if msg.wParam == 1 and callable(self._on_pause):
                    self._on_pause()
                elif msg.wParam == 2 and callable(self._on_mini):
                    self._on_mini()
        except Exception:
            pass
        return False, 0


def _build_session_item_widget(rec: StudySessionRecord, theme: UITheme) -> QWidget:
    row = QWidget()
    row.setStyleSheet("background: transparent;")
    lay = QHBoxLayout(row)
    lay.setContentsMargins(10, 6, 10, 6)
    lay.setSpacing(10)

    try:
        dt = datetime.fromisoformat(rec.started_at)
        date_str = dt.strftime("%b %d · %H:%M")
    except ValueError:
        date_str = rec.started_at[:16].replace("T", " ")

    subj_pill = QLabel(rec.subject.upper())
    subj_pill.setStyleSheet(
        f"background-color: {theme.accent_tint_bg}; color: {theme.accent_light};"
        f"border: 1px solid {theme.accent_tint_border}; border-radius: 2px;"
        "padding: 2px 6px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
        "font-size: 10px; font-weight: 700;"
    )
    date_lbl = QLabel(date_str)
    date_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {theme.text_primary};")

    active_lbl = QLabel(format_duration(rec.active_study_seconds))
    active_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        f"font-size: 12px; font-weight: 700; color: {theme.accent_light};"
    )
    away_lbl = QLabel(f"AWY {format_duration(rec.paused_away_seconds)}")
    away_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        f"font-size: 10px; color: {theme.text_secondary};"
    )

    lay.addWidget(subj_pill)
    lay.addWidget(date_lbl)
    lay.addStretch()
    lay.addWidget(away_lbl)
    lay.addWidget(active_lbl)
    return row


class MainWindow(QMainWindow):
    """FaceClock Cockpit Instrument main window."""

    def __init__(self, controller: StudyController) -> None:
        super().__init__()
        self.controller = controller
        self._theme = get_theme(controller.config.theme)
        self._recent_records: list[StudySessionRecord] = []
        self._last_snapshot: UIStateSnapshot | None = None
        self._nav_buttons: list[QPushButton] = []

        self.setWindowTitle("FaceClock — Focus Instrument")
        self.resize(1140, 720)
        self.setMinimumSize(940, 620)

        self.mini_window = MiniClockWindow(
            always_on_top=True,
            theme_name=controller.config.theme,
        )

        root_widget = QWidget()
        root_widget.setObjectName("studioRoot")
        self.setCentralWidget(root_widget)

        shell = QHBoxLayout(root_widget)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        shell.addWidget(self._build_nav_rail())

        content_wrap = QWidget()
        content_wrap.setStyleSheet("background: transparent;")
        content_lay = QVBoxLayout(content_wrap)
        content_lay.setContentsMargins(16, 14, 16, 14)
        content_lay.setSpacing(10)

        self.stack = QStackedWidget()
        self.ambient_mixer = AmbientMixer(self)
        self.studio_page = self._build_studio_page()
        self.ambient_view = AmbientView(self.ambient_mixer, controller.config.theme, self)
        self.insights_view = InsightsView(self.controller)
        self.settings_view = SettingsView(
            self.controller.config,
            embedded=True,
            phone_cam_server=self.controller.phone_cam_server,
        )
        self.settings_view.config_saved.connect(self._on_embedded_settings_saved)
        self.settings_view.calibration_requested.connect(self._open_calibration_wizard)
        self.settings_view.guide_requested.connect(self._open_camera_guide)

        self.stack.addWidget(self.studio_page)
        self.stack.addWidget(self.ambient_view)
        self.stack.addWidget(self.insights_view)
        self.stack.addWidget(self.settings_view)
        content_lay.addWidget(self.stack, stretch=1)
        shell.addWidget(content_wrap, stretch=1)

        # Wire controller & mini window signals
        self.mini_window.expand_requested.connect(self._switch_to_main)
        self.mini_window.pause_resume_requested.connect(self._on_mini_pause_start)
        self.mini_window.stop_requested.connect(self.controller.stop_and_save)
        self.mini_window.time_stop_requested.connect(self.controller.record_time_stop)
        self.mini_window.add_time_back_requested.connect(self.controller.add_time_back)
        self.mini_window.allow_session_requested.connect(self.controller.allow_for_this_session)

        self.controller.snapshot_changed.connect(self._on_snapshot)
        self.controller.preview_frame_ready.connect(self._on_preview_frame)
        self.controller.secondary_preview_frame_ready.connect(self._on_secondary_preview_frame)
        self.controller.sessions_changed.connect(self._on_sessions_changed)
        self.controller.calibration_updated.connect(self.settings_view.update_calibration)
        self.controller.pomodoro_alert.connect(self._show_tray_alert)
        self.controller.distraction_nudge.connect(self._show_tray_alert)
        self.controller.ollama_status_changed.connect(self._on_ollama_status)
        self.controller.target_stop_reached.connect(self._show_tray_alert)
        self.controller.eye_wakeup_triggered.connect(self._on_eye_wakeup)

        self._setup_tray()
        self._register_global_hotkeys()
        self._register_local_shortcuts()
        self._apply_ui_theme(controller.config.theme)
        self._set_active_page(0)
        self._on_sessions_changed(self.controller.get_recent_sessions())
        self.controller._emit_snapshot()

    def _build_nav_rail(self) -> QFrame:
        t = self._theme
        rail = QFrame()
        rail.setObjectName("navRail")
        rail.setFixedWidth(190)
        lay = QVBoxLayout(rail)
        lay.setContentsMargins(12, 16, 12, 14)
        lay.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(6)
        self.brand_lbl = QLabel("FACECLOCK")
        self.brand_lbl.setStyleSheet(
            f"font-size: 16px; font-weight: 800; letter-spacing: 1px; color: {t.text_primary};"
        )
        self.ver_badge = QLabel("INST-03")
        self.ver_badge.setStyleSheet(
            f"background-color: {t.accent_tint_bg}; color: {t.accent_light};"
            f"border: 1px solid {t.accent_tint_border}; border-radius: 2px;"
            "padding: 1px 5px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 9px; font-weight: 700;"
        )
        brand_row.addWidget(self.brand_lbl)
        brand_row.addWidget(self.ver_badge)
        brand_row.addStretch()
        lay.addLayout(brand_row)
        lay.addSpacing(10)

        for idx, label in enumerate(
            ("[1]  Studio", "[2]  Ambient", "[3]  Insights", "[4]  Preferences")
        ):
            btn = QPushButton(label)
            btn.setObjectName("navBtn")
            btn.clicked.connect(lambda _=False, i=idx: self._set_active_page(i))
            self._nav_buttons.append(btn)
            lay.addWidget(btn)

        lay.addSpacing(8)
        self.cmd_btn = QPushButton("Command Palette  Ctrl+K")
        self.cmd_btn.clicked.connect(self._open_command_palette)
        lay.addWidget(self.cmd_btn)

        lay.addStretch()

        summary_well = QFrame()
        summary_well.setObjectName("glassWell")
        s_lay = QVBoxLayout(summary_well)
        s_lay.setContentsMargins(10, 8, 10, 8)
        s_lay.setSpacing(3)
        self.rail_today_lbl = QLabel("TODAY  00:00:00")
        self.rail_today_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {t.accent_light};"
        )
        self.rail_streak_lbl = QLabel("STREAK 0d")
        self.rail_streak_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 600; color: {t.text_secondary};"
        )
        s_lay.addWidget(self.rail_today_lbl)
        s_lay.addWidget(self.rail_streak_lbl)
        lay.addWidget(summary_well)

        theme_lbl = QLabel("CHASSIS THEME")
        theme_lbl.setStyleSheet(
            f"font-size: 10px; font-weight: 700; letter-spacing: 0.6px; color: {t.text_secondary};"
        )
        self.quick_theme_combo = QComboBox()
        for name in THEMES.keys():
            self.quick_theme_combo.addItem(name)
        self.quick_theme_combo.setCurrentText(
            self.controller.config.theme if self.controller.config.theme in THEMES else "Midnight Glass"
        )
        self.quick_theme_combo.currentTextChanged.connect(self._on_quick_theme_changed)
        lay.addWidget(theme_lbl)
        lay.addWidget(self.quick_theme_combo)

        self.mini_btn = QPushButton("Pop-out Mini  Ctrl+M")
        self.mini_btn.clicked.connect(self._switch_to_mini)
        lay.addWidget(self.mini_btn)
        return rail

    def _build_studio_page(self) -> QWidget:
        t = self._theme
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # Top workspace bar
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)
        self.studio_heading = QLabel("FOCUS STUDIO")
        self.studio_heading.setStyleSheet(
            f"font-size: 18px; font-weight: 800; letter-spacing: 0.6px; color: {t.text_primary};"
        )

        self.subject_combo = QComboBox()
        self.subject_combo.setMinimumWidth(120)
        for tag in self.controller.config.subject_tags:
            self.subject_combo.addItem(tag)
        self.subject_combo.setCurrentText(self.controller.config.active_subject)
        self.subject_combo.currentTextChanged.connect(self.controller.set_active_subject)

        self.profile_badge = QLabel(f"PROFILE: {self.controller.config.active_profile.upper()}")
        self.profile_badge.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px;"
            "padding: 4px 8px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 700; color: {t.text_secondary};"
        )

        self.pomo_badge = QLabel("FOCUS 50:00")
        self.pomo_badge.setVisible(False)
        self.pomo_badge.setStyleSheet(
            f"background-color: {t.accent_tint_bg}; color: {t.accent_light};"
            f"border: 1px solid {t.accent_tint_border}; border-radius: 2px;"
            "padding: 4px 8px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 10px; font-weight: 700;"
        )

        self.ollama_badge = QLabel("VLM: OFF")
        self.ollama_badge.setVisible(False)

        top_bar.addWidget(self.studio_heading)
        top_bar.addStretch()
        top_bar.addWidget(self.subject_combo)
        top_bar.addWidget(self.profile_badge)
        top_bar.addWidget(self.pomo_badge)
        top_bar.addWidget(self.ollama_badge)
        root.addLayout(top_bar)

        # Asymmetric 6 : 4 Cockpit Split
        split = QHBoxLayout()
        split.setSpacing(12)

        # LEFT COLUMN (60%): Instrument Readout + Pipeline Strip + Actions + Log
        left_col = QVBoxLayout()
        left_col.setSpacing(10)

        hero_card = QFrame()
        hero_card.setObjectName("stageSurface")
        hero_lay = QVBoxLayout(hero_card)
        hero_lay.setContentsMargins(16, 14, 16, 14)
        hero_lay.setSpacing(10)

        status_row = QHBoxLayout()
        self.status_badge = QLabel("STBY  //  READY TO STUDY")
        self.goal_lbl = QLabel("GOAL 0%")
        self.goal_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        status_row.addWidget(self.status_badge)
        status_row.addStretch()
        status_row.addWidget(self.goal_lbl)
        hero_lay.addLayout(status_row)

        self.cockpit_clock = CockpitClockWidget(t)
        hero_lay.addWidget(self.cockpit_clock)

        # Inline telemetry strip (replaces 3 identical feature cards)
        self.inline_telemetry = QLabel("ACT 00:00:00   |   AWY 00:00:00   |   BLK 00:00:00")
        self.inline_telemetry.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        hero_lay.addWidget(self.inline_telemetry)

        # Live AI Pipeline Strip
        self.pipeline_strip = AIPipelineStrip(t)
        hero_lay.addWidget(self.pipeline_strip)

        # Primary Actions
        act_row = QHBoxLayout()
        act_row.setSpacing(6)
        self.start_btn = QPushButton("Start Study")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.setMinimumHeight(36)
        self.start_btn.clicked.connect(self.controller.start_session)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setMinimumHeight(36)
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._on_pause_resume)

        self.lap_btn = QPushButton("+ Checkpoint")
        self.lap_btn.setMinimumHeight(36)
        self.lap_btn.setEnabled(False)
        self.lap_btn.setToolTip("Mark a study checkpoint")
        self.lap_btn.clicked.connect(lambda: self.controller.record_time_stop())

        self.stop_btn = QPushButton("Stop && Save")
        self.stop_btn.setMinimumHeight(36)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.controller.stop_and_save)

        act_row.addWidget(self.start_btn, stretch=2)
        act_row.addWidget(self.pause_btn, stretch=1)
        act_row.addWidget(self.lap_btn, stretch=1)
        act_row.addWidget(self.stop_btn, stretch=1)
        hero_lay.addLayout(act_row)

        # 1-Click Recovery row
        rec_row = QHBoxLayout()
        rec_row.setSpacing(6)
        self.add_back_btn = QPushButton("Add Time Back")
        self.add_back_btn.setObjectName("recoveryBtn")
        self.add_back_btn.setVisible(False)
        self.add_back_btn.clicked.connect(lambda: self.controller.add_time_back())

        self.allow_session_btn = QPushButton("Allow for this session")
        self.allow_session_btn.setObjectName("recoveryBtn")
        self.allow_session_btn.setVisible(False)
        self.allow_session_btn.clicked.connect(lambda: self.controller.allow_for_this_session())
        rec_row.addWidget(self.add_back_btn)
        rec_row.addWidget(self.allow_session_btn)
        rec_row.addStretch()
        hero_lay.addLayout(rec_row)

        self.stops_label = QLabel("")
        self.stops_label.setVisible(False)
        self.stops_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 600; color: {t.text_secondary};"
        )
        hero_lay.addWidget(self.stops_label)
        left_col.addWidget(hero_card)

        # Session Log Card
        hist_card = QFrame()
        hist_card.setObjectName("stageSurface")
        hist_lay = QVBoxLayout(hist_card)
        hist_lay.setContentsMargins(14, 10, 14, 10)
        hist_lay.setSpacing(6)
        hist_hdr = QHBoxLayout()
        self.hist_title = QLabel("SESSION LOG")
        self.hist_title.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.7px; color: {t.text_secondary};"
        )
        self.session_count_lbl = QLabel("0 recorded")
        self.session_count_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; color: {t.text_secondary};"
        )
        hist_hdr.addWidget(self.hist_title)
        hist_hdr.addStretch()
        hist_hdr.addWidget(self.session_count_lbl)
        hist_lay.addLayout(hist_hdr)

        self.sessions_list = QListWidget()
        self.sessions_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sessions_list.setMinimumHeight(110)
        hist_lay.addWidget(self.sessions_list, stretch=1)
        left_col.addWidget(hist_card, stretch=1)

        split.addLayout(left_col, stretch=6)

        # RIGHT COLUMN (40%): Optical Viewfinder Card
        self.preview_card = QFrame()
        self.preview_card.setObjectName("stageSurface")
        prev_lay = QVBoxLayout(self.preview_card)
        prev_lay.setContentsMargins(14, 12, 14, 12)
        prev_lay.setSpacing(8)

        prev_hdr = QHBoxLayout()
        prev_hdr.setSpacing(8)
        self.prev_title = QLabel("OPTICAL VIEWFINDER")
        self.prev_title.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.7px; color: {t.text_secondary};"
        )
        self.guide_btn = QPushButton("Phone / Dual Guide")
        self.guide_btn.setFixedHeight(24)
        self.guide_btn.clicked.connect(self._open_camera_guide)
        self.preview_chk = ToggleSwitch("Preview", accent_hex=t.accent_light, is_dark=t.is_dark)
        self.preview_chk.setChecked(self.controller.config.show_camera_preview)
        self.preview_chk.toggled.connect(self._on_preview_toggled)
        prev_hdr.addWidget(self.prev_title)
        prev_hdr.addStretch()
        prev_hdr.addWidget(self.guide_btn)
        prev_hdr.addWidget(self.preview_chk)
        prev_lay.addLayout(prev_hdr)

        prev_split = QHBoxLayout()
        prev_split.setSpacing(8)
        self.preview_label = QLabel("CAM 1  //  STANDBY\nPress Start Study to initialize optical sensor")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumHeight(320)
        self.preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px;"
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"color: {t.text_secondary}; font-size: 11px; font-weight: 600;"
        )
        self.secondary_preview_label = QLabel("CAM 2  //  DUAL")
        self.secondary_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.secondary_preview_label.setMinimumHeight(320)
        self.secondary_preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.secondary_preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px;"
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"color: {t.text_secondary}; font-size: 11px; font-weight: 600;"
        )
        self.secondary_preview_label.setVisible(self.controller.config.enable_dual_camera)
        prev_split.addWidget(self.preview_label, stretch=1)
        prev_split.addWidget(self.secondary_preview_label, stretch=1)
        prev_lay.addLayout(prev_split, stretch=1)

        prev_foot = QHBoxLayout()
        self.ai_label = QLabel("Sensor idle")
        self.ai_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 700; color: {t.accent_light};"
        )
        self.priv_note_lbl = QLabel("LOCAL ONLY // ZERO CLOUD")
        self.priv_note_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; color: {t.text_secondary};"
        )
        prev_foot.addWidget(self.ai_label)
        prev_foot.addStretch()
        prev_foot.addWidget(self.priv_note_lbl)
        prev_lay.addLayout(prev_foot)

        split.addWidget(self.preview_card, stretch=4)
        root.addLayout(split, stretch=1)
        return page

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        enable_windows_acrylic(int(self.winId()), is_dark=self._theme.is_dark)

    def _set_active_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 2:
            self.insights_view.refresh()

    def _register_local_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._open_command_palette)
        QShortcut(QKeySequence("Ctrl+M"), self, activated=self._toggle_mini_main)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self._set_active_page(0))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self._set_active_page(1))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self._set_active_page(2))
        QShortcut(QKeySequence("Ctrl+4"), self, activated=lambda: self._set_active_page(3))

    def _open_command_palette(self) -> None:
        cmds = [
            PaletteCommand(
                "Start Study" if self.controller.machine.state == StudyState.IDLE else "Pause / Resume Study",
                "Ctrl+Alt+P",
                self.controller.toggle_pause,
            ),
            PaletteCommand("Mark Checkpoint (+ Checkpoint)", "Session", lambda: self.controller.record_time_stop()),
            PaletteCommand("Add Time Back (Recover False Pause)", "Recovery", lambda: self.controller.add_time_back()),
            PaletteCommand("Allow Blocked Window for Session", "Recovery", lambda: self.controller.allow_for_this_session()),
            PaletteCommand("Stop & Save Session", "Session", self.controller.stop_and_save),
            PaletteCommand("Toggle Mini Clock HUD", "Ctrl+M", self._toggle_mini_main),
            PaletteCommand("Go to Focus Studio", "Ctrl+1", lambda: self._set_active_page(0)),
            PaletteCommand("Go to Ambient Mixer", "Ctrl+2", lambda: self._set_active_page(1)),
            PaletteCommand("Go to Insights & Audit", "Ctrl+3", lambda: self._set_active_page(2)),
            PaletteCommand("Go to Preferences", "Ctrl+4", lambda: self._set_active_page(3)),
            PaletteCommand("Open Guided Desk Calibration", "Dialog", self._open_calibration_wizard),
            PaletteCommand("Open Phone / Dual Cam Guide", "Dialog", self._open_camera_guide),
            PaletteCommand("Toggle Camera Preview", "View", lambda: self.preview_chk.toggle()),
        ]
        dlg = CommandPaletteDialog(cmds, self._theme, self)
        dlg.exec()

    def _on_quick_theme_changed(self, theme_name: str) -> None:
        if theme_name == self.controller.config.theme:
            return
        new_cfg = replace(self.controller.config, theme=theme_name)
        self.controller.apply_config(new_cfg)
        self._apply_ui_theme(theme_name)
        self.settings_view.set_config(new_cfg)

    def _on_embedded_settings_saved(self, new_cfg: AppConfig) -> None:
        self.controller.apply_config(new_cfg)
        self.secondary_preview_label.setVisible(
            new_cfg.enable_dual_camera and self.preview_chk.isChecked()
        )
        self.profile_badge.setText(f"PROFILE: {new_cfg.active_profile.upper()}")
        self._apply_ui_theme(new_cfg.theme)
        self.quick_theme_combo.blockSignals(True)
        self.quick_theme_combo.setCurrentText(new_cfg.theme)
        self.quick_theme_combo.blockSignals(False)

    def _apply_ui_theme(self, theme_name: str) -> None:
        t = get_theme(theme_name)
        self._theme = t
        self.setStyleSheet(build_studio_qss(theme_name))
        enable_windows_acrylic(int(self.winId()), is_dark=t.is_dark)
        self.mini_window.set_theme(theme_name)
        self.ambient_view.apply_theme(theme_name)
        self.insights_view.apply_theme(theme_name)
        self.settings_view.apply_theme(theme_name)
        self.cockpit_clock.set_theme(t)
        self.pipeline_strip.set_theme(t)
        disabled_fg = "#525A65" if t.is_dark else "#98A2B3"
        disabled_bg = "#121418" if t.is_dark else "#ECEFF3"
        disabled_bd = "#1E2229" if t.is_dark else "#D8DDE6"
        self.start_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {t.accent_dark};
                color: {t.accent_btn_text};
                border: 1px solid {t.accent_dark};
                border-radius: 3px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {t.accent_hover_dark};
                border-color: {t.accent_hover_dark};
            }}
            QPushButton:disabled {{
                background-color: {disabled_bg};
                color: {disabled_fg};
                border: 1px solid {disabled_bd};
            }}
            """
        )
        self.preview_chk.set_theme_colors(t.accent_light, t.is_dark)
        self.brand_lbl.setStyleSheet(
            f"font-size: 16px; font-weight: 800; letter-spacing: 1px; color: {t.text_primary};"
        )
        self.ver_badge.setStyleSheet(
            f"background-color: {t.accent_tint_bg}; color: {t.accent_light};"
            f"border: 1px solid {t.accent_tint_border}; border-radius: 2px;"
            "padding: 1px 5px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 9px; font-weight: 700;"
        )
        self.studio_heading.setStyleSheet(
            f"font-size: 18px; font-weight: 800; letter-spacing: 0.6px; color: {t.text_primary};"
        )
        self.profile_badge.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px;"
            "padding: 4px 8px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 700; color: {t.text_secondary};"
        )
        self.prev_title.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.7px; color: {t.text_secondary};"
        )
        self.hist_title.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.7px; color: {t.text_secondary};"
        )
        self.goal_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.session_count_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; color: {t.text_secondary};"
        )
        self.inline_telemetry.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.rail_today_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {t.accent_light};"
        )
        self.rail_streak_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 600; color: {t.text_secondary};"
        )
        self.ai_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 700; color: {t.accent_light};"
        )
        self.priv_note_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; color: {t.text_secondary};"
        )
        self.preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px;"
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"color: {t.text_secondary}; font-size: 11px; font-weight: 600;"
        )
        self.secondary_preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px;"
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"color: {t.text_secondary}; font-size: 11px; font-weight: 600;"
        )
        if self._recent_records:
            self._on_sessions_changed(self._recent_records)
        if self._last_snapshot is not None:
            self._on_snapshot(self._last_snapshot)

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self.tray.setIcon(icon)
        self.setWindowIcon(icon)

        menu = QMenu(self)
        act_show = menu.addAction("Show Focus Studio")
        act_mini = menu.addAction("Mini Clock Mode")
        act_pause = menu.addAction("Pause / Resume")
        menu.addSeparator()
        act_quit = menu.addAction("Exit")

        act_show.triggered.connect(self._switch_to_main)
        act_mini.triggered.connect(self._switch_to_mini)
        act_pause.triggered.connect(self.controller.toggle_pause)
        act_quit.triggered.connect(self._quit_app)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _register_global_hotkeys(self) -> None:
        if sys.platform != "win32":
            return
        self._hotkey_filter = _GlobalHotkeyFilter(
            self.controller.toggle_pause,
            self._toggle_mini_main,
        )
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._hotkey_filter)
        try:
            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            hwnd = int(self.winId())
            user32.RegisterHotKey(hwnd, 1, 0x0003, 0x50)
            user32.RegisterHotKey(hwnd, 2, 0x0003, 0x53)
        except Exception:
            pass

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._switch_to_main()

    def _show_tray_alert(self, msg: str) -> None:
        if self.controller.config.enable_notifications:
            self.tray.showMessage("FaceClock", msg, QSystemTrayIcon.MessageIcon.Information, 4000)

    def _on_eye_wakeup(self, msg: str) -> None:
        self.ambient_mixer.trigger_wakeup_alarm()
        self._show_tray_alert(msg)

    def _toggle_mini_main(self) -> None:
        if self.mini_window.isVisible():
            self._switch_to_main()
        else:
            self._switch_to_mini()

    def _on_pause_resume(self) -> None:
        if self.controller.machine.state == StudyState.PAUSED_MANUAL:
            self.controller.resume_manual()
        else:
            self.controller.pause_manual()

    def _on_mini_pause_start(self) -> None:
        if self.controller.machine.state == StudyState.IDLE:
            self.controller.start_session()
        else:
            self._on_pause_resume()

    def _on_preview_toggled(self, checked: bool) -> None:
        self.preview_label.setVisible(checked)
        self.secondary_preview_label.setVisible(
            checked and self.controller.config.enable_dual_camera
        )
        self.controller.set_show_preview(checked)
        if not checked:
            self.preview_label.setText("PREVIEW OFF")

    def _switch_to_mini(self) -> None:
        self.hide()
        self.mini_window.show()

    def _switch_to_main(self) -> None:
        self.mini_window.hide()
        self.show()
        self.raise_()

    def _on_preview_frame(self, q_image: object) -> None:
        if isinstance(q_image, QImage) and self.preview_chk.isChecked():
            self.controller.set_preview_size(
                self.preview_label.width(), self.preview_label.height()
            )
            self.preview_label.setPixmap(QPixmap.fromImage(q_image))
        elif not self.preview_chk.isChecked():
            self.preview_label.setText("PREVIEW OFF")

    def _on_secondary_preview_frame(self, q_image: object) -> None:
        if isinstance(q_image, QImage) and self.preview_chk.isChecked():
            self.secondary_preview_label.setPixmap(QPixmap.fromImage(q_image))
        elif not self.controller.config.enable_dual_camera:
            self.secondary_preview_label.setVisible(False)

    def _on_sessions_changed(self, records: list[StudySessionRecord]) -> None:
        self._recent_records = records
        self.sessions_list.clear()
        self.session_count_lbl.setText(f"{len(records)} recorded")
        if not records:
            self.sessions_list.addItem("No sessions logged yet. Press Start Study to begin.")
            return
        for rec in records:
            item = QListWidgetItem()
            widget = _build_session_item_widget(rec, self._theme)
            item.setSizeHint(widget.sizeHint())
            self.sessions_list.addItem(item)
            self.sessions_list.setItemWidget(item, widget)

    def _on_snapshot(self, snap: UIStateSnapshot) -> None:
        self._last_snapshot = snap
        self.inline_telemetry.setText(
            f"ACT {format_duration(snap.active_seconds)}   |   "
            f"AWY {format_duration(snap.away_seconds)}   |   "
            f"BLK {format_duration(snap.blocked_seconds)}"
        )

        self.rail_today_lbl.setText(f"TODAY  {format_duration(snap.today_total_seconds)}")
        self.rail_streak_lbl.setText(f"STREAK {snap.streak_days}d")
        self.ai_label.setText(snap.ai_status)

        # Update AI Pipeline transparency strip + explicit loading/error states
        src_mode = self.controller.config.camera_source_mode.upper()
        cap_txt = "DUAL" if self.controller.config.enable_dual_camera else src_mode
        if "Connecting" in snap.ai_status or "Starting" in snap.ai_status:
            self.pipeline_strip.update_pipeline("CONNECTING...", "WARMING UP", "STBY", False)
            if self.preview_label.pixmap().isNull():
                self.preview_label.setText("LOADING OPTICAL SENSOR...\nInitializing camera stream")
        elif "unavailable" in snap.ai_status.lower() or "error" in snap.ai_status.lower():
            self.pipeline_strip.update_pipeline("FAULT", "HALTED", "ERROR", False)
            if self.preview_label.pixmap().isNull():
                self.preview_label.setText(
                    f"SENSOR ERROR: {snap.ai_status}\nClick Phone / Dual Guide or check Preferences"
                )
        else:
            vis_mode = "POSE+FACE" if self.controller.config.enable_pose_fallback else self.controller.config.detection_mode.upper()
            out_code = "STUDYING" if snap.state == StudyState.STUDYING else snap.state.name
            self.pipeline_strip.update_pipeline(cap_txt, vis_mode, out_code, snap.state == StudyState.STUDYING)

        cam_prefix = (
            "CAM ON // "
            if (snap.state != StudyState.IDLE or self.controller.config.auto_start_when_seated)
            else ""
        )
        if self.controller.config.enable_study_snapshots:
            mode_txt = "PAUSE AUDIT" if self.controller.config.pause_only_snapshots else f"AUDIT {int(self.controller.config.snapshot_interval_seconds)}S"
            self.priv_note_lbl.setText(f"{cam_prefix}{mode_txt} // ZERO CLOUD")
        else:
            self.priv_note_lbl.setText(f"{cam_prefix}LOCAL ONLY // ZERO CLOUD")

        if snap.daily_goal_seconds > 0:
            pct = min(1.0, snap.today_total_seconds / snap.daily_goal_seconds)
            done_m = int(snap.today_total_seconds // 60)
            goal_m = int(snap.daily_goal_seconds // 60)
            self.goal_lbl.setText(f"GOAL {int(pct * 100)}% ({done_m}/{goal_m}m)")
            ring_sub = f"{snap.subject} · {int(pct * 100)}% goal"
        else:
            pct = 0.0
            self.goal_lbl.setText("GOAL OFF")
            ring_sub = snap.subject

        if snap.pomodoro_enabled and snap.state != StudyState.IDLE:
            phase = "BREAK" if snap.pomodoro_is_break else "FOCUS"
            self.pomo_badge.setText(f"{phase} {format_duration(snap.pomodoro_remaining_seconds)}")
            self.pomo_badge.setVisible(True)
        else:
            self.pomo_badge.setVisible(False)

        away_reason = snap.pause_reason or "Away"
        badge_styles = {
            StudyState.IDLE: ("STBY  //  READY", self._theme.well_bg, self._theme.text_secondary, self._theme.accent_light, "STBY"),
            StudyState.STUDYING: ("REC  //  FOCUSED", "rgba(34,197,94,0.14)", "#22C55E", "#22C55E", "REC"),
            StudyState.PAUSED_AWAY: (f"PAUSED  //  {away_reason.upper()}", self._theme.accent_tint_bg, self._theme.accent_light, self._theme.accent_light, "AWAY"),
            StudyState.PAUSED_BLOCKED_APP: (
                f"BLOCKED  //  {(snap.blocked_reason or 'DISTRACTION').upper()}",
                "rgba(239,68,68,0.16)",
                "#EF4444",
                "#EF4444",
                "BLK",
            ),
            StudyState.PAUSED_MANUAL: ("HOLD  //  MANUAL PAUSE", self._theme.well_bg, self._theme.text_secondary, self._theme.text_secondary, "HOLD"),
        }
        text, bg, fg, accent_hex, code = badge_styles[snap.state]
        self.status_badge.setText(text)
        self.status_badge.setToolTip(snap.ai_status)
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {fg};"
            "border-radius: 2px; padding: 3px 9px;"
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-weight: 700; font-size: 10px;"
        )
        self.cockpit_clock.set_state_display(
            format_duration(snap.active_seconds),
            ring_sub,
            pct,
            accent_hex,
            state_code=code,
        )

        is_idle = snap.state == StudyState.IDLE
        self.start_btn.setEnabled(is_idle)
        self.stop_btn.setEnabled(not is_idle)
        self.lap_btn.setEnabled(not is_idle)
        self.pause_btn.setEnabled(not is_idle)
        self.pause_btn.setText("Resume" if snap.state == StudyState.PAUSED_MANUAL else "Pause")
        self.add_back_btn.setVisible(snap.can_add_time_back)
        self.allow_session_btn.setVisible(snap.can_allow_session)

        if snap.time_stops:
            recent = snap.time_stops[-3:]
            summary = "  |  ".join(
                f"{s.label} {format_duration(s.elapsed_seconds)} (+{format_duration(s.split_seconds)})"
                for s in recent
            )
            self.stops_label.setText(f"CHECKPOINTS ({len(snap.time_stops)}):  {summary}")
            self.stops_label.setVisible(True)
        else:
            self.stops_label.setVisible(False)

        self._on_ollama_status(snap.ollama_status)
        self.mini_window.update_snapshot(snap)

    def _open_camera_guide(self) -> None:
        from faceclock.ui.camera_guide_dialog import CameraGuideDialog

        dlg = CameraGuideDialog(self.controller, self)
        dlg.config_updated.connect(self._on_embedded_settings_saved)
        dlg.config_updated.connect(self.settings_view.set_config)
        dlg.exec()

    def _open_calibration_wizard(self) -> None:
        from faceclock.ui.calibration_dialog import CalibrationDialog, apply_calibration_to_config

        dlg = CalibrationDialog(self.controller.config, self)
        self.controller.calibration_updated.connect(dlg.on_live_telemetry)

        def _on_applied(max_yaw: float, min_pitch: float, min_ear: float) -> None:
            new_cfg = apply_calibration_to_config(
                self.controller.config, max_yaw, min_pitch, min_ear
            )
            self.controller.apply_config(new_cfg)
            self.settings_view.set_config(new_cfg)

        dlg.calibration_applied.connect(_on_applied)
        try:
            dlg.exec()
        finally:
            try:
                self.controller.calibration_updated.disconnect(dlg.on_live_telemetry)
            except RuntimeError:
                pass

    def _on_ollama_status(self, status: str) -> None:
        self.ollama_badge.setText(f"VLM: {status.upper()}")
        self.ollama_badge.setVisible(status != "Off")

    def changeEvent(self, event: object) -> None:
        super().changeEvent(event)  # type: ignore[arg-type]
        if self.isMinimized() and self.controller.config.minimize_to_mini_clock:
            QTimer.singleShot(0, self._switch_to_mini)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.controller.machine.state != StudyState.IDLE:
            res = QMessageBox.question(
                self,
                "Save & Exit FaceClock?",
                "A study session is currently active. Save it and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if res != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.mini_window.close()
        self.controller.shutdown()
        self.tray.hide()
        event.accept()

    def _quit_app(self) -> None:
        self.close()
        QApplication.quit()
