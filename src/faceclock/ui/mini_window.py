"""Compact always-on-top floating study clock."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from faceclock.core.controller import UIStateSnapshot, format_duration
from faceclock.core.state_machine import StudyState


class MiniClockWindow(QWidget):
    """Small floating widget showing the active timer and status."""

    expand_requested = Signal()
    pause_resume_requested = Signal()

    def __init__(self, always_on_top: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("FaceClock Mini")
        flags = Qt.WindowType.Window | Qt.WindowType.WindowCloseButtonHint
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setFixedSize(250, 105)
        self.setStyleSheet(
            """
            QWidget {
                background-color: #111827;
                color: #F9FAFB;
                font-family: 'Segoe UI', sans-serif;
            }
            QPushButton {
                background-color: #1F2937;
                color: #F9FAFB;
                border: 1px solid #374151;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
            }
            QPushButton:hover { background-color: #374151; }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.status_label = QLabel("● Idle")
        self.status_label.setStyleSheet("font-size: 11px; color: #9CA3AF;")
        self.time_label = QLabel("00:00:00")
        self.time_label.setStyleSheet("font-size: 24px; font-weight: 700;")
        top_row.addWidget(self.time_label)
        top_row.addStretch()
        top_row.addWidget(self.status_label)

        btn_row = QHBoxLayout()
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self.pause_resume_requested.emit)
        self.expand_btn = QPushButton("Main Window")
        self.expand_btn.clicked.connect(self.expand_requested.emit)
        btn_row.addWidget(self.pause_btn)
        btn_row.addWidget(self.expand_btn)

        layout.addLayout(top_row)
        layout.addLayout(btn_row)

    def update_snapshot(self, snap: UIStateSnapshot) -> None:
        self.time_label.setText(format_duration(snap.active_seconds))
        status_map = {
            StudyState.IDLE: ("● Idle", "#9CA3AF"),
            StudyState.STUDYING: ("● Studying", "#10B981"),
            StudyState.PAUSED_AWAY: ("● Away", "#F59E0B"),
            StudyState.PAUSED_BLOCKED_APP: ("● Blocked", "#EF4444"),
            StudyState.PAUSED_MANUAL: ("● Paused", "#60A5FA"),
        }
        text, color = status_map[snap.state]
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {color};")

        if snap.state == StudyState.PAUSED_MANUAL:
            self.pause_btn.setText("Resume")
            self.pause_btn.setEnabled(True)
        elif snap.state == StudyState.IDLE:
            self.pause_btn.setText("Pause")
            self.pause_btn.setEnabled(False)
        else:
            self.pause_btn.setText("Pause")
            self.pause_btn.setEnabled(True)
