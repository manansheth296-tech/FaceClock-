"""Settings dialog matching the Stitch Fluent Focus Kinetic modal design."""

from __future__ import annotations

from dataclasses import replace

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
    QVBoxLayout,
    QWidget,
)

from faceclock.config import (
    DEFAULT_BLOCKED_PROCESSES,
    DEFAULT_BLOCKED_WINDOW_KEYWORDS,
    FOCUS_PROFILES,
    AppConfig,
)


class SettingsDialog(QDialog):
    """Modal dialog for AI models, calibration, Pomodoro, snapshots, and blocklists."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("FaceClock Settings")
        self.resize(520, 680)
        self._base_config = config
        self.setStyleSheet(
            """
            QDialog {
                background-color: #111317;
                color: #e2e2e8;
                font-family: 'Segoe UI', sans-serif;
            }
            QFrame#panel {
                background-color: #1a1c20;
                border: 1px solid #282a2e;
                border-radius: 10px;
            }
            QLabel#sectionHdr {
                color: #adc6ff;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.6px;
            }
            QLabel#muted { color: #8c909f; font-size: 11px; }
            QCheckBox { color: #c2c6d6; font-size: 12px; font-weight: 600; }
            QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {
                background-color: #0c0e12;
                color: #e2e2e8;
                border: 1px solid #282a2e;
                border-radius: 8px;
                padding: 5px 8px;
                font-size: 12px;
            }
            QPushButton {
                background-color: #1e2024;
                color: #e2e2e8;
                border: 1px solid #333539;
                border-radius: 8px;
                padding: 7px 14px;
                font-weight: 600;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #282a2e; }
            QPushButton#saveBtn {
                background-color: #00a572;
                color: #002113;
                border: none;
                font-weight: 700;
            }
            QPushButton#saveBtn:hover { background-color: #4edea3; }
            """
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(4, 4, 8, 4)
        root.setSpacing(11)

        title = QLabel("Settings & Detection Preferences")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #e2e2e8;")
        sub = QLabel("Configure AI vision, calibration, Pomodoro, photo audit, and blocklists")
        sub.setObjectName("muted")
        root.addWidget(title)
        root.addWidget(sub)

        # AI Vision Section
        sec1 = QLabel("01. AI VISION & CALIBRATION")
        sec1.setObjectName("sectionHdr")
        root.addWidget(sec1)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("AI Attention + Presence (MediaPipe + YuNet)", "landmarker")
        self.mode_combo.addItem("Presence Only (YuNet / OpenCV)", "presence_only")
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(config.detection_mode)))
        root.addWidget(self.mode_combo)

        self.calib_label = QLabel("Live Calibration: Start camera to inspect Yaw / Pitch / Eye")
        self.calib_label.setStyleSheet(
            "background-color: #1a1c20; border: 1px solid #282a2e; border-radius: 8px;"
            "padding: 7px 10px; font-family: 'JetBrains Mono', 'Consolas', monospace;"
            "font-size: 11px; color: #4edea3;"
        )
        root.addWidget(self.calib_label)

        timing_row = QHBoxLayout()
        timing_row.setSpacing(8)
        cam_card, self.camera_spin = self._make_spin_card("Camera Index", is_float=False)
        self.camera_spin.setRange(0, 10)
        self.camera_spin.setValue(config.camera_index)

        away_card, self.away_spin = self._make_spin_card("Away Grace", is_float=True)
        self.away_spin.setRange(1.0, 120.0)
        self.away_spin.setSuffix(" s")
        self.away_spin.setValue(config.away_grace_seconds)

        ret_card, self.return_spin = self._make_spin_card("Return Confirm", is_float=True)
        self.return_spin.setRange(0.5, 30.0)
        self.return_spin.setSuffix(" s")
        self.return_spin.setValue(config.return_confirm_seconds)

        timing_row.addWidget(cam_card)
        timing_row.addWidget(away_card)
        timing_row.addWidget(ret_card)
        root.addLayout(timing_row)

        self.auto_start_chk = QCheckBox("Hands-free Auto-Start when seated at desk (3s)")
        self.auto_start_chk.setChecked(config.auto_start_when_seated)
        root.addWidget(self.auto_start_chk)

        vlm_row = QHBoxLayout()
        self.vlm_chk = QCheckBox("Enable GPU VLM Smart Check (Ollama)")
        self.vlm_chk.setChecked(config.enable_vlm_check)
        self.vlm_model_edit = QLineEdit(config.vlm_model)
        self.vlm_model_edit.setFixedWidth(130)
        vlm_row.addWidget(self.vlm_chk)
        vlm_row.addStretch()
        vlm_row.addWidget(QLabel("Model:"))
        vlm_row.addWidget(self.vlm_model_edit)
        root.addLayout(vlm_row)

        # Study Goals, Pomodoro & Photo Audit
        sec_focus = QLabel("02. GOALS, POMODORO & STUDY PHOTO AUDIT")
        sec_focus.setObjectName("sectionHdr")
        root.addWidget(sec_focus)

        goal_pomo_row = QHBoxLayout()
        goal_pomo_row.setSpacing(8)
        goal_card, self.goal_spin = self._make_spin_card("Daily Goal", is_float=False)
        self.goal_spin.setRange(10, 720)
        self.goal_spin.setSuffix(" min")
        self.goal_spin.setValue(config.daily_goal_minutes)

        work_card, self.pomo_work_spin = self._make_spin_card("Pomodoro Work", is_float=False)
        self.pomo_work_spin.setRange(5, 180)
        self.pomo_work_spin.setSuffix(" min")
        self.pomo_work_spin.setValue(config.pomodoro_work_minutes)

        brk_card, self.pomo_break_spin = self._make_spin_card("Break", is_float=False)
        self.pomo_break_spin.setRange(1, 60)
        self.pomo_break_spin.setSuffix(" min")
        self.pomo_break_spin.setValue(config.pomodoro_break_minutes)

        goal_pomo_row.addWidget(goal_card)
        goal_pomo_row.addWidget(work_card)
        goal_pomo_row.addWidget(brk_card)
        root.addLayout(goal_pomo_row)

        self.pomo_chk = QCheckBox("Enable Pomodoro Work / Break Cycle Alerts")
        self.pomo_chk.setChecked(config.pomodoro_enabled)
        root.addWidget(self.pomo_chk)

        snap_row = QHBoxLayout()
        self.snap_chk = QCheckBox("Capture periodic Study Audit Photos locally")
        self.snap_chk.setChecked(config.enable_study_snapshots)
        self.snap_interval_spin = QSpinBox()
        self.snap_interval_spin.setRange(10, 600)
        self.snap_interval_spin.setSuffix(" s")
        self.snap_interval_spin.setValue(int(config.snapshot_interval_seconds))
        snap_row.addWidget(self.snap_chk)
        snap_row.addStretch()
        snap_row.addWidget(QLabel("Every:"))
        snap_row.addWidget(self.snap_interval_spin)
        root.addLayout(snap_row)

        # Distraction Blocking Section
        sec2 = QLabel("03. FOCUS PROFILES & DISTRACTION BLOCKING")
        sec2.setObjectName("sectionHdr")
        root.addWidget(sec2)

        prof_row = QHBoxLayout()
        prof_row.addWidget(QLabel("Focus Profile:"))
        self.profile_combo = QComboBox()
        for name in (*FOCUS_PROFILES.keys(), "Custom"):
            self.profile_combo.addItem(name)
        self.profile_combo.setCurrentText(config.active_profile)
        self.profile_combo.currentTextChanged.connect(self._on_profile_selected)
        prof_row.addWidget(self.profile_combo, stretch=1)
        root.addLayout(prof_row)

        self.all_windows_chk = QCheckBox("Pause even if blocked site/app is in a background window")
        self.all_windows_chk.setChecked(config.check_all_visible_windows)
        root.addWidget(self.all_windows_chk)

        lists_row = QHBoxLayout()
        lists_row.setSpacing(10)

        proc_col = QVBoxLayout()
        proc_lbl = QLabel(f"Blocked Executables ({len(config.blocked_processes)})")
        proc_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #c2c6d6;")
        self.proc_edit = QPlainTextEdit("\n".join(config.blocked_processes))
        self.proc_edit.setFixedHeight(110)
        proc_col.addWidget(proc_lbl)
        proc_col.addWidget(self.proc_edit)

        kw_col = QVBoxLayout()
        kw_lbl = QLabel(f"Blocked Sites / Keywords ({len(config.blocked_window_keywords)})")
        kw_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #c2c6d6;")
        self.kw_edit = QPlainTextEdit("\n".join(config.blocked_window_keywords))
        self.kw_edit.setFixedHeight(110)
        kw_col.addWidget(kw_lbl)
        kw_col.addWidget(self.kw_edit)

        lists_row.addLayout(proc_col)
        lists_row.addLayout(kw_col)
        root.addLayout(lists_row)

        scroll.setWidget(body)
        outer.addWidget(scroll)

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.clicked.connect(self._reset_defaults)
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
        if yaw is None or pitch is None:
            self.calib_label.setText("Live Calibration: No face detected in frame")
            return
        ear_txt = f"{ear:.2f}" if isinstance(ear, float) else "--"
        self.calib_label.setText(
            f"Live Calibration: Yaw {yaw:+.1f}°  |  Pitch {pitch:+.1f}°  |  Eye {ear_txt}"
        )

    def _on_profile_selected(self, name: str) -> None:
        profile = FOCUS_PROFILES.get(name)
        if profile:
            self.proc_edit.setPlainText("\n".join(profile["blocked_processes"]))
            self.kw_edit.setPlainText("\n".join(profile["blocked_window_keywords"]))

    def _make_spin_card(self, title: str, is_float: bool) -> tuple[QFrame, QSpinBox | QDoubleSpinBox]:
        card = QFrame()
        card.setObjectName("panel")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #c2c6d6; border: none;")
        spin = QDoubleSpinBox() if is_float else QSpinBox()
        lay.addWidget(lbl)
        lay.addWidget(spin)
        return card, spin

    def _reset_defaults(self) -> None:
        self.mode_combo.setCurrentIndex(0)
        self.camera_spin.setValue(0)
        self.away_spin.setValue(8.0)
        self.return_spin.setValue(2.0)
        self.auto_start_chk.setChecked(False)
        self.all_windows_chk.setChecked(False)
        self.vlm_chk.setChecked(False)
        self.vlm_model_edit.setText("moondream")
        self.goal_spin.setValue(120)
        self.pomo_chk.setChecked(False)
        self.pomo_work_spin.setValue(50)
        self.pomo_break_spin.setValue(10)
        self.snap_chk.setChecked(True)
        self.snap_interval_spin.setValue(120)
        self.profile_combo.setCurrentText("Deep Study")
        self.proc_edit.setPlainText("\n".join(DEFAULT_BLOCKED_PROCESSES))
        self.kw_edit.setPlainText("\n".join(DEFAULT_BLOCKED_WINDOW_KEYWORDS))

    def build_config(self) -> AppConfig:
        """Return an updated AppConfig from the dialog fields."""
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
        return replace(
            self._base_config,
            detection_mode=str(self.mode_combo.currentData()),
            camera_index=self.camera_spin.value(),
            away_grace_seconds=self.away_spin.value(),
            return_confirm_seconds=self.return_spin.value(),
            auto_start_when_seated=self.auto_start_chk.isChecked(),
            check_all_visible_windows=self.all_windows_chk.isChecked(),
            enable_vlm_check=self.vlm_chk.isChecked(),
            vlm_model=self.vlm_model_edit.text().strip() or "moondream",
            daily_goal_minutes=self.goal_spin.value(),
            pomodoro_enabled=self.pomo_chk.isChecked(),
            pomodoro_work_minutes=self.pomo_work_spin.value(),
            pomodoro_break_minutes=self.pomo_break_spin.value(),
            enable_study_snapshots=self.snap_chk.isChecked(),
            snapshot_interval_seconds=float(self.snap_interval_spin.value()),
            active_profile=self.profile_combo.currentText(),
            blocked_processes=processes,
            blocked_window_keywords=keywords,
        )
