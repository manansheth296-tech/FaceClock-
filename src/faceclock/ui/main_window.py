"""Cockpit Instrument Focus Studio shell (V4 streamlined, zero gradients)."""

from __future__ import annotations

import ctypes
from dataclasses import replace
from datetime import datetime
from pathlib import Path
import sys
import winsound

from PySide6.QtCore import QAbstractNativeEventFilter, QByteArray, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QIcon, QImage, QKeySequence, QPixmap, QShortcut, QShowEvent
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

from faceclock.config import AppConfig
from faceclock.core.controller import StudyController, UIStateSnapshot, format_duration
from faceclock.core.state_machine import StudyState
from faceclock.storage.database import StudySessionRecord
from faceclock.ui.glass_theme import UITheme, build_studio_qss, enable_windows_acrylic, get_theme, load_bundled_fonts
from faceclock.ui.insights_dialog import InsightsView
from faceclock.ui.mini_window import MiniClockWindow
from faceclock.ui.settings_dialog import SettingsView
from faceclock.ui.widgets import (
    AIPipelineStrip,
    CameraViewport,
    CockpitClockWidget,
    StageCard,
    StudioCanvas,
    StyledComboBox,
    ToggleSwitch,
)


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

    is_redsun = theme.style_id == "redsun"
    date_fg = "#FFFFFF" if is_redsun else theme.text_primary
    away_fg = "#CBD5E1" if is_redsun else theme.text_secondary
    subj_pill = QLabel(rec.subject.upper())
    subj_pill.setStyleSheet(
        f"background-color: {theme.accent_tint_bg}; color: {theme.accent_light};"
        f"border: {theme.border_width}px solid {theme.accent_tint_border}; border-radius: {min(8, theme.btn_radius)}px;"
        "padding: 2px 7px; font-family: 'Cascadia Mono', 'Consolas', monospace;"
        "font-size: 10px; font-weight: 700;"
    )
    date_lbl = QLabel(date_str)
    date_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {date_fg};")

    active_lbl = QLabel(format_duration(rec.active_study_seconds))
    active_lbl.setStyleSheet(
        "font-family: 'Cascadia Mono', 'Consolas', monospace;"
        f"font-size: 12px; font-weight: 700; color: {theme.accent_light};"
    )
    away_lbl = QLabel(f"AWY {format_duration(rec.paused_away_seconds)}")
    away_lbl.setStyleSheet(
        "font-family: 'Cascadia Mono', 'Consolas', monospace;"
        f"font-size: 11px; color: {away_fg};"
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
        self.resize(1040, 740)
        self.setMinimumSize(860, 640)

        self.mini_window = MiniClockWindow(
            always_on_top=True,
            theme_name=controller.config.theme,
        )

        self.studio_root = StudioCanvas(self._theme)
        self.studio_root.setObjectName("studioRoot")
        self.setCentralWidget(self.studio_root)

        shell = QVBoxLayout(self.studio_root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        shell.addWidget(self._build_top_header())

        content_wrap = QWidget()
        content_wrap.setStyleSheet("background: transparent;")
        content_lay = QVBoxLayout(content_wrap)
        content_lay.setContentsMargins(24, 18, 24, 18)
        content_lay.setSpacing(12)

        self.stack = QStackedWidget()
        self.studio_page = self._build_studio_page()
        self.insights_view = InsightsView(self.controller)
        self.settings_view = SettingsView(
            self.controller.config,
            embedded=True,
        )
        self.settings_view.config_saved.connect(self._on_embedded_settings_saved)
        self.settings_view.calibration_requested.connect(self._open_calibration_wizard)

        self.stack.addWidget(self.studio_page)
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
        self.controller.sessions_changed.connect(self._on_sessions_changed)
        self.controller.calibration_updated.connect(self.settings_view.update_calibration)
        self.controller.pomodoro_alert.connect(self._show_tray_alert)
        self.controller.distraction_nudge.connect(self._show_tray_alert)
        self.controller.eye_wakeup_triggered.connect(self._on_eye_wakeup)

        self._setup_tray()
        self._register_global_hotkeys()
        self._register_local_shortcuts()
        self._apply_ui_theme(controller.config.theme)
        self._set_active_page(0)
        self._on_sessions_changed(self.controller.get_recent_sessions())
        self.controller._emit_snapshot()
        self._no_cam_prompted = False
        self._no_cam_prompted_runtime = False
        QTimer.singleShot(350, self._maybe_prompt_no_camera)

    def _build_top_header(self) -> QFrame:
        t = self._theme
        bar = QFrame()
        bar.setObjectName("topHeader")
        bar.setFixedHeight(60)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(24, 8, 24, 8)
        lay.setSpacing(12)

        # Left: Brand + Icon (no V4 box)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        meipass = getattr(sys, "_MEIPASS", None)
        logo_path = (
            Path(meipass) / "assets" / "icon.png"
            if meipass
            else Path(__file__).resolve().parents[3] / "assets" / "icon.png"
        )
        if logo_path.exists():
            logo_lbl = QLabel()
            logo_lbl.setFixedSize(26, 26)
            logo_lbl.setPixmap(
                QPixmap(str(logo_path)).scaled(
                    26,
                    26,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            brand_row.addWidget(logo_lbl)
        self.brand_lbl = QLabel("FaceClock")
        brand_row.addWidget(self.brand_lbl)
        lay.addLayout(brand_row)

        lay.addStretch()

        # Center: Continuous underline navigation links (no outer box)
        nav_row = QHBoxLayout()
        nav_row.setContentsMargins(0, 0, 0, 0)
        nav_row.setSpacing(16)
        for idx, (label, tip) in enumerate(
            (
                ("Focus", "Focus Studio (Ctrl+1)"),
                ("Insights", "Weekly Insights & Streaks (Ctrl+2)"),
                ("Settings", "Preferences & Profiles (Ctrl+3)"),
            )
        ):
            btn = QPushButton(label)
            btn.setObjectName("segBtn")
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _=False, i=idx: self._set_active_page(i))
            self._nav_buttons.append(btn)
            nav_row.addWidget(btn)
        lay.addLayout(nav_row)

        lay.addStretch()

        # Right: Subtle Today/Streak text + Mini HUD pill
        self.rail_today_lbl = QLabel("TODAY 00:00:00")
        self.rail_streak_lbl = QLabel("· 0d streak")
        lay.addWidget(self.rail_today_lbl)
        lay.addWidget(self.rail_streak_lbl)

        self.mini_btn = QPushButton("Mini HUD")
        self.mini_btn.setToolTip("Pop-out Mini Clock (Ctrl+M)")
        self.mini_btn.clicked.connect(self._switch_to_mini)
        lay.addWidget(self.mini_btn)
        return bar

    def _build_studio_page(self) -> QWidget:
        t = self._theme
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        outer = QHBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch()

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        container.setMinimumWidth(800)
        container.setMaximumWidth(1320)
        container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        root = QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # Hero Focus Stage (transparent in Editorial, bold card in Brutalist)
        self.hero_card = StageCard(t)
        self.hero_card.set_transparent_in_editorial(True)
        hero_lay = QVBoxLayout(self.hero_card)
        hero_lay.setContentsMargins(28, 14, 32, 18)
        hero_lay.setSpacing(12)

        # Top row inside stage: Status Pill + Context Selectors
        hero_hdr = QHBoxLayout()
        hero_hdr.setSpacing(8)
        self.status_badge = QLabel("STBY  //  READY")
        self.status_badge.setStyleSheet(
            f"background-color: {t.well_bg}; color: {t.text_secondary};"
            f"border: 1px solid {t.well_border}; border-radius: 6px;"
            "padding: 4px 10px; font-family: 'Cascadia Mono', 'Consolas', monospace;"
            "font-size: 11px; font-weight: 700;"
        )
        self.goal_lbl = QLabel("GOAL 0% (0/120m)")
        self.goal_lbl.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.subject_combo = StyledComboBox()
        self.subject_combo.setMinimumWidth(125)
        for tag in self.controller.config.subject_tags:
            self.subject_combo.addItem(tag)
        self.subject_combo.setCurrentText(self.controller.config.active_subject)
        self.subject_combo.currentTextChanged.connect(self.controller.set_active_subject)

        self.profile_badge = QLabel(self.controller.config.active_profile)
        self.profile_badge.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 7px;"
            f"padding: 5px 10px; font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.pomo_badge = QLabel("FOCUS 50:00")
        self.pomo_badge.setVisible(False)
        self.pomo_badge.setStyleSheet(
            f"background-color: {t.accent_tint_bg}; color: {t.accent_light};"
            f"border: 1px solid {t.accent_tint_border}; border-radius: 7px;"
            "padding: 5px 10px; font-family: 'Cascadia Mono', 'Consolas', monospace;"
            "font-size: 11px; font-weight: 700;"
        )

        hero_hdr.addWidget(self.status_badge)
        hero_hdr.addWidget(self.goal_lbl)
        hero_hdr.addStretch()
        hero_hdr.addWidget(self.pomo_badge)
        hero_hdr.addWidget(self.subject_combo)
        hero_hdr.addWidget(self.profile_badge)
        hero_lay.addLayout(hero_hdr)

        self.cockpit_clock = CockpitClockWidget(t)
        hero_lay.addWidget(self.cockpit_clock)

        self.inline_telemetry = QLabel("ACT 00:00:00   |   AWY 00:00:00   |   BLK 00:00:00")
        self.inline_telemetry.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        hero_lay.addWidget(self.inline_telemetry)

        self.pipeline_strip = AIPipelineStrip(t)
        hero_lay.addWidget(self.pipeline_strip)

        # Action Dock
        act_row = QHBoxLayout()
        act_row.setSpacing(10)
        self.start_btn = QPushButton("Start Study")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.clicked.connect(self.controller.start_session)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setMinimumHeight(40)
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._on_pause_resume)

        self.lap_btn = QPushButton("+ Checkpoint")
        self.lap_btn.setMinimumHeight(40)
        self.lap_btn.setEnabled(False)
        self.lap_btn.setToolTip("Mark a study checkpoint")
        self.lap_btn.clicked.connect(lambda: self.controller.record_time_stop())

        self.stop_btn = QPushButton("Stop && Save")
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.controller.stop_and_save)

        act_row.addWidget(self.start_btn, stretch=2)
        act_row.addWidget(self.pause_btn, stretch=1)
        act_row.addWidget(self.lap_btn, stretch=1)
        act_row.addWidget(self.stop_btn, stretch=1)
        hero_lay.addLayout(act_row)

        # 1-Click Recovery row
        rec_row = QHBoxLayout()
        rec_row.setSpacing(8)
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
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 600; color: {t.text_secondary};"
        )
        hero_lay.addWidget(self.stops_label)
        root.addWidget(self.hero_card, stretch=3)

        # Bottom Utility Dock: Recent Sessions (left) + Scalable Glitch-Free Camera Monitor (right)
        dock = QHBoxLayout()
        dock.setSpacing(16)

        self.hist_card = StageCard(t)
        self.hist_card.set_dark_ink_in_redsun(True)
        hist_lay = QVBoxLayout(self.hist_card)
        hist_lay.setContentsMargins(18, 14, 22, 16)
        hist_lay.setSpacing(8)
        hist_hdr = QHBoxLayout()
        self.hist_title = QLabel("RECENT SESSIONS")
        self.hist_title.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.7px; color: {t.text_secondary};"
        )
        self.session_count_lbl = QLabel("0 recorded")
        self.session_count_lbl.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 10px; color: {t.text_secondary};"
        )
        hist_hdr.addWidget(self.hist_title)
        hist_hdr.addStretch()
        hist_hdr.addWidget(self.session_count_lbl)
        hist_lay.addLayout(hist_hdr)

        self.sessions_list = QListWidget()
        self.sessions_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sessions_list.setSpacing(6)
        self.sessions_list.setMinimumHeight(130)
        hist_lay.addWidget(self.sessions_list, stretch=1)
        dock.addWidget(self.hist_card, stretch=6)

        # Scalable PiP Camera Monitor (scales with window on resize, never on frame arrival)
        self.preview_card = StageCard(t)
        self.preview_card.setMinimumWidth(290)
        self.preview_card.setMaximumWidth(500)
        prev_lay = QVBoxLayout(self.preview_card)
        prev_lay.setContentsMargins(16, 14, 20, 14)
        prev_lay.setSpacing(8)

        prev_hdr = QHBoxLayout()
        prev_hdr.setSpacing(8)
        self.prev_title = QLabel("CAMERA MONITOR")
        self.prev_title.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.7px; color: {t.text_secondary};"
        )
        self.preview_chk = ToggleSwitch("Preview", accent_hex=t.accent_light, is_dark=t.is_dark)
        self.preview_chk.setChecked(self.controller.config.show_camera_preview)
        self.preview_chk.toggled.connect(self._on_preview_toggled)
        prev_hdr.addWidget(self.prev_title)
        prev_hdr.addStretch()
        prev_hdr.addWidget(self.preview_chk)
        prev_lay.addLayout(prev_hdr)

        self.camera_viewport = CameraViewport(t)
        self.camera_viewport.resized.connect(self.controller.set_preview_size)
        prev_lay.addWidget(self.camera_viewport, stretch=1)

        self.cam_footer_bar = QFrame()
        self.cam_footer_bar.setObjectName("camFooter")
        prev_foot = QHBoxLayout(self.cam_footer_bar)
        prev_foot.setContentsMargins(10, 6, 10, 6)
        self.ai_label = QLabel("Sensor idle")
        self.priv_note_lbl = QLabel("LOCAL ONLY · POSE+FACE")
        prev_foot.addWidget(self.ai_label)
        prev_foot.addStretch()
        prev_foot.addWidget(self.priv_note_lbl)
        prev_lay.addWidget(self.cam_footer_bar)

        dock.addWidget(self.preview_card, stretch=4)
        root.addLayout(dock, stretch=4)

        outer.addWidget(container, stretch=1)
        outer.addStretch()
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
        if index == 1:
            self.insights_view.refresh()

    def _register_local_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+M"), self, activated=self._toggle_mini_main)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self._set_active_page(0))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self._set_active_page(1))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self._set_active_page(2))

    def _on_embedded_settings_saved(self, new_cfg: AppConfig) -> None:
        self.controller.apply_config(new_cfg)
        self.profile_badge.setText(new_cfg.active_profile)
        self._apply_ui_theme(new_cfg.theme)

    def _apply_ui_theme(self, theme_name: str) -> None:
        t = get_theme(theme_name)
        fonts = load_bundled_fonts()
        sid = t.style_id
        disp_ff = fonts["mono"] if sid == "blueprint" else (fonts["grotesk"] if sid in ("brutalist", "technical") else fonts["serif"])
        body_ff = fonts["mono"] if sid in ("technical", "blueprint") else (fonts["grotesk"] if sid == "brutalist" else fonts["inter"])
        self._theme = t
        self.setStyleSheet(build_studio_qss(theme_name))
        enable_windows_acrylic(int(self.winId()), is_dark=t.is_dark)
        self.studio_root.set_theme(t)
        self.hero_card.set_theme(t)
        self.hist_card.set_theme(t)
        self.preview_card.set_theme(t)
        self.mini_window.set_theme(theme_name)
        self.insights_view.apply_theme(theme_name)
        self.settings_view.apply_theme(theme_name)
        self.cockpit_clock.set_theme(t)
        self.pipeline_strip.set_theme(t)
        disabled_fg = "#5C85AD" if t.is_dark else ("#6B7280" if t.is_brutal else "#94A3B8")
        disabled_bg = "#002244" if t.is_dark else ("#E5E7EB" if t.is_brutal else "#E2E8F0")
        disabled_bd = "#3A648F" if t.is_dark else ("#9CA3AF" if t.is_brutal else "#CBD5E1")
        self.start_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {t.accent_dark};
                color: {t.accent_btn_text};
                border: {t.border_width}px solid {t.accent_dark};
                border-radius: {t.btn_radius}px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {t.accent_hover_dark};
            }}
            QPushButton:disabled {{
                background-color: {disabled_bg};
                color: {disabled_fg};
                border: {t.border_width}px solid {disabled_bd};
            }}
            """
        )
        self.preview_chk.set_theme_colors(t.accent_light if sid in ("technical", "blueprint", "redsun") else t.accent_dark, t.is_dark, t.is_brutal)
        self.brand_lbl.setStyleSheet(
            f"font-family: '{disp_ff}', sans-serif; font-size: {20 if sid in ('brutalist', 'technical', 'blueprint') else 26}px;"
            f"font-weight: {800 if sid in ('brutalist', 'technical', 'blueprint') else 400}; color: {t.text_primary};"
        )
        self.inline_telemetry.setAlignment(
            Qt.AlignmentFlag.AlignCenter if sid in ("editorial", "blueprint") else Qt.AlignmentFlag.AlignLeft
        )
        if sid == "brutalist":
            self.cam_footer_bar.setStyleSheet("QFrame#camFooter { background-color: #171E19; border-radius: 6px; }")
            foot_fg, foot_sub = "#FFFFFF", "#B7C6C2"
        elif sid == "technical":
            self.cam_footer_bar.setStyleSheet("QFrame#camFooter { background-color: #1A3C2B; border-radius: 2px; }")
            foot_fg, foot_sub = "#FFFFFF", "#9EFFBF"
        elif sid == "blueprint":
            self.cam_footer_bar.setStyleSheet("QFrame#camFooter { background-color: #002244; border: 1px solid #5E8EC2; border-radius: 2px; }")
            foot_fg, foot_sub = "#00FFFF", "#99CCFF"
        else:
            self.cam_footer_bar.setStyleSheet("QFrame#camFooter { background: transparent; border: none; }")
            foot_fg, foot_sub = t.text_primary, t.text_secondary
        self.profile_badge.setStyleSheet(
            f"background-color: {t.sage_bg if sid in ('brutalist', 'technical', 'redsun') else ('#002850' if sid == 'blueprint' else '#FFFFFF')};"
            f"border: {t.border_width}px solid {t.well_border};"
            f"border-radius: {min(14, t.btn_radius)}px;"
            f"padding: 5px 12px; font-family: '{body_ff}', sans-serif;"
            f"font-size: 11px; font-weight: 600; color: {t.text_primary};"
        )
        self.prev_title.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif; font-size: 12px;"
            f"font-weight: 700; color: {t.text_primary};"
        )
        hist_fg = "#FFFFFF" if sid == "redsun" else t.text_primary
        hist_sub = "#CBD5E1" if sid == "redsun" else t.text_secondary
        self.hist_title.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif; font-size: 12px;"
            f"font-weight: 700; color: {hist_fg};"
        )
        self.session_count_lbl.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 11px; color: {hist_sub};"
        )
        self.sessions_list.setStyleSheet(f"QListWidget {{ color: {hist_sub}; background: transparent; border: none; }}")
        self.goal_lbl.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.session_count_lbl.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 11px; color: {t.text_secondary};"
        )
        self.inline_telemetry.setStyleSheet(
            f"font-family: '{body_ff}', 'Consolas', sans-serif;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.rail_today_lbl.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 11px; font-weight: 700; color: {t.text_primary};"
        )
        self.rail_streak_lbl.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
        )
        self.ai_label.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 10px; font-weight: 700; color: {foot_fg};"
        )
        self.priv_note_lbl.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 10px; font-weight: 600; color: {foot_sub};"
        )
        self.camera_viewport.set_theme(t)
        if self._recent_records:
            self._on_sessions_changed(self._recent_records)
        if self._last_snapshot is not None:
            self._on_snapshot(self._last_snapshot)

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        meipass = getattr(sys, "_MEIPASS", None)
        icon_path = (
            Path(meipass) / "assets" / "icon.png"
            if meipass
            else Path(__file__).resolve().parents[3] / "assets" / "icon.png"
        )
        icon = (
            QIcon(str(icon_path))
            if icon_path.exists()
            else self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        )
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
        meipass = getattr(sys, "_MEIPASS", None)
        alarm_wav = (
            Path(meipass) / "assets" / "sounds" / "wakeup_alarm.wav"
            if meipass
            else Path(__file__).resolve().parents[3] / "assets" / "sounds" / "wakeup_alarm.wav"
        )
        if alarm_wav.exists():
            try:
                winsound.PlaySound(
                    str(alarm_wav), winsound.SND_FILENAME | winsound.SND_ASYNC
                )
            except Exception:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        else:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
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
        self.controller.set_show_preview(checked)
        if not checked:
            self.camera_viewport.set_placeholder("Preview Off")
        else:
            self.camera_viewport.set_placeholder("Camera Standby")

    def _switch_to_mini(self) -> None:
        self.hide()
        self.mini_window.show()

    def _switch_to_main(self) -> None:
        self.mini_window.hide()
        self.show()
        self.raise_()

    def _on_preview_frame(self, q_image: object) -> None:
        if isinstance(q_image, QImage) and self.preview_chk.isChecked():
            self.camera_viewport.set_frame(q_image)
        elif not self.preview_chk.isChecked():
            self.camera_viewport.set_placeholder("Preview Off")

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

        self.rail_today_lbl.setText(f"TODAY {format_duration(snap.today_total_seconds)}")
        self.rail_streak_lbl.setText(f"{snap.streak_days}d streak")
        self.ai_label.setText(snap.ai_status)

        # Update AI Pipeline transparency strip + explicit loading/error states
        cap_txt = self.controller.config.camera_source_mode.upper()
        if "Connecting" in snap.ai_status or "Starting" in snap.ai_status:
            self.pipeline_strip.update_pipeline("CONNECTING...", "WARMING UP", "STBY", False)
            self.camera_viewport.set_placeholder("Connecting to sensor...")
        elif "unavailable" in snap.ai_status.lower() or "error" in snap.ai_status.lower():
            self.pipeline_strip.update_pipeline("FAULT", "HALTED", "ERROR", False)
            self.camera_viewport.set_placeholder(f"Sensor Error:\n{snap.ai_status}")
            if (
                "unavailable" in snap.ai_status.lower()
                and snap.state != StudyState.IDLE
                and not self._no_cam_prompted_runtime
            ):
                self._no_cam_prompted_runtime = True
                QTimer.singleShot(0, lambda: self._maybe_prompt_no_camera(force_runtime=True))
        else:
            vis_mode = "POSE+FACE" if self.controller.config.enable_pose_fallback else self.controller.config.detection_mode.upper()
            out_code = "STUDYING" if snap.state == StudyState.STUDYING else snap.state.name
            self.pipeline_strip.update_pipeline(cap_txt, vis_mode, out_code, snap.state == StudyState.STUDYING)

        cam_prefix = (
            "CAM ON // "
            if (snap.state != StudyState.IDLE or self.controller.config.auto_start_when_seated)
            else ""
        )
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

        t = self._theme
        fonts = load_bundled_fonts()
        ff = fonts["grotesk"] if t.is_brutal else fonts["inter"]
        away_reason = snap.pause_reason or "Away"
        if t.style_id == "blueprint":
            badge_styles = {
                StudyState.IDLE: ("STBY · READY", "#002850", "#99CCFF", "#00FFFF", "STBY"),
                StudyState.STUDYING: ("SYS · STUDYING", "#002850", "#00FFFF", "#00FFFF", "REC"),
                StudyState.PAUSED_AWAY: (f"PAUSED · {away_reason.upper()}", "#002850", "#FFE17C", "#00FFFF", "AWAY"),
                StudyState.PAUSED_BLOCKED_APP: (f"BLOCKED · {(snap.blocked_reason or 'DISTRACTION').upper()}", "#002850", "#FF3333", "#FF3333", "BLK"),
                StudyState.PAUSED_MANUAL: ("HOLD · MANUAL", "#002850", "#99CCFF", "#00FFFF", "HOLD"),
            }
            bd_col = ""
        elif t.is_brutal:
            badge_styles = {
                StudyState.IDLE: ("STBY · READY", t.sage_bg, "#000000", "#000000", "STBY"),
                StudyState.STUDYING: ("STUDYING · ON TASK", t.sage_bg, "#000000", "#000000", "REC"),
                StudyState.PAUSED_AWAY: (f"PAUSED · {away_reason.upper()}", "#FFE17C", "#000000", "#000000", "AWAY"),
                StudyState.PAUSED_BLOCKED_APP: (
                    f"BLOCKED · {(snap.blocked_reason or 'DISTRACTION').upper()}",
                    "#FCA5A5",
                    "#000000",
                    "#000000",
                    "BLK",
                ),
                StudyState.PAUSED_MANUAL: ("HOLD · MANUAL PAUSE", "#F4F4F5", "#000000", "#000000", "HOLD"),
            }
            bd_col = "#000000"
        else:
            badge_styles = {
                StudyState.IDLE: ("STBY · READY", t.well_bg, t.text_secondary, t.accent_light, "STBY"),
                StudyState.STUDYING: ("STUDYING · ON TASK", "#ECFDF5", "#047857", t.accent_light, "REC"),
                StudyState.PAUSED_AWAY: (f"PAUSED · {away_reason.upper()}", "#FFFBEB", "#B45309", t.accent_light, "AWAY"),
                StudyState.PAUSED_BLOCKED_APP: (
                    f"BLOCKED · {(snap.blocked_reason or 'DISTRACTION').upper()}",
                    "#FEF2F2",
                    "#B91C1C",
                    t.accent_light,
                    "BLK",
                ),
                StudyState.PAUSED_MANUAL: ("HOLD · MANUAL PAUSE", t.well_bg, t.text_secondary, t.text_secondary, "HOLD"),
            }
            bd_col = ""
        text, bg, fg, accent_hex, code = badge_styles[snap.state]
        self.status_badge.setText(text)
        self.status_badge.setToolTip(snap.ai_status)
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: {t.border_width}px solid {bd_col or fg};"
            f"border-radius: {min(12, t.btn_radius)}px; padding: 4px 10px;"
            f"font-family: '{ff}', sans-serif; font-weight: 700; font-size: 10px;"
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

        self.mini_window.update_snapshot(snap)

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

    def _maybe_prompt_no_camera(self, force_runtime: bool = False) -> None:
        """Show themed IP-camera setup dialog ONLY when zero local cameras are detected."""
        from faceclock.ui.no_camera_dialog import (
            NoCameraDialog,
            has_local_cameras,
            should_prompt_ip_camera,
        )

        if has_local_cameras():
            return
        if not should_prompt_ip_camera(self.controller.config, 0):
            return
        if not force_runtime and self._no_cam_prompted:
            return
        self._no_cam_prompted = True

        dlg = NoCameraDialog(self.controller.config, self)
        if dlg.exec() == NoCameraDialog.DialogCode.Accepted and dlg.selected_ip_url:
            new_cfg = replace(
                self.controller.config,
                camera_source_mode="ip_stream",
                ip_camera_url=dlg.selected_ip_url,
            )
            self.controller.apply_config(new_cfg)
            self.settings_view.set_config(new_cfg)
        elif dlg.open_settings_requested:
            self._set_active_page(2)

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
