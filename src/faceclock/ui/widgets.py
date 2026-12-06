"""Version 3 custom QPainter widgets: FocusRingWidget, ToggleSwitch, and SectionCard."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from faceclock.ui.glass_theme import UITheme


class FocusRingWidget(QWidget):
    """Custom QPainter circular progress ring + hero stopwatch display."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._progress = 0.0
        self._time_text = "00:00:00"
        self._sub_text = "Ready to study"
        self._ring_color = QColor(theme.accent_light)
        self.setMinimumSize(210, 210)
        self.setMaximumHeight(230)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.update()

    def set_state_display(
        self,
        time_text: str,
        sub_text: str,
        progress: float,
        ring_color_hex: str,
    ) -> None:
        self._time_text = time_text
        self._sub_text = sub_text
        self._progress = max(0.0, min(1.0, float(progress)))
        self._ring_color = QColor(ring_color_hex)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        side = min(self.width(), self.height()) - 18
        if side < 80:
            return
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        # Track ring
        track_color = (
            QColor(148, 163, 184, 38) if self._theme.is_dark else QColor(15, 23, 42, 24)
        )
        track_pen = QPen(track_color, 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(rect)

        # Active progress arc (starts at 12 o'clock, clockwise)
        if self._progress > 0.004:
            arc_pen = QPen(
                self._ring_color, 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
            )
            painter.setPen(arc_pen)
            span_angle = int(-self._progress * 360.0 * 16.0)
            painter.drawArc(rect, 90 * 16, span_angle)

        # Hero HH:MM:SS text
        painter.setPen(QColor(self._theme.text_primary))
        time_font = QFont("JetBrains Mono", 24, QFont.Weight.Bold)
        time_font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(time_font)
        painter.drawText(
            QRectF(cx - side * 0.45, cy - 26, side * 0.90, 38),
            Qt.AlignmentFlag.AlignCenter,
            self._time_text,
        )

        # Subtitle below timer
        painter.setPen(QColor(self._theme.text_secondary))
        sub_font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        painter.setFont(sub_font)
        painter.drawText(
            QRectF(cx - side * 0.42, cy + 16, side * 0.84, 22),
            Qt.AlignmentFlag.AlignCenter,
            self._sub_text,
        )


class ToggleSwitch(QAbstractButton):
    """Animated pill toggle switch that drops in cleanly anywhere a QCheckBox is used."""

    def __init__(
        self,
        text: str = "",
        accent_hex: str = "#38BDF8",
        is_dark: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setText(text)
        self._accent = QColor(accent_hex)
        self._is_dark = is_dark
        self._knob_pos = 0.0
        self._anim = QPropertyAnimation(self, b"knob_pos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(self._animate_toggle)

    def _get_knob_pos(self) -> float:
        return self._knob_pos

    def _set_knob_pos(self, val: float) -> None:
        self._knob_pos = val
        self.update()

    knob_pos = Property(float, _get_knob_pos, _set_knob_pos)

    def set_theme_colors(self, accent_hex: str, is_dark: bool) -> None:
        self._accent = QColor(accent_hex)
        self._is_dark = is_dark
        self.update()

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        self._knob_pos = 1.0 if checked else 0.0
        self.update()

    def _animate_toggle(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._knob_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        text_w = fm.horizontalAdvance(self.text()) + (10 if self.text() else 0)
        return QSize(42 + text_w, 26)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        track_w, track_h = 38.0, 20.0
        ty = (self.height() - track_h) / 2.0
        track_rect = QRectF(0.0, ty, track_w, track_h)

        off_bg = QColor(51, 65, 85) if self._is_dark else QColor(203, 213, 225)
        bg = QColor(
            int(off_bg.red() + (self._accent.red() - off_bg.red()) * self._knob_pos),
            int(off_bg.green() + (self._accent.green() - off_bg.green()) * self._knob_pos),
            int(off_bg.blue() + (self._accent.blue() - off_bg.blue()) * self._knob_pos),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(track_rect, 10.0, 10.0)

        knob_d = 14.0
        kx = 3.0 + self._knob_pos * (track_w - knob_d - 6.0)
        ky = ty + (track_h - knob_d) / 2.0
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(kx, ky, knob_d, knob_d))

        if self.text():
            fg = QColor("#F8FAFC") if self._is_dark else QColor("#0F172A")
            painter.setPen(fg)
            font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.drawText(
                QRectF(track_w + 10.0, 0.0, self.width() - track_w - 10.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )


class SectionCard(QFrame):
    """Version 3 grouped card container with title header."""

    def __init__(
        self,
        title: str,
        theme: UITheme,
        subtitle: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("sectionCard")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {theme.accent_light};"
        )
        hdr.addWidget(self.title_lbl)
        if subtitle:
            self.sub_lbl = QLabel(subtitle)
            self.sub_lbl.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary};")
            hdr.addWidget(self.sub_lbl)
        else:
            self.sub_lbl = None
        hdr.addStretch()
        self.header_layout = hdr
        self.body.addLayout(hdr)

    def apply_theme(self, theme: UITheme) -> None:
        self.title_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {theme.accent_light};"
        )
        if self.sub_lbl is not None:
            self.sub_lbl.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary};")
