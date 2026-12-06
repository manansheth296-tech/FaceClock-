"""Cockpit instrument widgets: asymmetric timer readout, AI pipeline strip, and rocker toggle."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from faceclock.ui.glass_theme import UITheme


class SegmentedMeter(QWidget):
    """Crisp 24-segment hardware level meter for daily goal progress."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._progress = 0.0
        self._color = QColor(theme.accent_light)
        self.setFixedHeight(10)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.update()

    def set_value(self, progress: float, color_hex: str) -> None:
        self._progress = max(0.0, min(1.0, float(progress)))
        self._color = QColor(color_hex)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        segments = 28
        gap = 3
        w = self.width()
        seg_w = max(2.0, (w - gap * (segments - 1)) / segments)
        filled = int(round(self._progress * segments))
        off_color = QColor("#262B33") if self._theme.is_dark else QColor("#D0D5DD")

        for i in range(segments):
            x = i * (seg_w + gap)
            painter.fillRect(
                QRectF(x, 1.0, seg_w, self.height() - 2.0),
                self._color if i < filled else off_color,
            )


class CockpitClockWidget(QWidget):
    """Asymmetric left-aligned stopwatch readout + inline telemetry + segmented goal meter."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)

        self.time_lbl = QLabel("00:00:00")
        self.time_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 38px; font-weight: 700; color: {theme.text_primary};"
        )
        top_row.addWidget(self.time_lbl)
        top_row.addStretch()

        meta_col = QVBoxLayout()
        meta_col.setSpacing(2)
        self.state_code_lbl = QLabel("STBY")
        self.state_code_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.state_code_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 13px; font-weight: 700; color: {theme.accent_light};"
        )
        self.sub_lbl = QLabel("General · 0% goal")
        self.sub_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.sub_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {theme.text_secondary};")
        meta_col.addWidget(self.state_code_lbl)
        meta_col.addWidget(self.sub_lbl)
        top_row.addLayout(meta_col)
        lay.addLayout(top_row)

        self.meter = SegmentedMeter(theme)
        lay.addWidget(self.meter)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.time_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 38px; font-weight: 700; color: {theme.text_primary};"
        )
        self.sub_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {theme.text_secondary};")
        self.meter.set_theme(theme)

    def set_state_display(
        self,
        time_text: str,
        sub_text: str,
        progress: float,
        accent_hex: str,
        state_code: str = "STBY",
    ) -> None:
        self.time_lbl.setText(time_text)
        self.sub_lbl.setText(sub_text)
        self.state_code_lbl.setText(state_code)
        self.state_code_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 13px; font-weight: 700; color: {accent_hex};"
        )
        self.meter.set_value(progress, accent_hex)


class AIPipelineStrip(QFrame):
    """Live 3-stage AI telemetry strip (01 CAPTURE -> 02 VISION -> 03 STATE)."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("glassWell")
        self._theme = theme
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(12)

        self.cap_lbl = QLabel("01 CAP: IDLE")
        self.vis_lbl = QLabel("02 VIS: STANDBY")
        self.state_lbl = QLabel("03 OUT: READY")
        for lbl in (self.cap_lbl, self.vis_lbl, self.state_lbl):
            lbl.setStyleSheet(
                "font-family: 'JetBrains Mono', 'Consolas', monospace;"
                f"font-size: 10px; font-weight: 600; color: {theme.text_secondary};"
            )
            lay.addWidget(lbl)
        lay.addStretch()

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        for lbl in (self.cap_lbl, self.vis_lbl, self.state_lbl):
            lbl.setStyleSheet(
                "font-family: 'JetBrains Mono', 'Consolas', monospace;"
                f"font-size: 10px; font-weight: 600; color: {theme.text_secondary};"
            )

    def update_pipeline(self, capture_txt: str, vision_txt: str, out_txt: str, active: bool) -> None:
        self.cap_lbl.setText(f"01 CAP: {capture_txt}")
        self.vis_lbl.setText(f"02 VIS: {vision_txt}")
        self.state_lbl.setText(f"03 OUT: {out_txt}")
        out_color = self._theme.accent_light if active else self._theme.text_secondary
        self.state_lbl.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; font-weight: 700; color: {out_color};"
        )


class ToggleSwitch(QAbstractButton):
    """Sharp 2px hardware rocker switch with 150ms functional slide."""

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
        self._anim.setDuration(150)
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
        return QSize(40 + text_w, 24)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        track_w, track_h = 34.0, 18.0
        ty = (self.height() - track_h) / 2.0
        track_rect = QRectF(0.0, ty, track_w, track_h)

        off_bg = QColor("#262B33") if self._is_dark else QColor("#CBD5E1")
        bg = QColor(
            int(off_bg.red() + (self._accent.red() - off_bg.red()) * self._knob_pos),
            int(off_bg.green() + (self._accent.green() - off_bg.green()) * self._knob_pos),
            int(off_bg.blue() + (self._accent.blue() - off_bg.blue()) * self._knob_pos),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(track_rect, 2.0, 2.0)

        knob_w = 12.0
        kx = 3.0 + self._knob_pos * (track_w - knob_w - 6.0)
        ky = ty + 3.0
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRoundedRect(QRectF(kx, ky, knob_w, 12.0), 1.0, 1.0)

        if self.text():
            fg = QColor("#F2F4F7") if self._is_dark else QColor("#111315")
            painter.setPen(fg)
            font = QFont("Bahnschrift", 9, QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.drawText(
                QRectF(track_w + 10.0, 0.0, self.width() - track_w - 10.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )


class SectionCard(QFrame):
    """Flat instrument panel container with 1px hairline border and 4px corners."""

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
        self.body.setContentsMargins(14, 12, 14, 12)
        self.body.setSpacing(8)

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
