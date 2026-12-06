"""Main PySide6 Focus Studio window for FaceClock."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import replace

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QImage, QPixmap, QShowEvent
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
from faceclock.ui.glass_theme import THEMES, UITheme, build_studio_qss, enable_windows_acrylic, get_theme
from faceclock.ui.insights_dialog import InsightsView
from faceclock.ui.mini_window import MiniClockWindow
from faceclock.ui.settings_dialog import SettingsView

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


def _make_breakdown_col(title: str, label_color: str, val_color: str) -> tuple[QWidget, QLabel, QLabel]:
    col = QWidget()
    col.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(col)
    lay.setContentsMargins(8, 4, 8, 4)
    lay.setSpacing(2)

    t_lbl = QLabel(title)
    t_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    t_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {label_color}; background: transparent;")

    v_lbl = QLabel("00:00:00")
    v_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    v_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        f"font-size: 13px; font-weight: 700; color: {val_color}; background: transparent;"
    )
    lay.addWidget(t_lbl)
    lay.addWidget(v_lbl)
    return col, t_lbl, v_lbl


def _build_session_item_widget(rec: StudySessionRecord, theme: UITheme) -> QWidget:
    widget = QWidget()
    widget.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(widget)
    lay.setContentsMargins(8, 7, 8, 7)
    lay.setSpacing(4)

    total = max(
        1.0,
        rec.active_study_seconds + rec.paused_away_seconds + rec.paused_blocked_seconds,
    )
    eff_pct = int(round((rec.active_study_seconds / total) * 100))

    top = QHBoxLayout()
    ts_lbl = QLabel(f"{rec.started_at[5:16].replace('T', ' ')}  •  {rec.subject}")
    ts_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        f"font-size: 11px; color: {theme.text_primary}; font-weight: 600;"
    )
    act_lbl = QLabel(f"{format_duration(rec.active_study_seconds)}")
    act_lbl.setStyleSheet(
        "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        f"font-size: 11px; color: {theme.accent_light}; font-weight: 700;"
    )
    top.addWidget(ts_lbl)
    top.addStretch()
    top.addWidget(act_lbl)
    lay.addLayout(top)

    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(eff_pct)
    bar.setTextVisible(False)
    bar.setFixedHeight(4)
    track_bg = "rgba(255, 255, 255, 0.08)" if theme.is_dark else "rgba(15, 23, 42, 0.09)"
    bar.setStyleSheet(
        f"""
        QProgressBar {{ background-color: {track_bg}; border: none; border-radius: 2px; }}
        QProgressBar::chunk {{ background-color: {theme.accent_light}; border-radius: 2px; }}
        """
    )
    lay.addWidget(bar)

    bot = QHBoxLayout()
    det_lbl = QLabel(
        f"Away {format_duration(rec.paused_away_seconds)}  •  "
        f"Blocked {format_duration(rec.paused_blocked_seconds)}"
    )
    det_lbl.setStyleSheet(f"font-size: 10px; color: {theme.text_secondary};")
    eff_lbl = QLabel(f"{eff_pct}% Eff.")
    eff_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {theme.accent_light};")
    bot.addWidget(det_lbl)
    bot.addStretch()
    bot.addWidget(eff_lbl)
    lay.addLayout(bot)

    return widget


class MainWindow(QMainWindow):
    """Architectural Focus Studio window with navigation rail + multi-view workspace."""

    def __init__(self, controller: StudyController) -> None:
        super().__init__()
        self.controller = controller
        self._theme = get_theme(controller.config.theme)
        self._recent_records: list[StudySessionRecord] = []
        self.mini_window = MiniClockWindow(
            always_on_top=controller.config.always_on_top_mini,
            theme_name=controller.config.theme,
        )

        self.setWindowTitle("FaceClock — Focus Studio")
        self.resize(1020, 680)
        self.setStyleSheet(build_studio_qss(controller.config.theme))

        root = QWidget()
        root.setObjectName("studioRoot")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # ── LEFT NAVIGATION RAIL ──
        shell.addWidget(self._build_nav_rail())

        # ── RIGHT WORKSPACE STACK ──
        content_wrap = QWidget()
        content_lay = QVBoxLayout(content_wrap)
        content_lay.setContentsMargins(18, 16, 18, 16)
        content_lay.setSpacing(12)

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
        self._register_global_hotkey()
        self._set_active_page(0)
        self._on_sessions_changed(self.controller.get_recent_sessions())
        QTimer.singleShot(3000, self._maybe_send_streak_reminder)

    def _build_nav_rail(self) -> QFrame:
        t = self._theme
        rail = QFrame()
        rail.setObjectName("navRail")
        rail.setFixedWidth(202)
        lay = QVBoxLayout(rail)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(6)
        self.title_lbl = QLabel("FaceClock")
        self.title_lbl.setStyleSheet(f"font-size: 19px; font-weight: 800; color: {t.text_primary};")
        self.hotkey_pill = QLabel("Ctrl+Alt+F")
        self.hotkey_pill.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 9px; font-weight: 700; color: {t.text_secondary};"
            f"background-color: {t.well_bg}; border-radius: 6px; padding: 3px 6px;"
        )
        brand_row.addWidget(self.title_lbl)
        brand_row.addStretch()
        brand_row.addWidget(self.hotkey_pill)
        lay.addLayout(brand_row)
        lay.addSpacing(8)

        self.nav_buttons: list[QPushButton] = []
        for idx, label in enumerate(("Focus Studio", "Ambient Mixer", "Insights && Audit", "Preferences")):
            btn = QPushButton(label)
            btn.setObjectName("navBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._set_active_page(i))
            self.nav_buttons.append(btn)
            lay.addWidget(btn)

        lay.addStretch()

        # Bottom summary & utilities
        self.rail_summary = QFrame()
        self.rail_summary.setObjectName("glassWell")
        sum_lay = QVBoxLayout(self.rail_summary)
        sum_lay.setContentsMargins(10, 10, 10, 10)
        sum_lay.setSpacing(4)
        self.today_label = QLabel("Today: 00:00:00")
        self.today_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {t.accent_light};"
        )
        self.streak_label = QLabel("0d streak")
        self.streak_label.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        sum_lay.addWidget(self.today_label)
        sum_lay.addWidget(self.streak_label)
        lay.addWidget(self.rail_summary)

        theme_lbl = QLabel("Theme")
        theme_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {t.text_secondary}; padding-left: 2px;")
        self._rail_theme_lbl = theme_lbl
        lay.addWidget(theme_lbl)

        self.quick_theme_combo = QComboBox()
        for name in THEMES.keys():
            self.quick_theme_combo.addItem(name)
        self.quick_theme_combo.setCurrentText(self.controller.config.theme if self.controller.config.theme in THEMES else "Midnight Glass")
        self.quick_theme_combo.currentTextChanged.connect(self._on_quick_theme_changed)
        lay.addWidget(self.quick_theme_combo)

        mini_btn = QPushButton("Pop-out Mini Clock")
        mini_btn.clicked.connect(self._switch_to_mini)
        lay.addWidget(mini_btn)

        return rail

    def _build_studio_page(self) -> QWidget:
        t = self._theme
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # ── TOP CONTEXT STRIP ──
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        self.subject_combo = QComboBox()
        for tag in self.controller.config.subject_tags:
            self.subject_combo.addItem(tag)
        self.subject_combo.setCurrentText(self.controller.config.active_subject)
        self.subject_combo.currentTextChanged.connect(self.controller.set_active_subject)

        self.target_combo = QComboBox()
        for label, mins in (
            ("Target: Off", 0),
            ("Stop: 25m", 25),
            ("Stop: 45m", 45),
            ("Stop: 60m", 60),
            ("Stop: 90m", 90),
        ):
            self.target_combo.addItem(label, mins)
        self.target_combo.currentIndexChanged.connect(
            lambda: self.controller.set_target_stop_minutes(int(self.target_combo.currentData() or 0))
        )

        goal_col = QVBoxLayout()
        goal_col.setSpacing(3)
        self.goal_lbl = QLabel("Daily Goal: 0% of 120m")
        self.goal_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self.goal_bar = QProgressBar()
        self.goal_bar.setRange(0, 100)
        self.goal_bar.setValue(0)
        self.goal_bar.setTextVisible(False)
        self.goal_bar.setFixedHeight(5)
        self.goal_bar.setStyleSheet(
            f"QProgressBar {{ background-color: rgba(148, 163, 184, 0.20); border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background-color: {t.accent_light}; border-radius: 2px; }}"
        )
        goal_col.addWidget(self.goal_lbl)
        goal_col.addWidget(self.goal_bar)

        self.ollama_badge = QLabel("● Ollama: Off")
        self.ollama_badge.setFixedHeight(22)
        self.inf_badge = QLabel("ON-DEVICE AI")
        self.inf_badge.setFixedHeight(22)
        self.inf_badge.setStyleSheet(
            f"font-size: 9px; font-weight: 700; color: {t.accent_light};"
            f"background-color: {t.accent_tint_bg}; border: 1px solid {t.accent_tint_border};"
            "border-radius: 7px; padding: 2px 8px;"
        )

        top_bar.addWidget(self.subject_combo)
        top_bar.addWidget(self.target_combo)
        top_bar.addLayout(goal_col, stretch=1)
        top_bar.addWidget(self.ollama_badge)
        top_bar.addWidget(self.inf_badge)
        root.addLayout(top_bar)

        # ── SPLIT WORKSPACE ──
        split = QHBoxLayout()
        split.setSpacing(14)

        # LEFT COLUMN: Hero Focus Stage + Recent Sessions
        left_col = QVBoxLayout()
        left_col.setSpacing(12)

        hero_card = QFrame()
        hero_card.setObjectName("stageSurface")
        hero_lay = QVBoxLayout(hero_card)
        hero_lay.setContentsMargins(18, 16, 18, 16)
        hero_lay.setSpacing(10)

        badge_row = QHBoxLayout()
        self.status_badge = QLabel("●  IDLE — Ready to study")
        self.pomo_badge = QLabel("FOCUS 50:00")
        self.pomo_badge.setVisible(False)
        badge_row.addWidget(self.status_badge)
        badge_row.addStretch()
        badge_row.addWidget(self.pomo_badge)
        hero_lay.addLayout(badge_row)

        self.clock_label = QLabel("00:00:00")
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 60px; font-weight: 700; letter-spacing: 2px; color: {t.text_primary};"
        )
        hero_lay.addWidget(self.clock_label)

        self.stops_label = QLabel("")
        self.stops_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stops_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
            f"background-color: {t.well_bg}; border-radius: 8px; padding: 5px 10px;"
        )
        self.stops_label.setVisible(False)
        hero_lay.addWidget(self.stops_label)

        # Clean horizontal breakdown strip (no nested card borders)
        bd_row = QHBoxLayout()
        bd_row.setSpacing(4)
        away_c = "#FBBF24" if t.is_dark else "#B45309"
        blk_c = "#FDA4AF" if t.is_dark else "#BE123C"
        man_c = "#C4B5FD" if t.is_dark else "#6D28D9"
        away_col, self.away_title_lbl, self.away_val_label = _make_breakdown_col("Away", away_c, t.text_primary)
        blocked_col, self.blocked_title_lbl, self.blocked_val_label = _make_breakdown_col("Blocked", blk_c, t.text_primary)
        manual_col, self.manual_title_lbl, self.manual_val_label = _make_breakdown_col("Manual", man_c, t.text_primary)
        bd_row.addWidget(away_col, stretch=1)
        bd_row.addWidget(blocked_col, stretch=1)
        bd_row.addWidget(manual_col, stretch=1)
        hero_lay.addLayout(bd_row)

        # Primary Action Dock
        act_row = QHBoxLayout()
        act_row.setSpacing(8)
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

        recovery_row = QHBoxLayout()
        recovery_row.setSpacing(8)
        self.add_back_btn = QPushButton("Add Time Back")
        self.add_back_btn.setMinimumHeight(30)
        self.add_back_btn.setVisible(False)
        self.add_back_btn.setToolTip("Recover the last false pause into active study time")
        self.add_back_btn.clicked.connect(lambda: self.controller.add_time_back())

        self.allow_session_btn = QPushButton("Allow for this session")
        self.allow_session_btn.setMinimumHeight(30)
        self.allow_session_btn.setVisible(False)
        self.allow_session_btn.setToolTip("Allow the blocked window title for the rest of this session")
        self.allow_session_btn.clicked.connect(lambda: self.controller.allow_for_this_session())
        recovery_row.addWidget(self.add_back_btn)
        recovery_row.addWidget(self.allow_session_btn)
        recovery_row.addStretch()
        hero_lay.addLayout(recovery_row)

        left_col.addWidget(hero_card)

        # Recent Sessions list inside a single surface
        hist_card = QFrame()
        hist_card.setObjectName("stageSurface")
        hist_lay = QVBoxLayout(hist_card)
        hist_lay.setContentsMargins(16, 12, 16, 12)
        hist_lay.setSpacing(8)

        hist_hdr = QHBoxLayout()
        self.hist_title = QLabel("Recent Sessions")
        self.hist_title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.text_secondary};")
        self.session_count_lbl = QLabel("0 recorded")
        self.session_count_lbl.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {t.text_secondary};"
            f"background-color: {t.well_bg}; border-radius: 8px; padding: 2px 8px;"
        )
        hist_hdr.addWidget(self.hist_title)
        hist_hdr.addStretch()
        hist_hdr.addWidget(self.session_count_lbl)
        hist_lay.addLayout(hist_hdr)

        self.sessions_list = QListWidget()
        self.sessions_list.setStyleSheet(
            f"""
            QListWidget {{
                background-color: {t.well_bg};
                border: none;
                border-radius: 12px;
                padding: 4px;
                color: {t.text_primary};
            }}
            QListWidget::item {{ border-bottom: 1px solid {t.well_border}; }}
            QListWidget::item:selected {{ background-color: {t.accent_tint_bg}; border-radius: 6px; }}
            """
        )
        hist_lay.addWidget(self.sessions_list, stretch=1)
        left_col.addWidget(hist_card, stretch=1)

        split.addLayout(left_col, stretch=5)

        # RIGHT COLUMN: Dedicated Live AI Camera Viewfinder
        self.preview_card = QFrame()
        self.preview_card.setObjectName("stageSurface")
        prev_lay = QVBoxLayout(self.preview_card)
        prev_lay.setContentsMargins(16, 14, 16, 14)
        prev_lay.setSpacing(10)

        prev_hdr = QHBoxLayout()
        self.prev_title = QLabel("Live AI Camera")
        self.prev_title.setFixedHeight(22)
        self.prev_title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.text_secondary};")
        self.guide_btn = QPushButton("Phone / Dual Cam Guide")
        self.guide_btn.setFixedHeight(24)
        self.guide_btn.clicked.connect(self._open_camera_guide)
        self.preview_chk = QCheckBox("Show Preview")
        self.preview_chk.setChecked(self.controller.config.show_camera_preview)
        self.preview_chk.toggled.connect(self._on_preview_toggled)
        prev_hdr.addWidget(self.prev_title)
        prev_hdr.addStretch()
        prev_hdr.addWidget(self.guide_btn)
        prev_hdr.addWidget(self.preview_chk)
        prev_lay.addLayout(prev_hdr)

        prev_split = QHBoxLayout()
        prev_split.setSpacing(8)
        self.preview_label = QLabel("Camera 1 preview will appear here when started")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumHeight(280)
        self.preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: none; border-radius: 14px;"
            f"color: {t.text_secondary}; font-size: 12px; font-weight: 600;"
        )
        self.secondary_preview_label = QLabel("Camera 2 (Dual Cam)")
        self.secondary_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.secondary_preview_label.setMinimumHeight(280)
        self.secondary_preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.secondary_preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: none; border-radius: 14px;"
            f"color: {t.text_secondary}; font-size: 12px; font-weight: 600;"
        )
        self.secondary_preview_label.setVisible(self.controller.config.enable_dual_camera)
        prev_split.addWidget(self.preview_label, stretch=1)
        prev_split.addWidget(self.secondary_preview_label, stretch=1)
        prev_lay.addLayout(prev_split, stretch=1)

        prev_foot = QHBoxLayout()
        self.ai_label = QLabel("Camera idle")
        self.ai_label.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {t.accent_light};")
        self.priv_note_lbl = QLabel("Local audit snapshots every 120s • Zero cloud")
        self.priv_note_lbl.setStyleSheet(f"font-size: 10px; color: {t.text_secondary};")
        prev_foot.addWidget(self.ai_label)
        prev_foot.addStretch()
        prev_foot.addWidget(self.priv_note_lbl)
        prev_lay.addLayout(prev_foot)

        split.addWidget(self.preview_card, stretch=5)
        root.addLayout(split, stretch=1)

        return page

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        enable_windows_acrylic(int(self.winId()), is_dark=self._theme.is_dark)

    def _set_active_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 2:
            self.insights_view.refresh()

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
        self._apply_ui_theme(new_cfg.theme)
        self.quick_theme_combo.blockSignals(True)
        self.quick_theme_combo.setCurrentText(new_cfg.theme)
        self.quick_theme_combo.blockSignals(False)

    def _apply_ui_theme(self, theme_name: str) -> None:
        t = get_theme(theme_name)
        self._theme = t
        enable_windows_acrylic(int(self.winId()), is_dark=t.is_dark)
        self.mini_window.set_theme(theme_name)
        self.setStyleSheet(build_studio_qss(theme_name))
        self.ambient_view.apply_theme(theme_name)
        self.insights_view.apply_theme(theme_name)
        self.settings_view.apply_theme(theme_name)

        self.title_lbl.setStyleSheet(f"font-size: 19px; font-weight: 800; color: {t.text_primary};")
        self.hotkey_pill.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 9px; font-weight: 700; color: {t.text_secondary};"
            f"background-color: {t.well_bg}; border-radius: 6px; padding: 3px 6px;"
        )
        self.today_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {t.accent_light};"
        )
        self.streak_label.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self._rail_theme_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {t.text_secondary}; padding-left: 2px;")

        self.clock_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 60px; font-weight: 700; letter-spacing: 2px; color: {t.text_primary};"
        )
        self.stops_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.text_secondary};"
            f"background-color: {t.well_bg}; border-radius: 8px; padding: 5px 10px;"
        )
        self.goal_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self.goal_bar.setStyleSheet(
            f"QProgressBar {{ background-color: rgba(148, 163, 184, 0.20); border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background-color: {t.accent_light}; border-radius: 2px; }}"
        )
        self.inf_badge.setStyleSheet(
            f"font-size: 9px; font-weight: 700; color: {t.accent_light};"
            f"background-color: {t.accent_tint_bg}; border: 1px solid {t.accent_tint_border};"
            "border-radius: 7px; padding: 2px 8px;"
        )
        self.pomo_badge.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {t.accent_light};"
            f"background-color: {t.accent_tint_bg}; border: 1px solid {t.accent_tint_border};"
            "border-radius: 10px; padding: 4px 10px;"
        )
        val_style = (
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 13px; font-weight: 700; color: {t.text_primary}; background: transparent;"
        )
        self.away_val_label.setStyleSheet(val_style)
        self.blocked_val_label.setStyleSheet(val_style)
        self.manual_val_label.setStyleSheet(val_style)

        self.hist_title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.text_secondary};")
        self.session_count_lbl.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {t.text_secondary};"
            f"background-color: {t.well_bg}; border-radius: 8px; padding: 2px 8px;"
        )
        self.sessions_list.setStyleSheet(
            f"""
            QListWidget {{
                background-color: {t.well_bg};
                border: none;
                border-radius: 12px;
                padding: 4px;
                color: {t.text_primary};
            }}
            QListWidget::item {{ border-bottom: 1px solid {t.well_border}; }}
            QListWidget::item:selected {{ background-color: {t.accent_tint_bg}; border-radius: 6px; }}
            """
        )
        self.prev_title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.text_secondary};")
        self.preview_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: none; border-radius: 14px;"
            f"color: {t.text_secondary}; font-size: 12px; font-weight: 600;"
        )
        self.ai_label.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {t.accent_light};")
        self.priv_note_lbl.setStyleSheet(f"font-size: 10px; color: {t.text_secondary};")
        away_c = "#FBBF24" if t.is_dark else "#B45309"
        blk_c = "#FDA4AF" if t.is_dark else "#BE123C"
        man_c = "#C4B5FD" if t.is_dark else "#6D28D9"
        self.away_title_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {away_c}; background: transparent;")
        self.blocked_title_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {blk_c}; background: transparent;")
        self.manual_title_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {man_c}; background: transparent;")
        self._on_sessions_changed(self._recent_records)
        self.controller._emit_snapshot()

    def _setup_tray(self) -> None:
        self.tray_icon = QSystemTrayIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon),
            self,
        )
        self.tray_icon.setToolTip("FaceClock — Focus Studio")
        menu = QMenu()
        menu.addAction("Show Focus Studio", self._switch_to_main)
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
                None, _HOTKEY_ID, _MOD_CONTROL | _MOD_ALT, _VK_F
            )
            self._hotkey_registered = bool(ok)
        except Exception:
            self._hotkey_registered = False

    def _show_tray_alert(self, msg: str) -> None:
        if self.controller.config.enable_notifications and self.tray_icon.isVisible():
            self.tray_icon.showMessage("FaceClock", msg, QSystemTrayIcon.MessageIcon.Information, 4000)

    def _maybe_send_streak_reminder(self) -> None:
        cfg = self.controller.config
        if not (cfg.enable_notifications and cfg.enable_streak_reminder):
            return
        if self.controller._today_saved_seconds >= 60:
            return
        streak = self.controller._streak_days
        if streak > 0:
            self._show_tray_alert(f"Keep your {streak}-day study streak alive today!")
        else:
            self._show_tray_alert("Ready to start your study streak today?")

    def _minimize_to_mini(self) -> None:
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self._switch_to_mini()

    def changeEvent(self, event: QEvent) -> None:
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and self.controller.config.minimize_to_mini_clock
        ):
            QTimer.singleShot(0, self._minimize_to_mini)
        super().changeEvent(event)

    def _on_eye_wakeup(self, msg: str) -> None:
        self.ambient_mixer.trigger_wakeup_alarm()
        self._show_tray_alert(msg)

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
            self.preview_label.setText("Camera preview hidden")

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
            self.preview_label.setText("Camera preview hidden")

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
            self.sessions_list.addItem("No saved sessions yet. Click Start Study!")
            return
        for rec in records:
            item = QListWidgetItem()
            widget = _build_session_item_widget(rec, self._theme)
            item.setSizeHint(widget.sizeHint())
            self.sessions_list.addItem(item)
            self.sessions_list.setItemWidget(item, widget)

    def _on_snapshot(self, snap: UIStateSnapshot) -> None:
        self.clock_label.setText(format_duration(snap.active_seconds))
        self.today_label.setText(f"Today: {format_duration(snap.today_total_seconds)}")
        self.streak_label.setText(f"{snap.streak_days}d streak")
        self.away_val_label.setText(format_duration(snap.away_seconds))
        self.blocked_val_label.setText(format_duration(snap.blocked_seconds))
        self.manual_val_label.setText(format_duration(snap.manual_seconds))
        self.ai_label.setText(snap.ai_status)

        cam_prefix = (
            "Camera on · "
            if (snap.state != StudyState.IDLE or self.controller.config.auto_start_when_seated)
            else ""
        )
        if self.controller.config.enable_study_snapshots:
            if self.controller.config.pause_only_snapshots:
                self.priv_note_lbl.setText(f"{cam_prefix}Pause-only audit · Processed locally · Zero cloud")
            else:
                interval_s = int(self.controller.config.snapshot_interval_seconds)
                self.priv_note_lbl.setText(f"{cam_prefix}Local audit ({interval_s}s) · Zero cloud")
        else:
            self.priv_note_lbl.setText(f"{cam_prefix}Processed locally · Zero cloud")

        if snap.daily_goal_seconds > 0:
            pct = min(100, int((snap.today_total_seconds / snap.daily_goal_seconds) * 100))
            done_m = int(snap.today_total_seconds // 60)
            goal_mins = int(snap.daily_goal_seconds // 60)
            rem_m = max(0, goal_mins - done_m)
            self.goal_lbl.setText(f"Daily Goal: {pct}% of {goal_mins}m  •  {done_m}m done, {rem_m}m left")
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

        away_reason = snap.pause_reason or "Away"
        badge_styles = {
            StudyState.IDLE: ("●  IDLE — Ready to study", self._theme.well_bg, self._theme.text_secondary),
            StudyState.STUDYING: ("●  STUDYING — Focused", "rgba(16,185,129,0.18)", "#34D399" if self._theme.is_dark else "#059669"),
            StudyState.PAUSED_AWAY: (f"●  PAUSED — {away_reason}", "rgba(245,158,11,0.18)", "#FBBF24" if self._theme.is_dark else "#D97706"),
            StudyState.PAUSED_BLOCKED_APP: (
                f"●  PAUSED — {snap.blocked_reason or 'Blocked'}",
                "rgba(244,63,94,0.20)",
                "#FDA4AF" if self._theme.is_dark else "#E11D48",
            ),
            StudyState.PAUSED_MANUAL: ("●  PAUSED — Manual", "rgba(139,92,246,0.20)", "#C4B5FD" if self._theme.is_dark else "#7C3AED"),
        }
        text, bg, fg = badge_styles[snap.state]
        self.status_badge.setText(text)
        self.status_badge.setToolTip(snap.ai_status)
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {fg};"
            "border-radius: 12px; padding: 4px 12px; font-weight: 700; font-size: 11px;"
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
            summary = "  •  ".join(
                f"{s.label} {format_duration(s.elapsed_seconds)} (+{format_duration(s.split_seconds)})"
                for s in recent
            )
            self.stops_label.setText(f"Checkpoints ({len(snap.time_stops)}):  {summary}")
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
        if status.startswith("Connected"):
            bg, fg = "rgba(16, 185, 129, 0.18)", ("#34D399" if self._theme.is_dark else "#059669")
        elif status.startswith("Starting"):
            bg, fg = "rgba(245, 158, 11, 0.18)", ("#FBBF24" if self._theme.is_dark else "#D97706")
        elif status == "Offline":
            bg, fg = "rgba(244, 63, 94, 0.20)", ("#FDA4AF" if self._theme.is_dark else "#E11D48")
        else:
            bg, fg = self._theme.well_bg, self._theme.text_secondary
        self.ollama_badge.setText(f"● Ollama: {status}")
        self.ollama_badge.setStyleSheet(
            f"font-size: 9px; font-weight: 700; color: {fg}; background-color: {bg};"
            "border-radius: 6px; padding: 2px 8px;"
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        if getattr(self, "_hotkey_registered", False):
            try:
                ctypes.windll.user32.UnregisterHotKey(None, _HOTKEY_ID)  # type: ignore[attr-defined]
            except Exception:
                pass
        self.tray_icon.hide()
        self.ambient_mixer.stop_all()
        self.mini_window.close()
        self.controller.shutdown()
        super().closeEvent(event)
