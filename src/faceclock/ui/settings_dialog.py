"""Preferences view & standalone dialog for FaceClock Studio."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Signal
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


class SettingsView(QWidget):
    """Embeddable Preferences workspace (AI, Camera, Goals, Theme, Blocking)."""

    config_saved = Signal(object)

    def __init__(self, config: AppConfig, embedded: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._base_config = config
        self._theme = get_theme(config.theme)
        self._embedded = embedded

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
        if embedded:
            self.reset_btn = QPushButton("Reset Defaults")
            self.reset_btn.clicked.connect(self._reset_defaults)
            self.save_btn = QPushButton("Save Preferences")
            self.save_btn.setObjectName("primaryBtn")
            self.save_btn.clicked.connect(self._emit_save)
            hdr.addWidget(self.reset_btn)
            hdr.addWidget(self.save_btn)
        outer.addLayout(hdr)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_ai_goals_tab(config), "AI, Camera && Goals")
        self.tabs.addTab(self._build_blocking_tab(config), "Blocking && Profiles")
        outer.addWidget(self.tabs, stretch=1)

    def _emit_save(self) -> None:
        cfg = self.build_config()
        self._base_config = cfg
        self.config_saved.emit(cfg)

    def set_config(self, config: AppConfig) -> None:
        self._base_config = config
        self.theme_combo.setCurrentText(config.theme)
        self.apply_theme(config.theme)

    def apply_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        t = self._theme
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {t.text_primary};")
        for lbl in self._section_headers:
            lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.accent_light}; background: transparent;")
        for lbl in self._muted_labels:
            lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t.text_secondary}; background: transparent;")
        self.calib_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: none; border-radius: 10px;"
            "padding: 8px 12px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.accent_light};"
        )

    def _build_ai_goals_tab(self, config: AppConfig) -> QWidget:
        t = self._theme
        self._section_headers: list[QLabel] = []
        self._muted_labels: list[QLabel] = []

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(9)

        sec1 = QLabel("AI Vision & Camera")
        sec1.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.accent_light}; background: transparent;")
        self._section_headers.append(sec1)
        root.addWidget(sec1)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("AI Attention + Presence (MediaPipe + YuNet)", "landmarker")
        self.mode_combo.addItem("Presence Only (YuNet / OpenCV)", "presence_only")
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(config.detection_mode)))
        root.addWidget(self.mode_combo)

        self.calib_label = QLabel("Live Calibration: Start camera to inspect Yaw / Pitch / Eye")
        self.calib_label.setStyleSheet(
            f"background-color: {t.well_bg}; border: none; border-radius: 10px;"
            "padding: 8px 12px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 600; color: {t.accent_light};"
        )
        root.addWidget(self.calib_label)

        cam_row = QHBoxLayout()
        cam_row.setSpacing(8)
        cam_lbl = QLabel("Primary Camera:")
        cam_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.camera_combo = QComboBox()
        refresh_cam_btn = QPushButton("Refresh")
        refresh_cam_btn.setFixedWidth(78)
        refresh_cam_btn.clicked.connect(self._refresh_cameras)
        cam_row.addWidget(cam_lbl)
        cam_row.addWidget(self.camera_combo, stretch=1)
        cam_row.addWidget(refresh_cam_btn)
        root.addLayout(cam_row)

        backup_row = QHBoxLayout()
        backup_row.setSpacing(8)
        backup_lbl = QLabel("Backup (5s fallback):")
        backup_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.backup_camera_combo = QComboBox()
        backup_row.addWidget(backup_lbl)
        backup_row.addWidget(self.backup_camera_combo, stretch=1)
        root.addLayout(backup_row)

        self._populate_cameras(
            primary_index=config.camera_index,
            backup_index=config.backup_camera_index,
        )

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
        root.addLayout(timing_row)

        self.auto_start_chk = QCheckBox("Hands-free Auto-Start when seated at desk (3s)")
        self.auto_start_chk.setChecked(config.auto_start_when_seated)
        root.addWidget(self.auto_start_chk)

        self.phone_chk = QCheckBox("Detect smartphone in hand (YOLOv8n ONNX)")
        self.phone_chk.setChecked(config.enable_phone_detector)
        root.addWidget(self.phone_chk)

        eye_row = QHBoxLayout()
        self.eye_alarm_chk = QCheckBox("Wake-up sound when eyes stay closed (no pause)")
        self.eye_alarm_chk.setChecked(config.enable_eye_wakeup_alarm)
        eye_lbl = QLabel("After:")
        self.eye_alarm_spin = QSpinBox()
        self.eye_alarm_spin.setRange(5, 300)
        self.eye_alarm_spin.setSuffix(" s")
        self.eye_alarm_spin.setValue(int(config.eye_closed_alarm_seconds))
        eye_row.addWidget(self.eye_alarm_chk)
        eye_row.addStretch()
        eye_row.addWidget(eye_lbl)
        eye_row.addWidget(self.eye_alarm_spin)
        root.addLayout(eye_row)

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
        root.addLayout(vlm_row)

        sec_focus = QLabel("Goals, Pomodoro & Appearance")
        sec_focus.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.accent_light}; background: transparent;")
        self._section_headers.append(sec_focus)
        root.addWidget(sec_focus)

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
        root.addLayout(goals_row)

        self.pomo_chk = QCheckBox("Enable Pomodoro Work / Break Cycle Alerts")
        self.pomo_chk.setChecked(config.pomodoro_enabled)
        root.addWidget(self.pomo_chk)

        snap_row = QHBoxLayout()
        self.snap_chk = QCheckBox("Study Audit Photos")
        self.snap_chk.setChecked(config.enable_study_snapshots)
        self.pause_only_snap_chk = QCheckBox("Pause-only")
        self.pause_only_snap_chk.setChecked(config.pause_only_snapshots)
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
        root.addLayout(snap_row)

        theme_row = QHBoxLayout()
        theme_lbl = QLabel("Theme:")
        theme_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.theme_combo = QComboBox()
        for name in THEMES.keys():
            self.theme_combo.addItem(name)
        self.theme_combo.setCurrentText(config.theme if config.theme in THEMES else "Midnight Glass")
        theme_row.addWidget(theme_lbl)
        theme_row.addWidget(self.theme_combo, stretch=1)
        root.addLayout(theme_row)

        self.minimize_mini_chk = QCheckBox("Minimize main window to Mini Clock instead of taskbar")
        self.minimize_mini_chk.setChecked(config.minimize_to_mini_clock)
        root.addWidget(self.minimize_mini_chk)

        notif_row = QHBoxLayout()
        self.notify_chk = QCheckBox("Enable desktop notifications")
        self.notify_chk.setChecked(config.enable_notifications)
        self.streak_rem_chk = QCheckBox("Daily streak reminder")
        self.streak_rem_chk.setChecked(config.enable_streak_reminder)
        notif_row.addWidget(self.notify_chk)
        notif_row.addWidget(self.streak_rem_chk)
        notif_row.addStretch()
        root.addLayout(notif_row)
        root.addStretch()

        scroll.setWidget(page)
        return scroll

    def _build_blocking_tab(self, config: AppConfig) -> QWidget:
        t = self._theme
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(9)

        sec2 = QLabel("Focus Profiles & Distraction Blocking")
        sec2.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.accent_light}; background: transparent;")
        self._section_headers.append(sec2)
        root.addWidget(sec2)

        prof_row = QHBoxLayout()
        prof_lbl = QLabel("Focus Profile:")
        self.profile_combo = QComboBox()
        for name in (*FOCUS_PROFILES.keys(), "Custom"):
            self.profile_combo.addItem(name)
        self.profile_combo.setCurrentText(config.active_profile)
        self.profile_combo.currentTextChanged.connect(self._on_profile_selected)
        prof_row.addWidget(prof_lbl)
        prof_row.addWidget(self.profile_combo, stretch=1)
        root.addLayout(prof_row)

        self.all_windows_chk = QCheckBox("Pause even if blocked site/app is in a background window")
        self.all_windows_chk.setChecked(config.check_all_visible_windows)
        root.addWidget(self.all_windows_chk)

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
            combo.clear()
            for idx, label in items:
                combo.addItem(label, idx)
            pos = combo.findData(target_idx)
            combo.setCurrentIndex(pos if pos >= 0 else 0)

    def _on_profile_selected(self, name: str) -> None:
        profile = FOCUS_PROFILES.get(name)
        if profile:
            self.proc_edit.setPlainText("\n".join(profile["blocked_processes"]))
            self.kw_edit.setPlainText("\n".join(profile["blocked_window_keywords"]))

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
        self.mode_combo.setCurrentIndex(0)
        self._populate_cameras(primary_index=1, backup_index=0)
        self.away_spin.setValue(8.0)
        self.return_spin.setValue(2.0)
        self.auto_start_chk.setChecked(False)
        self.phone_chk.setChecked(True)
        self.eye_alarm_chk.setChecked(True)
        self.eye_alarm_spin.setValue(20)
        self.all_windows_chk.setChecked(False)
        self.vlm_chk.setChecked(False)
        self.vlm_model_edit.setText("moondream")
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
            camera_index=int(self.camera_combo.currentData() or 0),
            backup_camera_index=int(self.backup_camera_combo.currentData() or 0),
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
            QDialog {{ background-color: {t.win_bg}; color: {t.text_primary}; font-family: 'Segoe UI', sans-serif; }}
            QTabWidget::pane {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 12px; }}
            QTabBar::tab {{
                background-color: {t.btn_bg}; color: {t.text_secondary}; padding: 8px 16px;
                border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 4px; font-weight: 600;
            }}
            QTabBar::tab:selected {{ background-color: {t.btn_hover}; color: {t.accent_light}; }}
            QFrame#glassWell {{ background-color: {t.well_bg}; border: none; border-radius: 10px; }}
            QLabel {{ color: {t.text_primary}; background: transparent; }}
            QCheckBox {{ color: {t.text_primary}; font-size: 12px; font-weight: 600; background: transparent; }}
            QCheckBox::indicator {{
                width: 15px; height: 15px; border-radius: 4px;
                border: 1px solid {t.card_border}; background-color: {t.well_bg};
            }}
            QCheckBox::indicator:checked {{ background-color: {t.accent_dark}; border-color: {t.accent_border}; }}
            QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {{
                background-color: {t.well_bg}; color: {t.text_primary};
                border: 1px solid {t.card_border}; border-radius: 8px; padding: 5px 8px; font-size: 12px;
            }}
            QPushButton {{
                background-color: {t.btn_bg}; color: {t.text_primary};
                border: 1px solid {t.btn_border}; border-radius: 10px; padding: 7px 14px; font-weight: 600; font-size: 12px;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            QPushButton#saveBtn {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t.accent_light}, stop:1 {t.accent_dark});
                color: {t.accent_btn_text}; border: 1px solid {t.accent_border}; font-weight: 700;
            }}
            """
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(12)
        self.view = SettingsView(config, embedded=False, parent=self)
        outer.addWidget(self.view, stretch=1)

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.clicked.connect(self.view._reset_defaults)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save Changes")
        save_btn.setObjectName("saveBtn")
        save_btn.clicked.connect(self.accept)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        outer.addLayout(btn_row)

    def update_calibration(self, yaw: object, pitch: object, ear: object) -> None:
        self.view.update_calibration(yaw, pitch, ear)

    def build_config(self) -> AppConfig:
        return self.view.build_config()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        enable_windows_acrylic(int(self.winId()), is_dark=get_theme(self._base_config.theme).is_dark)
