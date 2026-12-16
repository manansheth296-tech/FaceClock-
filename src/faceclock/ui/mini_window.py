"""Compact flat cockpit floating Mini Clock HUD (no glassmorphism, no emoji)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QMouseEvent, QPainter, QPaintEvent, QPen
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
from faceclock.ui.glass_theme import get_theme, load_bundled_fonts


def _format_short_hm(seconds: float) -> str:
    total_mins = max(0, int(seconds // 60))
    hours, mins = divmod(total_mins, 60)
    return f"{hours}h {mins:02d}m"


class MiniClockWindow(QWidget):
    """Draggable always-on-top flat instrument strip with pause reason & quick recovery."""

    expand_requested = Signal()
    pause_resume_requested = Signal()
    stop_requested = Signal()
    time_stop_requested = Signal()
    add_time_back_requested = Signal()
    allow_session_requested = Signal()

    def __init__(self, always_on_top: bool = True, theme_name: str = "Minimalist Editorial") -> None:
        super().__init__()
        self.setWindowTitle("FaceClock Mini")
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.Window
        )
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(336, 118)
        self._drag_pos: QPoint | None = None
        self._theme = get_theme(theme_name)
        self._border_color = self._theme.card_border

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame()
        self.card.setObjectName("miniCard")
        outer.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.status_label = QLabel("[STBY]")
        self.today_pill = QLabel("TODAY 0h 00m")
        self.expand_btn = QPushButton("STUDIO")
        self.expand_btn.setFixedHeight(22)
        self.expand_btn.clicked.connect(self.expand_requested.emit)
        top_row.addWidget(self.status_label)
        top_row.addStretch()
        top_row.addWidget(self.today_pill)
        top_row.addWidget(self.expand_btn)
        layout.addLayout(top_row)

        mid_row = QHBoxLayout()
        self.time_label = QLabel("00:00:00")
        self.hint_label = QLabel("Standby")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        mid_row.addWidget(self.time_label)
        mid_row.addStretch()
        mid_row.addWidget(self.hint_label)
        layout.addLayout(mid_row)

        bot_row = QHBoxLayout()
        bot_row.setSpacing(4)
        self.pause_btn = QPushButton("Start")
        self.pause_btn.setObjectName("miniPrimaryBtn")
        self.pause_btn.clicked.connect(self.pause_resume_requested.emit)
        self.add_back_btn = QPushButton("+Time")
        self.add_back_btn.setToolTip("Recover false-pause time")
        self.add_back_btn.setVisible(False)
        self.add_back_btn.clicked.connect(self.add_time_back_requested.emit)
        self.allow_btn = QPushButton("Allow")
        self.allow_btn.setToolTip("Allow this window for this session")
        self.allow_btn.setVisible(False)
        self.allow_btn.clicked.connect(self.allow_session_requested.emit)
        self.lap_btn = QPushButton("+Chk")
        self.lap_btn.setToolTip("Mark checkpoint")
        self.lap_btn.clicked.connect(self.time_stop_requested.emit)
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
        self._border_color = border_color
        t = self._theme
        fonts = load_bundled_fonts()
        body_ff = fonts["mono"] if t.style_id in ("technical", "blueprint") else (fonts["grotesk"] if t.is_brutal else fonts["inter"])
        disp_ff = fonts["mono"] if t.style_id == "blueprint" else (fonts["grotesk"] if t.is_brutal or t.style_id == "technical" else fonts["serif"])
        disabled_fg = "#5C85AD" if t.is_dark else ("#6B7280" if t.is_brutal else "#94A3B8")
        bw = t.border_width
        br = min(14, t.btn_radius) if t.style_id in ("editorial", "redsun") else t.btn_radius
        self.card.setStyleSheet(
            f"""
            QFrame#miniCard {{
                background: transparent;
                border: none;
            }}
            QLabel {{
                background: transparent;
                border: none;
                color: {t.text_primary};
                font-family: '{body_ff}', 'Segoe UI', sans-serif;
            }}
            QPushButton {{
                background-color: {t.btn_bg};
                color: {t.text_primary};
                border: {bw}px solid {t.btn_border};
                border-radius: {br}px;
                padding: 3px 9px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; border-color: {t.accent_border}; }}
            QPushButton:disabled {{
                color: {disabled_fg};
                background-color: {t.win_bg};
                border-color: {t.well_border};
            }}
            QPushButton#miniPrimaryBtn {{
                background-color: {t.accent_dark};
                color: {t.accent_btn_text};
                border: {bw}px solid {t.accent_dark};
                font-weight: 700;
            }}
            QPushButton#miniPrimaryBtn:hover {{
                background-color: {t.accent_hover_dark};
            }}
            """
        )
        self.time_label.setStyleSheet(
            f"font-family: '{disp_ff}', 'Georgia', serif;"
            f"font-size: {24 if t.is_brutal or t.style_id in ('technical', 'blueprint') else 28}px;"
            f"font-weight: {800 if t.is_brutal or t.style_id in ('technical', 'blueprint') else 400};"
            f"color: {t.text_primary};"
        )
        self.today_pill.setStyleSheet(
            f"font-family: '{body_ff}', sans-serif;"
            f"font-size: 10px; font-weight: 700; color: {t.text_secondary};"
        )
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self._theme
        r = 2.0 if t.style_id in ("technical", "blueprint") else (12.0 if t.is_brutal else 22.0)
        bg = QColor("#FFE17C") if t.is_brutal else QColor(t.card_top)
        bw = float(t.border_width)
        rect = QRectF(bw / 2.0 + 0.5, bw / 2.0 + 0.5, self.width() - bw - 1.0, self.height() - bw - 1.0)
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(self._border_color), bw))
        painter.drawRoundedRect(rect, r, r)

    def set_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        self._apply_card_style(self._theme.card_border)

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
        self.today_pill.setText(f"TODAY {_format_short_hm(snap.today_total_seconds)}")

        away_hint = snap.pause_reason or "Auto-paused"
        blk_hint = snap.blocked_reason or "Distraction"
        status_map = {
            StudyState.IDLE: ("[STBY]", self._theme.text_secondary, "Standby", self._theme.card_border),
            StudyState.STUDYING: ("[REC]", "#22C55E", "Focused", "#22C55E"),
            StudyState.PAUSED_AWAY: ("[AWAY]", self._theme.accent_light, away_hint, self._theme.accent_light),
            StudyState.PAUSED_BLOCKED_APP: ("[BLK]", "#EF4444", blk_hint, "#EF4444"),
            StudyState.PAUSED_MANUAL: ("[HOLD]", self._theme.text_secondary, "Manual pause", self._theme.card_border),
        }
        text, color, hint, border_color = status_map[snap.state]
        self._apply_card_style(border_color)
        self.status_label.setText(text)
        self.status_label.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {color};"
        )
        stops_cnt = len(snap.time_stops)
        hint_txt = f"{hint} · #{stops_cnt}" if stops_cnt > 0 and snap.state != StudyState.IDLE else hint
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
