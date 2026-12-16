"""Focus Studio custom QPainter widgets: ChronometerRing, CockpitClockWidget, PipelinePill, ToggleSwitch."""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPaintEvent, QPen, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from faceclock.ui.glass_theme import UITheme


class ChronometerRing(QWidget):
    """Smooth anti-aliased circular chronometer dial with tick marks and animated sweep."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._progress = 0.0
        self._display_progress = 0.0
        self._color = QColor(theme.accent_light)
        self._center_label = "0%"
        self._anim = QPropertyAnimation(self, b"display_progress", self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setFixedSize(116, 116)

    def _get_display_progress(self) -> float:
        return self._display_progress

    def _set_display_progress(self, val: float) -> None:
        self._display_progress = val
        self.update()

    display_progress = Property(float, _get_display_progress, _set_display_progress)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.update()

    def set_value(self, progress: float, color_hex: str) -> None:
        target = max(0.0, min(1.0, float(progress)))
        self._color = QColor(color_hex)
        self._center_label = f"{int(round(target * 100))}%"
        if abs(target - self._progress) > 0.002:
            self._progress = target
            self._anim.stop()
            self._anim.setStartValue(self._display_progress)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._progress = target
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        size = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0
        outer_r = size / 2.0 - 6.0
        arc_r = outer_r - 9.0

        # Subtle outer dial ticks (24 ticks)
        tick_col = QColor("#2D333B") if self._theme.is_dark else QColor("#CBD5E1")
        major_col = QColor("#444C56") if self._theme.is_dark else QColor("#94A3B8")
        for i in range(24):
            angle = math.radians(i * 15.0 - 90.0)
            is_major = i % 6 == 0
            r_in = outer_r - (4.5 if is_major else 2.5)
            pen = QPen(major_col if is_major else tick_col, 1.6 if is_major else 1.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(
                int(cx + math.cos(angle) * r_in),
                int(cy + math.sin(angle) * r_in),
                int(cx + math.cos(angle) * outer_r),
                int(cy + math.sin(angle) * outer_r),
            )

        # Background track arc
        track_col = QColor("#21262D") if self._theme.is_dark else QColor("#E2E8F0")
        track_pen = QPen(track_col, 7.0)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0)
        painter.drawEllipse(arc_rect)

        # Active sweep arc
        if self._display_progress > 0.004:
            sweep_pen = QPen(self._color, 7.0)
            sweep_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(sweep_pen)
            span = -int(round(self._display_progress * 360.0 * 16.0))
            painter.drawArc(arc_rect, 90 * 16, span)

        # Center percentage & "GOAL" caption
        fg = QColor(self._theme.text_primary)
        sub_fg = QColor(self._theme.text_secondary)
        painter.setPen(fg)
        painter.setFont(QFont("Cascadia Mono", 15, QFont.Weight.Bold))
        painter.drawText(
            QRectF(0, cy - 16, self.width(), 22),
            Qt.AlignmentFlag.AlignCenter,
            self._center_label,
        )
        painter.setPen(sub_fg)
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        painter.drawText(
            QRectF(0, cy + 7, self.width(), 14),
            Qt.AlignmentFlag.AlignCenter,
            "GOAL",
        )


class CockpitClockWidget(QWidget):
    """Hero chronometer readout: circular progress dial + large tabular clock + status badge."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 4, 0, 4)
        root.setSpacing(18)

        self.meter = ChronometerRing(theme)
        root.addWidget(self.meter)

        right = QVBoxLayout()
        right.setContentsMargins(0, 4, 0, 4)
        right.setSpacing(4)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self.state_code_lbl = QLabel("SESSION TIMER")
        self.state_code_lbl.setStyleSheet(
            f"color: {theme.text_secondary};"
            "font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;"
            "font-size: 10px; font-weight: 700; letter-spacing: 0.9px;"
        )
        badge_row.addWidget(self.state_code_lbl)
        badge_row.addStretch()
        right.addLayout(badge_row)

        self.time_lbl = QLabel("00:00:00")
        self.time_lbl.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 42px; font-weight: 700; color: {theme.text_primary};"
        )
        right.addWidget(self.time_lbl)

        self.sub_lbl = QLabel("General · 0% daily goal")
        self.sub_lbl.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {theme.text_secondary};"
        )
        right.addWidget(self.sub_lbl)
        right.addStretch()

        root.addLayout(right, stretch=1)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.time_lbl.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 42px; font-weight: 700; color: {theme.text_primary};"
        )
        self.sub_lbl.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {theme.text_secondary};"
        )
        self.meter.set_theme(theme)

    def set_state_display(
        self,
        time_text: str,
        sub_text: str,
        progress: float,
        accent_hex: str,
        state_code: str = "STANDBY",
    ) -> None:
        self.time_lbl.setText(time_text)
        self.sub_lbl.setText(sub_text)
        self.state_code_lbl.setText(f"SESSION · {state_code}")
        self.state_code_lbl.setStyleSheet(
            f"color: {accent_hex};"
            "font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;"
            "font-size: 10px; font-weight: 700; letter-spacing: 0.9px;"
        )
        self.meter.set_value(progress, accent_hex)


class AIPipelineStrip(QFrame):
    """Clean single-line sensor pipeline pill."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("glassWell")
        self._theme = theme
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(10)

        self.dot_lbl = QLabel("●")
        self.dot_lbl.setStyleSheet(f"font-size: 10px; color: {theme.text_secondary};")
        self.cap_lbl = QLabel("Source: IDLE")
        self.vis_lbl = QLabel("Vision: STANDBY")
        self.state_lbl = QLabel("Ready")
        for lbl in (self.cap_lbl, self.vis_lbl, self.state_lbl):
            lbl.setStyleSheet(
                "font-family: 'Cascadia Mono', 'Consolas', monospace;"
                f"font-size: 11px; font-weight: 600; color: {theme.text_secondary};"
            )
        lay.addWidget(self.dot_lbl)
        lay.addWidget(self.cap_lbl)
        lay.addWidget(self._sep(theme))
        lay.addWidget(self.vis_lbl)
        lay.addStretch()
        lay.addWidget(self.state_lbl)

    def _sep(self, theme: UITheme) -> QLabel:
        s = QLabel("·")
        s.setStyleSheet(f"color: {theme.text_secondary}; font-weight: 700;")
        return s

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        for lbl in (self.cap_lbl, self.vis_lbl, self.state_lbl):
            lbl.setStyleSheet(
                "font-family: 'Cascadia Mono', 'Consolas', monospace;"
                f"font-size: 11px; font-weight: 600; color: {theme.text_secondary};"
            )

    def update_pipeline(self, capture_txt: str, vision_txt: str, out_txt: str, active: bool) -> None:
        self.cap_lbl.setText(f"CAM: {capture_txt}")
        self.vis_lbl.setText(f"MODEL: {vision_txt}")
        self.state_lbl.setText(out_txt)
        out_color = self._theme.accent_light if active else self._theme.text_secondary
        self.dot_lbl.setStyleSheet(f"font-size: 10px; color: {out_color};")
        self.state_lbl.setStyleSheet(
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
            f"font-size: 11px; font-weight: 700; color: {out_color};"
        )


class ToggleSwitch(QAbstractButton):
    """Smooth pill toggle switch with 160ms OutCubic thumb transition."""

    def __init__(
        self,
        text: str = "",
        accent_hex: str = "#FF5500",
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
        self._anim.setDuration(160)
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
        text_w = fm.horizontalAdvance(self.text()) + (12 if self.text() else 0)
        return QSize(40 + text_w, 24)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track_w, track_h = 36.0, 20.0
        ty = (self.height() - track_h) / 2.0
        track_rect = QRectF(0.0, ty, track_w, track_h)

        off_bg = QColor("#2B313A") if self._is_dark else QColor("#CBD5E1")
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
        ky = ty + 3.0
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(kx, ky, knob_d, knob_d))

        if self.text():
            fg = QColor("#F2F4F7") if self._is_dark else QColor("#111315")
            painter.setPen(fg)
            font = QFont("Segoe UI", 9, QFont.Weight.Medium)
            painter.setFont(font)
            painter.drawText(
                QRectF(track_w + 10.0, 0.0, self.width() - track_w - 10.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )


class SectionCard(QFrame):
    """Elevated card container with subtle 1px border and 12px radius."""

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
        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 0.8px; color: {theme.accent_light};"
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


class CameraViewport(QWidget):
    """Glitch-free rounded QPainter camera canvas that never mutates layout sizeHint."""

    resized = Signal(int, int)

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._frame: QImage | None = None
        self._placeholder = "Camera Standby"
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(320, 180)

    def minimumSizeHint(self) -> QSize:
        return QSize(220, 130)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.resized.emit(event.size().width(), event.size().height())

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.update()

    def set_frame(self, image: QImage | None) -> None:
        self._frame = image
        self.update()

    def set_placeholder(self, text: str) -> None:
        self._frame = None
        self._placeholder = text
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 9.0, 9.0)
        painter.setClipPath(clip)

        bg = QColor(self._theme.well_bg)
        painter.fillRect(rect, bg)

        if self._frame is not None and not self._frame.isNull():
            iw, ih = self._frame.width(), self._frame.height()
            if iw > 0 and ih > 0:
                scale = min(self.width() / iw, self.height() / ih)
                dw = iw * scale
                dh = ih * scale
                dx = (self.width() - dw) / 2.0
                dy = (self.height() - dh) / 2.0
                painter.drawImage(QRectF(dx, dy, dw, dh), self._frame)
        else:
            painter.setPen(QColor(self._theme.text_secondary))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Medium))
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._placeholder,
            )

        painter.setClipping(False)
        painter.setPen(QPen(QColor(self._theme.well_border), 1.0))
        painter.drawRoundedRect(rect, 9.0, 9.0)
