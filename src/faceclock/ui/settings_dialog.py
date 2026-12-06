"""Grouped, auto-saving Preferences view & standalone dialog for FaceClock Studio."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from faceclock.config import (
    DEFAULT_ALLOWED_WINDOW_KEYWORDS,
    DEFAULT_BLOCKED_PROCESSES,
    DEFAULT_BLOCKED_WINDOW_KEYWORDS,
    FOCUS_PROFILES,
    AppConfig,
)
from faceclock.ui.glass_theme import THEMES, enable_windows_acrylic, get_theme
from faceclock.ui.widgets import ToggleSwitch


class SettingsView(QWidget):
    """Embeddable grouped Preferences workspace with auto-save on change."""

    config_saved = Signal(object)
    calibration_requested = Signal()
    guide_requested = Signal()

    def __init__(
        self,
        config: AppConfig,
        embedded: bool = True,
        parent: QWidget | None = None,
        *,
        phone_cam_server: object | None = None,
    ) -> None:
        super().__init__(parent)
        self._base_config = config
        self._phone_cam_server = phone_cam_server
        self._theme = get_theme(config.theme)
        self._embedded = embedded
        self._loading = True
        self._section_headers: list[QLabel] = []
        self._muted_labels: list[QLabel] = []
        self._cards: list[QFrame] = []
        self._toggles: list[ToggleSwitch] = []

        self._text_save_timer = QTimer(self)
        self._text_save_timer.setSingleShot(True)
        self._text_save_timer.setInterval(450)
        self._text_save_timer.timeout.connect(self._emit_save)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel("Preferences")
        self.title_lbl.setStyleSheet(
            f"font-size: 20px; font-weight: 800; color: {self._theme.text_primary};"
        )
        hdr.addWidget(self.title_lbl)
        hdr.addStretch()

        self.auto_saved_lbl = QLabel("Auto-saves on change")
        self.auto_saved_lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 600; color: {self._theme.text_secondary};"
        )
        hdr.addWidget(self.auto_saved_lbl)

        if embedded:
            self.reset_btn = QPushButton("Reset Defaults")
            self.reset_btn.clicked.connect(self._reset_defaults)
            hdr.addWidget(self.reset_btn)
        outer.addLayout(hdr)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_ai_goals_tab(config), "AI, Camera && Goals")
        self.tabs.addTab(self._build_blocking_tab(config), "Blocking && Profiles")
        outer.addWidget(self.tabs, stretch=1)

        self._wire_auto_save()
        self._loading = False

    def _make_toggle(self, text: str, checked: bool) -> ToggleSwitch:
        sw = ToggleSwitch(
            text,
            accent_hex=self._theme.accent_light,
            is_dark=self._theme.is_dark,
        )
        sw.setChecked(checked)
        self._toggles.append(sw)
        return sw

    def _make_group_card(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        t = self._theme
        card = QFrame()
        card.setObjectName("sectionCard")
        self._cards.append(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        hdr = QLabel(title)
        hdr.setStyleSheet(
            f"font-size: 12px; font-weight: 700; color: {t.accent_light}; background: transparent;"
        )
        self._section_headers.append(hdr)
        lay.addWidget(hdr)
        return card, lay

    def _emit_save(self) -> None:
        if self._loading:
            return
        cfg = self.build_config()
        self._base_config = cfg
        self.auto_saved_lbl.setText("Saved")
        self.config_saved.emit(cfg)

    def _schedule_text_save(self) -> None:
        if not self._loading:
            self.auto_saved_lbl.setText("Saving...")
            self._text_save_timer.start()

    def _wire_auto_save(self) -> None:
        for combo in (
            self.mode_combo,
            self.source_mode_combo,
            self.camera_combo,
            self.backup_camera_combo,
            self.sec_source_combo,
            self.sec_camera_combo,
            self.theme_combo,
            self.profile_combo,
        ):
            combo.currentIndexChanged.connect(self._emit_save)

        for chk in (
            self.low_power_chk,
            self.pose_fallback_chk,
            self.dual_cam_chk,
            self.auto_start_chk,
            self.phone_chk,
            self.eye_alarm_chk,
            self.pomo_chk,
            self.snap_chk,
            self.pause_only_snap_chk,
            self.minimize_mini_chk,
            self.notify_chk,
            self.streak_rem_chk,
            self.vlm_chk,
            self.all_windows_chk,
        ):
            chk.toggled.connect(self._emit_save)

        for spin in (
            self.away_spin,
            self.return_spin,
            self.eye_alarm_spin,
            self.goal_spin,
            self.streak_min_spin,
            self.pomo_work_spin,
            self.pomo_break_spin,
            self.snap_interval_spin,
            self.retention_spin,
            self.preview_fps_spin,
        ):
            spin.valueChanged.connect(self._emit_save)

        self.ip_url_edit.textChanged.connect(self._schedule_text_save)
        self.sec_ip_edit.textChanged.connect(self._schedule_text_save)
        self.vlm_model_edit.textChanged.connect(self._schedule_text_save)
        self.proc_edit.textChanged.connect(self._schedule_text_save)
        self.kw_edit.textChanged.connect(self._schedule_text_save)
        self.allow_edit.textChanged.connect(self._schedule_text_save)

    def set_config(self, config: AppConfig) -> None:
        self._loading = True
        self._base_config = config
        self.theme_combo.setCurrentText(config.theme)
        self.apply_theme(config.theme)
        self._loading = False

    def apply_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        t = self._theme
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {t.text_primary};")
        self.auto_saved_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        for lbl in self._section_headers:
            lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.accent_light}; background: transparent;")
        for lbl in self._muted_labels:
            lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary}; background: transparent;")
        for sw in self._toggles:
            sw.set_theme_colors(t.accent_light, t.is_dark)
        self.calib_label.setStyleSheet(
            f"background-color: {t.btn_bg}; border: 1px solid {t.well_border}; border-radius: 3px;"
            "padding: 7px 10px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.accent_light};"
        )

    def _build_ai_goals_tab(self, config: AppConfig) -> QWidget:
        t = self._theme
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Group 1: Detection & Camera
        cam_card, cam_lay = self._make_group_card("Detection & Camera")

        self.mode_combo = QComboBox()
        self.mode_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.mode_combo.setMinimumContentsLength(18)
        self.mode_combo.addItem("AI Attention + Presence (MediaPipe + YuNet)", "landmarker")
        self.mode_combo.addItem("Presence Only (YuNet / OpenCV)", "presence_only")
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(config.detection_mode)))
        cam_lay.addWidget(self.mode_combo)

        calib_row = QHBoxLayout()
        calib_row.setSpacing(8)
        self.calib_label = QLabel("Live Calibration: Start camera to inspect Yaw / Pitch / Eye")
        self.calib_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.calib_label.setMinimumWidth(120)
        self.calib_label.setStyleSheet(
            f"background-color: {t.btn_bg}; border: 1px solid {t.well_border}; border-radius: 3px;"
            "padding: 7px 10px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.accent_light};"
        )
        self.calibrate_btn = QPushButton("Guided Calibration...")
        self.calibrate_btn.clicked.connect(self.calibration_requested.emit)
        calib_row.addWidget(self.calib_label, stretch=1)
        calib_row.addWidget(self.calibrate_btn)
        cam_lay.addLayout(calib_row)

        src_row = QHBoxLayout()
        src_row.setSpacing(8)
        src_lbl = QLabel("Camera Source:")
        src_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.source_mode_combo = QComboBox()
        self.source_mode_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.source_mode_combo.setMinimumContentsLength(16)
        self.source_mode_combo.addItem("USB / Built-in Webcam", "usb")
        self.source_mode_combo.addItem("FaceClock Phone Cam (Built-in QR)", "phone_cam")
        self.source_mode_combo.addItem("Phone IP Camera (MJPEG / RTSP)", "ip_stream")
        self.source_mode_combo.setCurrentIndex(
            max(0, self.source_mode_combo.findData(config.camera_source_mode))
        )
        self.source_mode_combo.currentIndexChanged.connect(self._sync_ip_cam_visibility)
        guide_btn = QPushButton("Setup Guide & QR...")
        guide_btn.clicked.connect(self.guide_requested.emit)
        src_row.addWidget(src_lbl)
        src_row.addWidget(self.source_mode_combo, stretch=1)
        src_row.addWidget(guide_btn)
        cam_lay.addLayout(src_row)

        self.ip_cam_panel = QWidget()
        ip_lay = QVBoxLayout(self.ip_cam_panel)
        ip_lay.setContentsMargins(0, 2, 0, 2)
        ip_lay.setSpacing(6)

        ip_row = QHBoxLayout()
        ip_row.setSpacing(8)
        self.ip_url_edit = QLineEdit(config.ip_camera_url)
        self.ip_url_edit.setPlaceholderText("http://192.168.1.42:8080/video  or  rtsp://...")
        self.test_ip_btn = QPushButton("Test Stream")
        self.test_ip_btn.clicked.connect(self._test_ip_stream)
        ip_row.addWidget(self.ip_url_edit, stretch=1)
        ip_row.addWidget(self.test_ip_btn)
        ip_lay.addLayout(ip_row)

        self.ip_status_lbl = QLabel(
            "Local Wi-Fi only (LAN): FaceClock connects directly to your phone's IP Webcam / "
            "DroidCam MJPEG or RTSP stream — video stays in local memory and never leaves your network."
        )
        self.ip_status_lbl.setWordWrap(True)
        self.ip_status_lbl.setStyleSheet(
            f"font-size: 11px; color: {t.text_secondary}; background: transparent;"
        )
        self._muted_labels.append(self.ip_status_lbl)
        ip_lay.addWidget(self.ip_status_lbl)
        cam_lay.addWidget(self.ip_cam_panel)
        self._sync_ip_cam_visibility()

        cam_row = QHBoxLayout()
        cam_row.setSpacing(8)
        cam_lbl = QLabel("Primary Camera:")
        cam_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.camera_combo = QComboBox()
        refresh_cam_btn = QPushButton("Refresh")
        refresh_cam_btn.setFixedWidth(74)
        refresh_cam_btn.clicked.connect(self._refresh_cameras)
        test_prim_btn = QPushButton("Test")
        test_prim_btn.setFixedWidth(60)
        test_prim_btn.clicked.connect(lambda: self._test_camera_role("primary"))
        cam_row.addWidget(cam_lbl)
        cam_row.addWidget(self.camera_combo, stretch=1)
        cam_row.addWidget(refresh_cam_btn)
        cam_row.addWidget(test_prim_btn)
        cam_lay.addLayout(cam_row)

        backup_row = QHBoxLayout()
        backup_row.setSpacing(8)
        backup_lbl = QLabel("Backup (5s fallback):")
        backup_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.backup_camera_combo = QComboBox()
        test_bkp_btn = QPushButton("Test")
        test_bkp_btn.setFixedWidth(60)
        test_bkp_btn.clicked.connect(lambda: self._test_camera_role("backup"))
        backup_row.addWidget(backup_lbl)
        backup_row.addWidget(self.backup_camera_combo, stretch=1)
        backup_row.addWidget(test_bkp_btn)
        cam_lay.addLayout(backup_row)

        self._populate_cameras(
            primary_index=config.camera_index,
            backup_index=config.backup_camera_index,
        )

        self.low_power_chk = self._make_toggle(
            "Adaptive Low-Power Mode (1 fps when stable)",
            config.enable_adaptive_low_power,
        )
        cam_lay.addWidget(self.low_power_chk)

        self.pose_fallback_chk = self._make_toggle(
            "Pose & Person desk fallback (when face is down)",
            config.enable_pose_fallback,
        )
        cam_lay.addWidget(self.pose_fallback_chk)

        self.dual_cam_chk = self._make_toggle(
            "Dual Camera Mode (2 cameras + OR presence fusion)",
            config.enable_dual_camera,
        )
        self.dual_cam_chk.toggled.connect(self._sync_dual_cam_visibility)
        cam_lay.addWidget(self.dual_cam_chk)

        self.dual_panel = QWidget()
        dual_lay = QVBoxLayout(self.dual_panel)
        dual_lay.setContentsMargins(0, 2, 0, 2)
        dual_lay.setSpacing(6)
        sec_row = QHBoxLayout()
        sec_lbl = QLabel("Camera 2 Source:")
        sec_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.sec_source_combo = QComboBox()
        self.sec_source_combo.addItem("FaceClock Phone Cam (Built-in QR)", "phone_cam")
        self.sec_source_combo.addItem("USB / Built-in Webcam", "usb")
        self.sec_source_combo.addItem("Phone IP Camera (MJPEG / RTSP)", "ip_stream")
        self.sec_source_combo.setCurrentIndex(
            max(0, self.sec_source_combo.findData(config.secondary_camera_source))
        )
        self.sec_source_combo.currentIndexChanged.connect(self._sync_dual_cam_visibility)
        self.sec_camera_combo = QComboBox()
        test_sec_btn = QPushButton("Test")
        test_sec_btn.setFixedWidth(60)
        test_sec_btn.clicked.connect(lambda: self._test_camera_role("secondary"))
        sec_row.addWidget(sec_lbl)
        sec_row.addWidget(self.sec_source_combo, stretch=1)
        sec_row.addWidget(self.sec_camera_combo, stretch=1)
        sec_row.addWidget(test_sec_btn)
        dual_lay.addLayout(sec_row)

        self.sec_ip_edit = QLineEdit(config.secondary_ip_camera_url)
        self.sec_ip_edit.setPlaceholderText("Camera 2 IP/RTSP URL (if using IP stream)")
        dual_lay.addWidget(self.sec_ip_edit)
        cam_lay.addWidget(self.dual_panel)
        self._populate_secondary_cameras(config.secondary_camera_index)
        self._sync_dual_cam_visibility()

        self.cam_test_panel = QWidget()
        self.cam_test_panel.setVisible(False)
        test_lay = QHBoxLayout(self.cam_test_panel)
        test_lay.setContentsMargins(0, 4, 0, 0)
        test_lay.setSpacing(10)
        self.cam_test_thumb = QLabel()
        self.cam_test_thumb.setFixedSize(128, 96)
        self.cam_test_thumb.setStyleSheet(
            f"background-color: {t.btn_bg}; border-radius: 8px;"
        )
        self.cam_test_status = QLabel("")
        self.cam_test_status.setWordWrap(True)
        self.cam_test_status.setStyleSheet(
            f"font-size: 11px; font-weight: 600; color: {t.accent_light};"
        )
        test_lay.addWidget(self.cam_test_thumb)
        test_lay.addWidget(self.cam_test_status, stretch=1)
        cam_lay.addWidget(self.cam_test_panel)

        root.addWidget(cam_card)

        # Group 2: Timers & Alarms
        timer_card, timer_lay = self._make_group_card("Timers & Attention Alarms")

        timing_row = QHBoxLayout()
        timing_row.setSpacing(10)
        away_card, self.away_spin = self._make_spin_card("Away Grace", is_float=True)
        self.away_spin.setRange(1.0, 120.0)
        self.away_spin.setSuffix(" s")
        self.away_spin.setValue(config.away_grace_seconds)

        ret_card, self.return_spin = self._make_spin_card("Return Confirm", is_float=True)
        self.return_spin.setRange(0.5, 30.0)
        self.return_spin.setSuffix(" s")
        self.return_spin.setValue(config.return_confirm_seconds)

        timing_row.addWidget(away_card)
        timing_row.addWidget(ret_card)
        timer_lay.addLayout(timing_row)

        self.auto_start_chk = self._make_toggle(
            "Hands-free Auto-Start when seated at desk (3s)",
            config.auto_start_when_seated,
        )
        timer_lay.addWidget(self.auto_start_chk)

        self.phone_chk = self._make_toggle(
            "Detect smartphone in hand (YOLOv8n ONNX)",
            config.enable_phone_detector,
        )
        timer_lay.addWidget(self.phone_chk)

        eye_row = QHBoxLayout()
        self.eye_alarm_chk = self._make_toggle(
            "Wake-up sound when eyes stay closed (pitch-scaled)",
            config.enable_eye_wakeup_alarm,
        )
        eye_lbl = QLabel("After:")
        self.eye_alarm_spin = QSpinBox()
        self.eye_alarm_spin.setRange(5, 300)
        self.eye_alarm_spin.setSuffix(" s")
        self.eye_alarm_spin.setValue(int(config.eye_closed_alarm_seconds))
        eye_row.addWidget(self.eye_alarm_chk)
        eye_row.addStretch()
        eye_row.addWidget(eye_lbl)
        eye_row.addWidget(self.eye_alarm_spin)
        timer_lay.addLayout(eye_row)
        root.addWidget(timer_card)

        # Group 3: Goals, Streak & Pomodoro
        goals_card, goals_lay = self._make_group_card("Goals, Streak & Pomodoro")

        goals_row = QHBoxLayout()
        goals_row.setSpacing(10)
        goal_card, self.goal_spin = self._make_spin_card("Daily Goal", is_float=False)
        self.goal_spin.setRange(0, 720)
        self.goal_spin.setSuffix(" min")
        self.goal_spin.setValue(config.daily_goal_minutes)

        streak_card, self.streak_min_spin = self._make_spin_card("Streak Min", is_float=False)
        self.streak_min_spin.setRange(1, 240)
        self.streak_min_spin.setSuffix(" min")
        self.streak_min_spin.setValue(config.streak_minimum_minutes)

        pomo_w_card, self.pomo_work_spin = self._make_spin_card("Pomodoro Work", is_float=False)
        self.pomo_work_spin.setRange(5, 180)
        self.pomo_work_spin.setSuffix(" min")
        self.pomo_work_spin.setValue(config.pomodoro_work_minutes)

        pomo_b_card, self.pomo_break_spin = self._make_spin_card("Break", is_float=False)
        self.pomo_break_spin.setRange(1, 60)
        self.pomo_break_spin.setSuffix(" min")
        self.pomo_break_spin.setValue(config.pomodoro_break_minutes)

        goals_row.addWidget(goal_card)
        goals_row.addWidget(streak_card)
        goals_row.addWidget(pomo_w_card)
        goals_row.addWidget(pomo_b_card)
        goals_lay.addLayout(goals_row)

        self.pomo_chk = self._make_toggle(
            "Enable Pomodoro Work / Break Cycle Alerts",
            config.pomodoro_enabled,
        )
        goals_lay.addWidget(self.pomo_chk)
        root.addWidget(goals_card)

        # Group 4: Appearance & Privacy
        priv_card, priv_lay = self._make_group_card("Appearance & Privacy")

        theme_row = QHBoxLayout()
        theme_lbl = QLabel("Theme:")
        theme_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.theme_combo = QComboBox()
        for name in THEMES.keys():
            self.theme_combo.addItem(name)
        self.theme_combo.setCurrentText(config.theme if config.theme in THEMES else "Midnight Glass")
        theme_row.addWidget(theme_lbl)
        theme_row.addWidget(self.theme_combo, stretch=1)
        priv_lay.addLayout(theme_row)

        self.minimize_mini_chk = self._make_toggle(
            "Minimize main window to Mini Clock instead of taskbar",
            config.minimize_to_mini_clock,
        )
        priv_lay.addWidget(self.minimize_mini_chk)

        notif_row = QHBoxLayout()
        self.notify_chk = self._make_toggle("Desktop notifications", config.enable_notifications)
        self.streak_rem_chk = self._make_toggle("Daily streak reminder", config.enable_streak_reminder)
        notif_row.addWidget(self.notify_chk)
        notif_row.addWidget(self.streak_rem_chk)
        notif_row.addStretch()
        priv_lay.addLayout(notif_row)

        snap_row = QHBoxLayout()
        self.snap_chk = self._make_toggle("Study Audit Photos", config.enable_study_snapshots)
        self.pause_only_snap_chk = self._make_toggle("Pause-only", config.pause_only_snapshots)
        snap_lbl = QLabel("Every:")
        self.snap_interval_spin = QSpinBox()
        self.snap_interval_spin.setRange(15, 1800)
        self.snap_interval_spin.setSuffix(" s")
        self.snap_interval_spin.setValue(int(config.snapshot_interval_seconds))
        keep_lbl = QLabel("Keep:")
        self.retention_spin = QSpinBox()
        self.retention_spin.setRange(1, 90)
        self.retention_spin.setSuffix(" d")
        self.retention_spin.setValue(config.snapshot_retention_days)
        snap_row.addWidget(self.snap_chk)
        snap_row.addWidget(self.pause_only_snap_chk)
        snap_row.addStretch()
        snap_row.addWidget(snap_lbl)
        snap_row.addWidget(self.snap_interval_spin)
        snap_row.addWidget(keep_lbl)
        snap_row.addWidget(self.retention_spin)
        priv_lay.addLayout(snap_row)
        root.addWidget(priv_card)

        # Group 5: Collapsible Advanced section
        self.adv_toggle_btn = QPushButton("[+] Advanced (Preview FPS & Optional Local VLM)")
        self.adv_toggle_btn.setCheckable(True)
        self.adv_toggle_btn.setChecked(False)
        self.adv_toggle_btn.clicked.connect(self._toggle_advanced)
        root.addWidget(self.adv_toggle_btn)

        self.adv_card, adv_lay = self._make_group_card("Advanced")
        self.adv_card.setVisible(False)

        fps_row = QHBoxLayout()
        fps_lbl = QLabel("Preview Target FPS:")
        self.preview_fps_spin = QSpinBox()
        self.preview_fps_spin.setRange(10, 30)
        self.preview_fps_spin.setSuffix(" fps")
        self.preview_fps_spin.setValue(config.preview_fps)
        fps_row.addWidget(fps_lbl)
        fps_row.addStretch()
        fps_row.addWidget(self.preview_fps_spin)
        adv_lay.addLayout(fps_row)

        vlm_row = QHBoxLayout()
        self.vlm_chk = QCheckBox("Enable GPU VLM Smart Check (Ollama)")
        self.vlm_chk.setChecked(config.enable_vlm_check)
        model_lbl = QLabel("Model:")
        self.vlm_model_edit = QLineEdit(config.vlm_model)
        self.vlm_model_edit.setFixedWidth(130)
        vlm_row.addWidget(self.vlm_chk)
        vlm_row.addStretch()
        vlm_row.addWidget(model_lbl)
        vlm_row.addWidget(self.vlm_model_edit)
        adv_lay.addLayout(vlm_row)
        root.addWidget(self.adv_card)

        root.addStretch()
        scroll.setWidget(page)
        return scroll

    def _toggle_advanced(self, checked: bool) -> None:
        self.adv_card.setVisible(checked)
        self.adv_toggle_btn.setText(
            "[-] Advanced (Preview FPS & Optional Local VLM)"
            if checked
            else "[+] Advanced (Preview FPS & Optional Local VLM)"
        )

    def _build_blocking_tab(self, config: AppConfig) -> QWidget:
        t = self._theme
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(9)

        card, card_lay = self._make_group_card("Focus Profiles & Distraction Blocking")

        prof_row = QHBoxLayout()
        prof_lbl = QLabel("Focus Profile:")
        self.profile_combo = QComboBox()
        for name in (*FOCUS_PROFILES.keys(), "Custom"):
            self.profile_combo.addItem(name)
        self.profile_combo.setCurrentText(config.active_profile)
        self.profile_combo.currentTextChanged.connect(self._on_profile_selected)
        prof_row.addWidget(prof_lbl)
        prof_row.addWidget(self.profile_combo, stretch=1)
        card_lay.addLayout(prof_row)

        self.all_windows_chk = QCheckBox("Pause even if blocked site/app is in a background window")
        self.all_windows_chk.setChecked(config.check_all_visible_windows)
        card_lay.addWidget(self.all_windows_chk)
        root.addWidget(card)

        lists_row = QHBoxLayout()
        lists_row.setSpacing(12)

        proc_col = QVBoxLayout()
        proc_lbl = QLabel(f"Blocked Executables ({len(config.blocked_processes)})")
        proc_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self._muted_labels.append(proc_lbl)
        self.proc_edit = QPlainTextEdit("\n".join(config.blocked_processes))
        proc_col.addWidget(proc_lbl)
        proc_col.addWidget(self.proc_edit)

        kw_col = QVBoxLayout()
        kw_lbl = QLabel(f"Blocked Sites / Keywords ({len(config.blocked_window_keywords)})")
        kw_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self._muted_labels.append(kw_lbl)
        self.kw_edit = QPlainTextEdit("\n".join(config.blocked_window_keywords))
        kw_col.addWidget(kw_lbl)
        kw_col.addWidget(self.kw_edit)

        allow_col = QVBoxLayout()
        allow_lbl = QLabel(f"Allowed Lecture Words ({len(config.allowed_window_keywords)})")
        allow_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary};")
        self._muted_labels.append(allow_lbl)
        self.allow_edit = QPlainTextEdit("\n".join(config.allowed_window_keywords))
        allow_col.addWidget(allow_lbl)
        allow_col.addWidget(self.allow_edit)

        lists_row.addLayout(proc_col)
        lists_row.addLayout(kw_col)
        lists_row.addLayout(allow_col)
        root.addLayout(lists_row, stretch=1)

        return page

    def update_calibration(self, yaw: object, pitch: object, ear: object) -> None:
        if yaw is None or pitch is None:
            self.calib_label.setText("Live Calibration: No face detected in frame")
            return
        ear_txt = f"{ear:.2f}" if isinstance(ear, float) else "--"
        self.calib_label.setText(
            f"Live Calibration: Yaw {yaw:+.1f}°  |  Pitch {pitch:+.1f}°  |  Eye {ear_txt}"
        )

    def _sync_ip_cam_visibility(self) -> None:
        mode = str(self.source_mode_combo.currentData())
        self.ip_cam_panel.setVisible(mode == "ip_stream")
        if hasattr(self, "camera_combo"):
            self.camera_combo.setEnabled(mode == "usb")

    def _test_camera_role(self, role: str) -> None:
        from PySide6.QtGui import QPixmap
        import cv2
        from faceclock.core.controller import (
            is_valid_camera_frame,
            prescale_for_preview,
            validate_ip_camera_url,
        )

        self.cam_test_panel.setVisible(True)
        frame = None
        label = role.capitalize()

        if role == "backup":
            idx = int(self.backup_camera_combo.currentData() or 0)
            src_mode, source = "usb", idx
            label = f"Backup USB #{idx}"
        elif role == "secondary":
            src_mode = str(self.sec_source_combo.currentData())
            if src_mode == "usb":
                idx = int(self.sec_camera_combo.currentData() or 0)
                source = idx
                label = f"Camera 2 USB #{idx}"
            elif src_mode == "ip_stream":
                ok_u, res_u = validate_ip_camera_url(self.sec_ip_edit.text())
                if not ok_u:
                    self.cam_test_thumb.setPixmap(QPixmap())
                    self.cam_test_status.setText(f"Camera 2 URL invalid: {res_u}")
                    return
                source = res_u
                label = "Camera 2 IP Stream"
            else:
                source = "phone_cam"
                label = "Camera 2 Phone Cam (QR)"
        else:
            src_mode = str(self.source_mode_combo.currentData())
            if src_mode == "usb":
                idx = int(self.camera_combo.currentData() or 0)
                source = idx
                label = f"Primary USB #{idx}"
            elif src_mode == "ip_stream":
                ok_u, res_u = validate_ip_camera_url(self.ip_url_edit.text())
                if not ok_u:
                    self.cam_test_thumb.setPixmap(QPixmap())
                    self.cam_test_status.setText(f"Primary URL invalid: {res_u}")
                    return
                source = res_u
                label = "Primary IP Stream"
            else:
                source = "phone_cam"
                label = "Primary Phone Cam (QR)"

        if src_mode == "phone_cam":
            srv = self._phone_cam_server
            if srv is not None and hasattr(srv, "get_latest_frame"):
                frame = srv.get_latest_frame()
            if is_valid_camera_frame(frame is not None, frame) and frame is not None:
                h, w = frame.shape[:2]
                self.cam_test_thumb.setPixmap(QPixmap.fromImage(prescale_for_preview(frame, (128, 96))))
                self.cam_test_status.setText(f"{label} working ({w}x{h})!")
            else:
                self.cam_test_thumb.setPixmap(QPixmap())
                self.cam_test_status.setText(
                    f"{label} not streaming yet — click 'Setup Guide & QR...' and tap Start Camera on your phone."
                )
            return

        cap = (
            cv2.VideoCapture(source, cv2.CAP_FFMPEG)
            if isinstance(source, str)
            else cv2.VideoCapture(source, cv2.CAP_DSHOW)
        )
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(source)
        try:
            ok, frm = cap.read() if cap.isOpened() else (False, None)
            if is_valid_camera_frame(ok, frm) and frm is not None:
                h, w = frm.shape[:2]
                self.cam_test_thumb.setPixmap(QPixmap.fromImage(prescale_for_preview(frm, (128, 96))))
                self.cam_test_status.setText(f"{label} working ({w}x{h})!")
            else:
                self.cam_test_thumb.setPixmap(QPixmap())
                self.cam_test_status.setText(
                    f"{label} returned no valid frame (check connection or Virtual Cam)."
                )
        finally:
            cap.release()

    def _sync_dual_cam_visibility(self) -> None:
        enabled = self.dual_cam_chk.isChecked()
        self.dual_panel.setVisible(enabled)
        if enabled:
            sec_mode = str(self.sec_source_combo.currentData())
            self.sec_camera_combo.setVisible(sec_mode == "usb")
            self.sec_ip_edit.setVisible(sec_mode == "ip_stream")

    def _populate_secondary_cameras(self, target_idx: int = 0) -> None:
        devices = QMediaDevices.videoInputs()
        items = (
            [(idx, f"{idx}: {dev.description()}") for idx, dev in enumerate(devices)]
            if devices
            else [(idx, f"{idx}: Camera {idx}") for idx in range(4)]
        )
        self.sec_camera_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.sec_camera_combo.setMinimumContentsLength(16)
        self.sec_camera_combo.blockSignals(True)
        self.sec_camera_combo.clear()
        for idx, label in items:
            self.sec_camera_combo.addItem(label, idx)
        pos = self.sec_camera_combo.findData(target_idx)
        self.sec_camera_combo.setCurrentIndex(pos if pos >= 0 else 0)
        self.sec_camera_combo.blockSignals(False)

    def _test_ip_stream(self) -> None:
        from faceclock.core.controller import is_valid_camera_frame, validate_ip_camera_url
        import cv2

        ok_url, msg_or_url = validate_ip_camera_url(self.ip_url_edit.text())
        if not ok_url:
            self.ip_status_lbl.setText(f"Invalid URL: {msg_or_url}")
            return
        self.ip_status_lbl.setText("Connecting to phone stream...")
        cap = cv2.VideoCapture(msg_or_url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(msg_or_url)
        try:
            ok, frame = cap.read() if cap.isOpened() else (False, None)
            if is_valid_camera_frame(ok, frame) and frame is not None:
                h, w = frame.shape[:2]
                self.ip_status_lbl.setText(f"Connected over LAN ({w}x{h}) — ready to use.")
            else:
                self.ip_status_lbl.setText(
                    "Could not read a valid frame. Check IP/port and ensure both devices are on the same Wi-Fi."
                )
        finally:
            cap.release()

    def _refresh_cameras(self) -> None:
        self._populate_cameras(
            primary_index=int(self.camera_combo.currentData() or 0),
            backup_index=int(self.backup_camera_combo.currentData() or 0),
        )

    def _populate_cameras(self, primary_index: int = 1, backup_index: int = 0) -> None:
        devices = QMediaDevices.videoInputs()
        items = (
            [(idx, f"{idx}: {dev.description()}") for idx, dev in enumerate(devices)]
            if devices
            else [(idx, f"{idx}: Camera {idx}") for idx in range(4)]
        )
        for combo, target_idx in (
            (self.camera_combo, primary_index),
            (self.backup_camera_combo, backup_index),
        ):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(18)
            combo.blockSignals(True)
            combo.clear()
            for idx, label in items:
                combo.addItem(label, idx)
            pos = combo.findData(target_idx)
            combo.setCurrentIndex(pos if pos >= 0 else 0)
            combo.blockSignals(False)

    def _on_profile_selected(self, name: str) -> None:
        profile = FOCUS_PROFILES.get(name)
        if profile:
            self._loading = True
            self.proc_edit.setPlainText("\n".join(profile["blocked_processes"]))
            self.kw_edit.setPlainText("\n".join(profile["blocked_window_keywords"]))
            self._loading = False
            self._emit_save()

    def _make_spin_card(self, title: str, is_float: bool) -> tuple[QFrame, QSpinBox | QDoubleSpinBox]:
        card = QFrame()
        card.setObjectName("glassWell")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)
        lbl = QLabel(title)
        lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 600; color: {self._theme.text_secondary}; border: none; background: transparent;"
        )
        self._muted_labels.append(lbl)
        spin = QDoubleSpinBox() if is_float else QSpinBox()
        lay.addWidget(lbl)
        lay.addWidget(spin)
        return card, spin

    def _reset_defaults(self) -> None:
        self._loading = True
        self.mode_combo.setCurrentIndex(0)
        self.source_mode_combo.setCurrentIndex(0)
        self.ip_url_edit.setText("")
        self._sync_ip_cam_visibility()
        self._populate_cameras(primary_index=1, backup_index=0)
        self.low_power_chk.setChecked(True)
        self.pose_fallback_chk.setChecked(True)
        self.dual_cam_chk.setChecked(False)
        self.sec_source_combo.setCurrentIndex(0)
        self.sec_ip_edit.setText("")
        self._sync_dual_cam_visibility()
        self.away_spin.setValue(8.0)
        self.return_spin.setValue(2.0)
        self.auto_start_chk.setChecked(False)
        self.phone_chk.setChecked(True)
        self.eye_alarm_chk.setChecked(True)
        self.eye_alarm_spin.setValue(20)
        self.all_windows_chk.setChecked(False)
        self.vlm_chk.setChecked(False)
        self.vlm_model_edit.setText("moondream")
        self.preview_fps_spin.setValue(28)
        self.goal_spin.setValue(120)
        self.streak_min_spin.setValue(20)
        self.pomo_chk.setChecked(False)
        self.pomo_work_spin.setValue(50)
        self.pomo_break_spin.setValue(10)
        self.snap_chk.setChecked(False)
        self.pause_only_snap_chk.setChecked(False)
        self.snap_interval_spin.setValue(120)
        self.retention_spin.setValue(7)
        self.theme_combo.setCurrentText("Midnight Glass")
        self.minimize_mini_chk.setChecked(False)
        self.notify_chk.setChecked(True)
        self.streak_rem_chk.setChecked(True)
        self.profile_combo.setCurrentText("Deep Study")
        self.proc_edit.setPlainText("\n".join(DEFAULT_BLOCKED_PROCESSES))
        self.kw_edit.setPlainText("\n".join(DEFAULT_BLOCKED_WINDOW_KEYWORDS))
        self.allow_edit.setPlainText("\n".join(DEFAULT_ALLOWED_WINDOW_KEYWORDS))
        self._loading = False
        self._emit_save()

    def build_config(self) -> AppConfig:
        """Return an updated AppConfig from the view fields."""
        processes = [
            line.strip()
            for line in self.proc_edit.toPlainText().splitlines()
            if line.strip()
        ]
        keywords = [
            line.strip()
            for line in self.kw_edit.toPlainText().splitlines()
            if line.strip()
        ]
        allowed = [
            line.strip()
            for line in self.allow_edit.toPlainText().splitlines()
            if line.strip()
        ]
        return replace(
            self._base_config,
            detection_mode=str(self.mode_combo.currentData()),
            camera_source_mode=str(self.source_mode_combo.currentData()),
            ip_camera_url=self.ip_url_edit.text().strip(),
            camera_index=int(self.camera_combo.currentData() or 0),
            backup_camera_index=int(self.backup_camera_combo.currentData() or 0),
            enable_adaptive_low_power=self.low_power_chk.isChecked(),
            enable_pose_fallback=self.pose_fallback_chk.isChecked(),
            enable_dual_camera=self.dual_cam_chk.isChecked(),
            secondary_camera_source=str(self.sec_source_combo.currentData()),
            secondary_camera_index=int(self.sec_camera_combo.currentData() or 0),
            secondary_ip_camera_url=self.sec_ip_edit.text().strip(),
            preview_fps=self.preview_fps_spin.value(),
            away_grace_seconds=self.away_spin.value(),
            return_confirm_seconds=self.return_spin.value(),
            auto_start_when_seated=self.auto_start_chk.isChecked(),
            enable_phone_detector=self.phone_chk.isChecked(),
            enable_eye_wakeup_alarm=self.eye_alarm_chk.isChecked(),
            eye_closed_alarm_seconds=float(self.eye_alarm_spin.value()),
            check_all_visible_windows=self.all_windows_chk.isChecked(),
            enable_vlm_check=self.vlm_chk.isChecked(),
            vlm_model=self.vlm_model_edit.text().strip() or "moondream",
            daily_goal_minutes=self.goal_spin.value(),
            streak_minimum_minutes=self.streak_min_spin.value(),
            pomodoro_enabled=self.pomo_chk.isChecked(),
            pomodoro_work_minutes=self.pomo_work_spin.value(),
            pomodoro_break_minutes=self.pomo_break_spin.value(),
            enable_study_snapshots=self.snap_chk.isChecked(),
            pause_only_snapshots=self.pause_only_snap_chk.isChecked(),
            snapshot_interval_seconds=float(self.snap_interval_spin.value()),
            snapshot_retention_days=self.retention_spin.value(),
            theme=self.theme_combo.currentText(),
            minimize_to_mini_clock=self.minimize_mini_chk.isChecked(),
            enable_notifications=self.notify_chk.isChecked(),
            enable_streak_reminder=self.streak_rem_chk.isChecked(),
            active_profile=self.profile_combo.currentText(),
            blocked_processes=processes,
            blocked_window_keywords=keywords,
            allowed_window_keywords=allowed,
        )


class SettingsDialog(QDialog):
    """Standalone dialog wrapper around SettingsView."""

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._base_config = config
        t = get_theme(config.theme)
        self.setWindowTitle("FaceClock Preferences")
        self.resize(580, 650)
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: {t.win_bg}; color: {t.text_primary}; font-family: 'Bahnschrift', 'Segoe UI', sans-serif; }}
            QTabWidget::pane {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 4px; }}
            QTabBar::tab {{
                background-color: {t.btn_bg}; color: {t.text_secondary}; padding: 8px 14px;
                border-radius: 3px; margin-right: 4px; font-weight: 600;
            }}
            QTabBar::tab:selected {{ background-color: {t.btn_hover}; color: {t.accent_light}; }}
            QFrame#glassWell {{ background-color: {t.well_bg}; border: 1px solid {t.well_border}; border-radius: 2px; }}
            QLabel {{ color: {t.text_primary}; background: transparent; }}
            QCheckBox {{ color: {t.text_primary}; font-size: 12px; font-weight: 600; background: transparent; }}
            QCheckBox::indicator {{
                width: 15px; height: 15px; border-radius: 4px;
                border: 1px solid {t.card_border}; background-color: {t.well_bg};
            }}
            QCheckBox::indicator:checked {{ background-color: {t.accent_dark}; border-color: {t.accent_border}; }}
            QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {{
                background-color: {t.well_bg}; color: {t.text_primary};
                border: 1px solid {t.card_border}; border-radius: 8px; padding: 6px 8px;
            }}
            QPushButton {{
                background-color: {t.btn_bg}; color: {t.text_primary};
                border: 1px solid {t.card_border}; border-radius: 9px; padding: 7px 14px; font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            QPushButton#saveBtn {{
                background-color: {t.accent_dark}; color: {t.accent_btn_text}; border: none; font-weight: 700;
            }}
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        self.view = SettingsView(config, embedded=False, parent=self)
        root.addWidget(self.view, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setObjectName("saveBtn")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        enable_windows_acrylic(int(self.winId()))

    def build_config(self) -> AppConfig:
        return self.view.build_config()
