"""Compact always-on-top frameless floating study clock (Stitch Fluent Focus Kinetic)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent, QShowEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from faceclock.core.controller import UIStateSnapshot, format_duration
from faceclock.core.state_machine import StudyState
from faceclock.ui.glass_theme import enable_windows_acrylic, get_theme


def _format_short_hm(seconds: float) -> str:
    total_mins = max(0, int(seconds // 60))
    hours, mins = divmod(total_mins, 60)
    return f"{hours}h {mins:02d}m"


class MiniClockWindow(QWidget):
    """Draggable 268x114 always-on-top companion HUD matching the Stitch design."""

    expand_requested = Signal()
    pause_resume_requested = Signal()
    stop_requested = Signal()
    time_stop_requested = Signal()

    def __init__(self, always_on_top: bool = True, theme_name: str = "Midnight Glass") -> None:
        super().__init__()
        self.setWindowTitle("FaceClock Mini")
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(288, 116)
        self._drag_pos: QPoint | None = None
        self._theme = get_theme(theme_name)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame()
        self.card.setObjectName("miniCard")
        self._apply_card_style(self._theme.card_border)
        outer.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.status_label = QLabel("● Idle")
        self.status_label.setStyleSheet("font-size: 11px; font-weight: 700; color: #8c909f;")

        self.expand_btn = QPushButton("↗ Main")
        self.expand_btn.setToolTip("Return to Main Window")
        self.expand_btn.setStyleSheet("padding: 2px 7px; font-size: 10px;")
        self.expand_btn.clicked.connect(self.expand_requested.emit)

        top_row.addWidget(self.status_label)
        top_row.addStretch()
        top_row.addWidget(self.expand_btn)
        layout.addLayout(top_row)

        mid_row = QHBoxLayout()
        self.time_label = QLabel("00:00:00")
        self.time_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 25px; font-weight: 700; color: {self._theme.text_primary};"
        )

        today_col = QVBoxLayout()
        today_col.setSpacing(0)
        self.today_val = QLabel("0h 00m")
        self.today_val.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.today_val.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {self._theme.text_primary};")
        self.today_cap = QLabel("TODAY")
        self.today_cap.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.today_cap.setStyleSheet(f"font-size: 9px; font-weight: 700; color: {self._theme.text_secondary};")
        today_col.addWidget(self.today_val)
        today_col.addWidget(self.today_cap)

        mid_row.addWidget(self.time_label)
        mid_row.addStretch()
        mid_row.addLayout(today_col)
        layout.addLayout(mid_row)

        bot_row = QHBoxLayout()
        bot_row.setSpacing(5)
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self.pause_resume_requested.emit)
        self.lap_btn = QPushButton("+ Stop")
        self.lap_btn.setToolTip("Mark a Time Stop checkpoint")
        self.lap_btn.clicked.connect(self.time_stop_requested.emit)
        self.end_btn = QPushButton("End")
        self.end_btn.clicked.connect(self.stop_requested.emit)
        self.hint_label = QLabel("Standby")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.hint_label.setStyleSheet(f"font-size: 10px; font-weight: 600; color: {self._theme.text_secondary};")

        bot_row.addWidget(self.pause_btn)
        bot_row.addWidget(self.lap_btn)
        bot_row.addWidget(self.end_btn)
        bot_row.addStretch()
        bot_row.addWidget(self.hint_label)
        layout.addLayout(bot_row)

    def _apply_card_style(self, border_color: str) -> None:
        t = self._theme
        disabled_fg = "rgba(148, 163, 184, 0.72)" if t.is_dark else "rgba(71, 85, 105, 0.72)"
        self.card.setStyleSheet(
            f"""
            QFrame#miniCard {{
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 {t.card_top},
                    stop:1 {t.card_bot}
                );
                border: 1px solid {border_color};
                border-radius: 14px;
            }}
            QLabel {{
                background: transparent;
                border: none;
                color: {t.text_primary};
                font-family: 'Segoe UI', sans-serif;
            }}
            QPushButton {{
                background-color: {t.btn_bg};
                color: {t.text_primary};
                border: 1px solid {t.btn_border};
                border-radius: 7px;
                padding: 3px 9px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            QPushButton:disabled {{ color: {disabled_fg}; background-color: {t.well_bg}; border-color: {t.well_border}; }}
            """
        )
        if hasattr(self, "time_label"):
            self.time_label.setStyleSheet(
                "font-family: 'JetBrains Mono', 'Consolas', monospace;"
                f"font-size: 25px; font-weight: 700; color: {t.text_primary};"
            )
            self.today_val.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.text_primary};")
            self.today_cap.setStyleSheet(f"font-size: 9px; font-weight: 700; color: {t.text_secondary};")

    def set_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        self._apply_card_style(self._theme.card_border)
        if self.isVisible():
            enable_windows_acrylic(int(self.winId()), is_dark=self._theme.is_dark)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        enable_windows_acrylic(int(self.winId()), is_dark=self._theme.is_dark)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self._drag_pos
            screen = self.screen().availableGeometry()
            clamped_x = max(screen.left(), min(new_pos.x(), screen.right() - self.width()))
            clamped_y = max(screen.top(), min(new_pos.y(), screen.bottom() - self.height()))
            self.move(clamped_x, clamped_y)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def update_snapshot(self, snap: UIStateSnapshot) -> None:
        self.time_label.setText(format_duration(snap.active_seconds))
        self.today_val.setText(_format_short_hm(snap.today_total_seconds))

        status_map = {
            StudyState.IDLE: ("● Idle", "#94A3B8", "Standby", "rgba(255, 255, 255, 0.16)"),
            StudyState.STUDYING: ("● Studying", "#34D399", "Active", "rgba(52, 211, 153, 0.55)"),
            StudyState.PAUSED_AWAY: ("● Away", "#FBBF24", "Auto-paused", "rgba(251, 191, 36, 0.55)"),
            StudyState.PAUSED_BLOCKED_APP: ("● Blocked", "#FDA4AF", "Distraction", "rgba(253, 164, 175, 0.65)"),
            StudyState.PAUSED_MANUAL: ("● Paused", "#C4B5FD", "Manual halt", "rgba(196, 181, 253, 0.55)"),
        }
        text, color, hint, border_color = status_map[snap.state]
        if snap.state == StudyState.IDLE:
            border_color = self._theme.card_border
        self._apply_card_style(border_color)
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {color};")
        stops_cnt = len(snap.time_stops)
        hint_txt = f"{hint} • {stops_cnt}s" if stops_cnt > 0 and snap.state != StudyState.IDLE else hint
        self.hint_label.setText(hint_txt)
        self.hint_label.setStyleSheet(f"font-size: 10px; font-weight: 600; color: {color};")

        is_idle = snap.state == StudyState.IDLE
        self.end_btn.setEnabled(not is_idle)
        self.lap_btn.setEnabled(not is_idle)
        if is_idle:
            self.pause_btn.setText("Start")
            self.pause_btn.setEnabled(True)
        elif snap.state == StudyState.PAUSED_MANUAL:
            self.pause_btn.setText("Resume")
            self.pause_btn.setEnabled(True)
        else:
            self.pause_btn.setText("Pause")
            self.pause_btn.setEnabled(True)
