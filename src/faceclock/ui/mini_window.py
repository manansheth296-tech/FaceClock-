"""Compact always-on-top floating Focus Studio HUD."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QShowEvent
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
    """Draggable always-on-top floating study pill."""

    expand_requested = Signal()
    pause_resume_requested = Signal()
    stop_requested = Signal()
    time_stop_requested = Signal()
    add_time_back_requested = Signal()
    allow_session_requested = Signal()

    def __init__(self, always_on_top: bool = True, theme_name: str = "Midnight Glass") -> None:
        super().__init__()
        self.setWindowTitle("FaceClock Mini")
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(300, 108)
        self._drag_pos: QPoint | None = None
        self._theme = get_theme(theme_name)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame()
        self.card.setObjectName("miniCard")
        outer.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        # Top status + Studio expand button
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.status_label = QLabel("● Idle")
        self.status_label.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {self._theme.text_secondary};"
        )
        self.today_pill = QLabel("Today 0h 00m")
        self.today_pill.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {self._theme.text_secondary};"
        )
        self.expand_btn = QPushButton("↗ Studio")
        self.expand_btn.setFixedHeight(22)
        self.expand_btn.clicked.connect(self.expand_requested.emit)
        top_row.addWidget(self.status_label)
        top_row.addStretch()
        top_row.addWidget(self.today_pill)
        top_row.addWidget(self.expand_btn)
        layout.addLayout(top_row)

        # Middle: Hero timer + hint
        mid_row = QHBoxLayout()
        self.time_label = QLabel("00:00:00")
        self.time_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 26px; font-weight: 700; color: {self._theme.text_primary};"
        )
        self.hint_label = QLabel("Standby")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.hint_label.setStyleSheet(
            f"font-size: 10px; font-weight: 600; color: {self._theme.text_secondary};"
        )
        mid_row.addWidget(self.time_label)
        mid_row.addStretch()
        mid_row.addWidget(self.hint_label)
        layout.addLayout(mid_row)

        # Bottom controls
        bot_row = QHBoxLayout()
        bot_row.setSpacing(6)
        self.pause_btn = QPushButton("Start")
        self.pause_btn.setObjectName("miniPrimaryBtn")
        self.pause_btn.clicked.connect(self.pause_resume_requested.emit)
        self.lap_btn = QPushButton("+ Check")
        self.lap_btn.setToolTip("Mark a study checkpoint")
        self.lap_btn.clicked.connect(self.time_stop_requested.emit)
        self.add_back_btn = QPushButton("+Time")
        self.add_back_btn.setToolTip("Add false-pause time back")
        self.add_back_btn.setVisible(False)
        self.add_back_btn.clicked.connect(self.add_time_back_requested.emit)
        self.allow_btn = QPushButton("Allow")
        self.allow_btn.setToolTip("Allow this window for this session")
        self.allow_btn.setVisible(False)
        self.allow_btn.clicked.connect(self.allow_session_requested.emit)
        self.end_btn = QPushButton("End")
        self.end_btn.clicked.connect(self.stop_requested.emit)

        bot_row.addWidget(self.pause_btn, stretch=1)
        bot_row.addWidget(self.add_back_btn)
        bot_row.addWidget(self.allow_btn)
        bot_row.addWidget(self.lap_btn)
        bot_row.addWidget(self.end_btn)
        layout.addLayout(bot_row)

        self._apply_card_style(self._theme.card_border)

    def _apply_card_style(self, border_color: str) -> None:
        t = self._theme
        disabled_fg = "rgba(148, 163, 184, 0.65)" if t.is_dark else "rgba(71, 85, 105, 0.65)"
        self.card.setStyleSheet(
            f"""
            QFrame#miniCard {{
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 {t.card_top},
                    stop:1 {t.card_bot}
                );
                border: 1px solid {border_color};
                border-radius: 16px;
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
                border-radius: 8px;
                padding: 3px 9px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            QPushButton:disabled {{
                color: {disabled_fg};
                background-color: {t.well_bg};
                border-color: {t.well_border};
            }}
            QPushButton#miniPrimaryBtn {{
                background-color: {t.accent_tint_bg};
                color: {t.accent_light};
                border: 1px solid {t.accent_tint_border};
                font-weight: 700;
            }}
            QPushButton#miniPrimaryBtn:hover {{
                background-color: {t.accent_dark};
                color: {t.accent_btn_text};
            }}
            """
        )
        self.time_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 26px; font-weight: 700; color: {t.text_primary};"
        )
        self.today_pill.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {t.text_secondary};"
        )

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
            primary = QGuiApplication.primaryScreen()
            bounds = primary.virtualGeometry() if primary is not None else self.screen().availableGeometry()
            target_screen = QGuiApplication.screenAt(event.globalPosition().toPoint())
            if target_screen is not None:
                avail = target_screen.availableGeometry()
                clamped_x = max(bounds.left(), min(new_pos.x(), bounds.right() - self.width()))
                clamped_y = max(avail.top(), min(new_pos.y(), avail.bottom() - self.height()))
            else:
                clamped_x = max(bounds.left(), min(new_pos.x(), bounds.right() - self.width()))
                clamped_y = max(bounds.top(), min(new_pos.y(), bounds.bottom() - self.height()))
            self.move(clamped_x, clamped_y)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def update_snapshot(self, snap: UIStateSnapshot) -> None:
        self.time_label.setText(format_duration(snap.active_seconds))
        self.today_pill.setText(f"Today {_format_short_hm(snap.today_total_seconds)}")

        away_hint = snap.pause_reason or "Auto-paused"
        blk_hint = snap.blocked_reason or "Distraction"
        status_map = {
            StudyState.IDLE: ("● Idle", self._theme.text_secondary, "Standby", self._theme.card_border),
            StudyState.STUDYING: ("● Focused", "#34D399" if self._theme.is_dark else "#059669", "Active", "rgba(52, 211, 153, 0.55)"),
            StudyState.PAUSED_AWAY: ("● Away", "#FBBF24" if self._theme.is_dark else "#D97706", away_hint, "rgba(251, 191, 36, 0.55)"),
            StudyState.PAUSED_BLOCKED_APP: ("● Blocked", "#FDA4AF" if self._theme.is_dark else "#E11D48", blk_hint, "rgba(253, 164, 175, 0.65)"),
            StudyState.PAUSED_MANUAL: ("● Paused", "#C4B5FD" if self._theme.is_dark else "#7C3AED", "Manual halt", "rgba(196, 181, 253, 0.55)"),
        }
        text, color, hint, border_color = status_map[snap.state]
        self._apply_card_style(border_color)
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {color};")
        stops_cnt = len(snap.time_stops)
        hint_txt = f"{hint} • {stops_cnt}s" if stops_cnt > 0 and snap.state != StudyState.IDLE else hint
        self.hint_label.setText(hint_txt)
        self.hint_label.setToolTip(snap.ai_status)
        self.hint_label.setStyleSheet(f"font-size: 10px; font-weight: 600; color: {color};")

        is_idle = snap.state == StudyState.IDLE
        self.end_btn.setEnabled(not is_idle)
        self.lap_btn.setEnabled(not is_idle)
        self.add_back_btn.setVisible(snap.can_add_time_back)
        self.allow_btn.setVisible(snap.can_allow_session)
        if is_idle:
            self.pause_btn.setText("Start")
        elif snap.state == StudyState.PAUSED_MANUAL:
            self.pause_btn.setText("Resume")
        else:
            self.pause_btn.setText("Pause")
