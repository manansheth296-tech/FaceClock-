"""Settings dialog for FaceClock AI detection and distraction blocklists."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
)

from faceclock.config import AppConfig


class SettingsDialog(QDialog):
    """Modal dialog to edit AI model mode, grace periods, and blocked apps/sites."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("FaceClock Settings")
        self.resize(480, 560)
        self._base_config = config

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("AI Attention + Presence (MediaPipe Face Landmarker)", "landmarker")
        self.mode_combo.addItem("Presence Only (OpenCV Face Detection)", "presence_only")
        idx = max(0, self.mode_combo.findData(config.detection_mode))
        self.mode_combo.setCurrentIndex(idx)

        self.camera_spin = QSpinBox()
        self.camera_spin.setRange(0, 10)
        self.camera_spin.setValue(config.camera_index)

        self.away_spin = QDoubleSpinBox()
        self.away_spin.setRange(1.0, 120.0)
        self.away_spin.setSuffix(" s")
        self.away_spin.setValue(config.away_grace_seconds)

        self.return_spin = QDoubleSpinBox()
        self.return_spin.setRange(0.5, 30.0)
        self.return_spin.setSuffix(" s")
        self.return_spin.setValue(config.return_confirm_seconds)

        self.all_windows_chk = QCheckBox("Pause even if blocked site/app is in a background window")
        self.all_windows_chk.setChecked(config.check_all_visible_windows)

        form.addRow("Detection Model:", self.mode_combo)
        form.addRow("Camera Index:", self.camera_spin)
        form.addRow("Away Grace Period:", self.away_spin)
        form.addRow("Return Confirm Time:", self.return_spin)
        form.addRow("", self.all_windows_chk)
        layout.addLayout(form)

        layout.addWidget(QLabel("Blocked Processes (one .exe per line, pauses whenever running):"))
        self.proc_edit = QPlainTextEdit("\n".join(config.blocked_processes))
        self.proc_edit.setFixedHeight(130)
        layout.addWidget(self.proc_edit)

        layout.addWidget(
            QLabel("Blocked Sites / Window Title Keywords (one per line, e.g. youtube, instagram):")
        )
        self.kw_edit = QPlainTextEdit("\n".join(config.blocked_window_keywords))
        self.kw_edit.setFixedHeight(130)
        layout.addWidget(self.kw_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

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
            check_all_visible_windows=self.all_windows_chk.isChecked(),
            blocked_processes=processes,
            blocked_window_keywords=keywords,
        )
