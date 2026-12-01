"""Main PySide6 window for FaceClock."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from faceclock.core.controller import StudyController, UIStateSnapshot, format_duration
from faceclock.core.state_machine import StudyState
from faceclock.storage.database import StudySessionRecord
from faceclock.ui.mini_window import MiniClockWindow
from faceclock.ui.settings_dialog import SettingsDialog


class MainWindow(QMainWindow):
    """Primary desktop window for FaceClock."""

    def __init__(self, controller: StudyController) -> None:
        super().__init__()
        self.controller = controller
        self.mini_window = MiniClockWindow(always_on_top=controller.config.always_on_top_mini)

        self.setWindowTitle("FaceClock — AI Study Timer")
        self.resize(520, 640)
        self._apply_theme()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header & Today total
        header_row = QHBoxLayout()
        title = QLabel("FaceClock")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #F9FAFB;")
        self.today_label = QLabel("Today: 00:00:00")
        self.today_label.setStyleSheet("font-size: 13px; color: #9CA3AF;")
        header_row.addWidget(title)
        header_row.addStretch()
        header_row.addWidget(self.today_label)
        root.addLayout(header_row)

        # Status badge
        self.status_badge = QLabel("IDLE — Ready to study")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_badge.setStyleSheet(
            "background-color: #1F2937; color: #D1D5DB; border-radius: 14px;"
            "padding: 6px 14px; font-weight: 600; font-size: 13px;"
        )
        root.addWidget(self.status_badge)

        # Large Study Clock
        self.clock_label = QLabel("00:00:00")
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock_label.setStyleSheet(
            "font-size: 56px; font-weight: 800; letter-spacing: 2px; color: #F9FAFB;"
        )
        root.addWidget(self.clock_label)

        # Breakdown + AI Vision status
        self.breakdown_label = QLabel("Away: 00:00:00  |  Blocked: 00:00:00  |  Manual: 00:00:00")
        self.breakdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.breakdown_label.setStyleSheet("font-size: 12px; color: #9CA3AF;")
        root.addWidget(self.breakdown_label)

        self.ai_label = QLabel("AI Vision: Camera idle (100% local, no frames saved)")
        self.ai_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ai_label.setStyleSheet("font-size: 12px; color: #60A5FA;")
        root.addWidget(self.ai_label)

        # Optional Camera Preview
        self.preview_label = QLabel("Camera preview hidden")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setFixedHeight(170)
        self.preview_label.setStyleSheet(
            "background-color: #0B1120; border: 1px solid #1F2937; border-radius: 10px; color: #6B7280;"
        )
        self.preview_label.setVisible(controller.config.show_camera_preview)
        root.addWidget(self.preview_label)

        # Primary Controls
        ctrl_row = QHBoxLayout()
        self.start_btn = QPushButton("Start Studying")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self.controller.start_session)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._on_pause_resume)

        self.stop_btn = QPushButton("Stop & Save")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.controller.stop_and_save)

        ctrl_row.addWidget(self.start_btn)
        ctrl_row.addWidget(self.pause_btn)
        ctrl_row.addWidget(self.stop_btn)
        root.addLayout(ctrl_row)

        # Secondary Toolbar
        tool_row = QHBoxLayout()
        self.preview_chk = QCheckBox("Show Camera Preview")
        self.preview_chk.setChecked(controller.config.show_camera_preview)
        self.preview_chk.toggled.connect(self._on_preview_toggled)

        self.mini_btn = QPushButton("Mini Clock")
        self.mini_btn.clicked.connect(self._switch_to_mini)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.clicked.connect(self._open_settings)

        tool_row.addWidget(self.preview_chk)
        tool_row.addStretch()
        tool_row.addWidget(self.mini_btn)
        tool_row.addWidget(self.settings_btn)
        root.addLayout(tool_row)

        # Recent Sessions
        hist_title = QLabel("Recent Study Sessions")
        hist_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #D1D5DB;")
        root.addWidget(hist_title)

        self.sessions_list = QListWidget()
        self.sessions_list.setStyleSheet(
            "background-color: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 6px;"
        )
        root.addWidget(self.sessions_list, stretch=1)

        # Connect signals
        self.controller.snapshot_changed.connect(self._on_snapshot)
        self.controller.preview_frame_ready.connect(self._on_preview_frame)
        self.controller.sessions_changed.connect(self._on_sessions_changed)
        self.mini_window.expand_requested.connect(self._switch_to_main)
        self.mini_window.pause_resume_requested.connect(self._on_pause_resume)

        self._on_sessions_changed(self.controller.get_recent_sessions())
        self.controller._emit_snapshot()

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #111827;
                color: #F9FAFB;
                font-family: 'Segoe UI', sans-serif;
            }
            QPushButton {
                background-color: #1F2937;
                color: #F9FAFB;
                border: 1px solid #374151;
                border-radius: 8px;
                padding: 8px 14px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #374151; }
            QPushButton:disabled { color: #6B7280; background-color: #161E2E; }
            QPushButton#primaryBtn {
                background-color: #10B981;
                color: #06281E;
                border: none;
            }
            QPushButton#primaryBtn:hover { background-color: #34D399; }
            QPushButton#primaryBtn:disabled { background-color: #1F2937; color: #6B7280; }
            """
        )

    def _on_pause_resume(self) -> None:
        if self.controller.machine.state == StudyState.PAUSED_MANUAL:
            self.controller.resume_manual()
        else:
            self.controller.pause_manual()

    def _on_preview_toggled(self, checked: bool) -> None:
        self.preview_label.setVisible(checked)
        self.controller.set_show_preview(checked)

    def _switch_to_mini(self) -> None:
        self.hide()
        self.mini_window.show()

    def _switch_to_main(self) -> None:
        self.mini_window.hide()
        self.show()
        self.raise_()

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.controller.config, self)
        if dlg.exec():
            self.controller.apply_config(dlg.build_config())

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
        if not records:
            self.sessions_list.addItem("No saved sessions yet. Click Start Studying!")
            return
        for rec in records:
            start_short = rec.started_at.replace("T", " ")
            study_str = format_duration(rec.active_study_seconds)
            away_str = format_duration(rec.paused_away_seconds)
            blk_str = format_duration(rec.paused_blocked_seconds)
            self.sessions_list.addItem(
                f"{start_short}  —  Studied {study_str}  (Away {away_str}, Blocked {blk_str})"
            )

    def _on_snapshot(self, snap: UIStateSnapshot) -> None:
        self.clock_label.setText(format_duration(snap.active_seconds))
        self.today_label.setText(f"Today: {format_duration(snap.today_total_seconds)}")
        self.breakdown_label.setText(
            f"Away: {format_duration(snap.away_seconds)}  |  "
            f"Blocked: {format_duration(snap.blocked_seconds)}  |  "
            f"Manual: {format_duration(snap.manual_seconds)}"
        )
        self.ai_label.setText(f"AI Vision: {snap.ai_status}")

        badge_styles = {
            StudyState.IDLE: ("IDLE — Ready to study", "#1F2937", "#D1D5DB"),
            StudyState.STUDYING: ("STUDYING — Timer active", "#064E3B", "#34D399"),
            StudyState.PAUSED_AWAY: ("PAUSED — Left desk / not attentive", "#78350F", "#FBBF24"),
            StudyState.PAUSED_BLOCKED_APP: (
                f"PAUSED — Blocked ({snap.blocked_reason or 'Distraction'})",
                "#7F1D1D",
                "#FCA5A5",
            ),
            StudyState.PAUSED_MANUAL: ("PAUSED — Manual pause", "#1E3A8A", "#93C5FD"),
        }
        text, bg, fg = badge_styles[snap.state]
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 14px;"
            "padding: 6px 14px; font-weight: 600; font-size: 13px;"
        )

        is_idle = snap.state == StudyState.IDLE
        self.start_btn.setEnabled(is_idle)
        self.stop_btn.setEnabled(not is_idle)
        self.pause_btn.setEnabled(not is_idle)
        self.pause_btn.setText("Resume" if snap.state == StudyState.PAUSED_MANUAL else "Pause")

        self.mini_window.update_snapshot(snap)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.mini_window.close()
        self.controller.shutdown()
        super().closeEvent(event)
