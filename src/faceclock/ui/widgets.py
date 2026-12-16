"""Theme-aware QPainter widgets for Minimalist Editorial & Neo-Brutalist UI."""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from faceclock.ui.glass_theme import UITheme, load_bundled_fonts


class StudioCanvas(QWidget):
    """Root background canvas: 32px dot-grid on #FFE17C (Neo-Brutalist) or serene mist (Editorial)."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        w, h = self.width(), self.height()
        if self._theme.is_brutal:
            painter.fillRect(0, 0, w, h, QColor("#FFE17C"))
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 26))
            step = 28
            for y in range(14, h, step):
                for x in range(14, w, step):
                    painter.drawEllipse(QRectF(x - 1.5, y - 1.5, 3.0, 3.0))
        else:
            grad = QLinearGradient(0.0, 0.0, 0.0, float(h))
            grad.setColorAt(0.0, QColor(self._theme.bg_grad_0))
            grad.setColorAt(0.55, QColor(self._theme.bg_grad_1))
            grad.setColorAt(1.0, QColor(self._theme.bg_grad_2))
            painter.fillRect(0, 0, w, h, grad)


class StageCard(QFrame):
    """Card surface: 2px black border + 6px hard offset shadow (Brutalist) or hairline (Editorial)."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._transparent_in_editorial = False

    def set_transparent_in_editorial(self, enabled: bool) -> None:
        self._transparent_in_editorial = enabled
        self.update()

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._theme.is_brutal and self._transparent_in_editorial:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._theme.is_brutal:
            off = 7.0
            r = float(self._theme.card_radius)
            card_w = max(10.0, self.width() - off - 1.0)
            card_h = max(10.0, self.height() - off - 1.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#000000"))
            painter.drawRoundedRect(QRectF(off, off, card_w, card_h), r, r)

            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(QPen(QColor("#000000"), 2.0))
            painter.drawRoundedRect(QRectF(1.0, 1.0, card_w - 1.0, card_h - 1.0), r, r)
        else:
            r = float(self._theme.card_radius)
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(QPen(QColor(self._theme.card_border), 1.0))
            painter.drawRoundedRect(
                QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0), r, r
            )


class ChronometerRing(QWidget):
    """Smooth anti-aliased circular goal dial adapting to Minimalist Editorial & Neo-Brutalist."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._progress = 0.0
        self._display_progress = 0.0
        self._color = QColor(theme.accent_light)
        self._center_label = "0%"
        self._time_text = "00:00:00"
        self._goal_text = "0% Daily Goal"
        self._anim = QPropertyAnimation(self, b"display_progress", self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.set_theme(theme)

    def _get_display_progress(self) -> float:
        return self._display_progress

    def _set_display_progress(self, val: float) -> None:
        self._display_progress = val
        self.update()

    display_progress = Property(float, _get_display_progress, _set_display_progress)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        if theme.is_brutal:
            self.setFixedSize(164, 164)
        else:
            self.setFixedSize(204, 204)
        self.update()

    def set_value(
        self,
        progress: float,
        color_hex: str,
        time_text: str = "00:00:00",
        goal_text: str = "0% Daily Goal",
    ) -> None:
        target = max(0.0, min(1.0, float(progress)))
        self._color = QColor(color_hex)
        self._center_label = f"{int(round(target * 100))}%"
        self._time_text = time_text
        self._goal_text = goal_text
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
        fonts = load_bundled_fonts()

        size = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0

        if self._theme.is_brutal:
            arc_r = size / 2.0 - 16.0
            arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0)
            painter.setPen(QPen(QColor("#000000"), 18.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            painter.drawEllipse(arc_rect)
            painter.setPen(QPen(QColor("#B7C6C2"), 13.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            painter.drawEllipse(arc_rect)
            if self._display_progress > 0.004:
                span = -int(round(self._display_progress * 360.0 * 16.0))
                painter.setPen(QPen(QColor("#FFE17C"), 13.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                painter.drawArc(arc_rect, 90 * 16, span)

            painter.setPen(QColor("#000000"))
            painter.setFont(QFont(fonts["grotesk"], 22, QFont.Weight.Bold))
            painter.drawText(
                QRectF(0, cy - 22, self.width(), 28),
                Qt.AlignmentFlag.AlignCenter,
                self._center_label,
            )
            painter.setFont(QFont(fonts["grotesk"], 8, QFont.Weight.Bold))
            painter.drawText(
                QRectF(0, cy + 8, self.width(), 16),
                Qt.AlignmentFlag.AlignCenter,
                "DAILY GOAL",
            )
        else:
            arc_r = size / 2.0 - 10.0
            arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0)
            track_pen = QPen(QColor("#DCE4EC"), 3.5)
            track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(track_pen)
            painter.drawEllipse(arc_rect)

            if self._display_progress > 0.004:
                sweep_pen = QPen(QColor("#0F172A"), 4.0)
                sweep_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(sweep_pen)
                span = -int(round(self._display_progress * 360.0 * 16.0))
                painter.drawArc(arc_rect, 90 * 16, span)

            painter.setPen(QColor("#0F172A"))
            painter.setFont(QFont(fonts["serif"], 34, QFont.Weight.Normal))
            painter.drawText(
                QRectF(0, cy - 34, self.width(), 44),
                Qt.AlignmentFlag.AlignCenter,
                self._time_text,
            )
            painter.setPen(QColor("#64748B"))
            painter.setFont(QFont(fonts["inter"], 9, QFont.Weight.Medium))
            painter.drawText(
                QRectF(0, cy + 16, self.width(), 18),
                Qt.AlignmentFlag.AlignCenter,
                self._goal_text,
            )


class CockpitClockWidget(QWidget):
    """Hero chronometer readout matching Editorial (ring-centered) & Brutalist (split) mockups."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        self.editorial_title = QLabel("Focus Studio")
        self.editorial_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.editorial_title)

        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(24)

        self.left_col = QWidget()
        left_lay = QVBoxLayout(self.left_col)
        left_lay.setContentsMargins(0, 4, 0, 4)
        left_lay.setSpacing(2)

        self.state_code_lbl = QLabel("SESSION · STANDBY")
        left_lay.addWidget(self.state_code_lbl)

        self.time_lbl = QLabel("00:00:00")
        left_lay.addWidget(self.time_lbl)

        self.sub_lbl = QLabel("General · 0% daily goal")
        left_lay.addWidget(self.sub_lbl)
        left_lay.addStretch()

        self.meter = ChronometerRing(theme)

        row.addWidget(self.left_col, stretch=1)
        row.addWidget(self.meter, alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addLayout(row)
        self.set_theme(theme)

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        fonts = load_bundled_fonts()
        if theme.is_brutal:
            self.editorial_title.setVisible(False)
            self.left_col.setVisible(True)
            self.state_code_lbl.setStyleSheet(
                f"color: #171E19; font-family: '{fonts['grotesk']}', sans-serif;"
                "font-size: 11px; font-weight: 700; letter-spacing: 0.8px;"
            )
            self.time_lbl.setStyleSheet(
                f"font-family: '{fonts['grotesk']}', 'Consolas', monospace;"
                "font-size: 56px; font-weight: 800; color: #000000;"
            )
            self.sub_lbl.setStyleSheet(
                f"font-family: '{fonts['grotesk']}', sans-serif;"
                "font-size: 13px; font-weight: 600; color: #171E19;"
            )
        else:
            self.editorial_title.setVisible(True)
            self.editorial_title.setStyleSheet(
                f"font-family: '{fonts['serif']}', 'Georgia', serif;"
                "font-size: 36px; font-weight: 400; color: #0F172A;"
            )
            self.left_col.setVisible(False)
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
        self.state_code_lbl.setText(f"SESSION · {state_code}")
        pct_text = f"{int(round(max(0.0, min(1.0, progress)) * 100))}% Daily Goal"
        self.meter.set_value(progress, accent_hex, time_text=time_text, goal_text=pct_text)


class AIPipelineStrip(QFrame):
    """Single-line sensor pipeline pill."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("glassWell")
        self._theme = theme
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(10)

        self.dot_lbl = QLabel("●")
        self.cap_lbl = QLabel("CAM: USB")
        self.vis_lbl = QLabel("MODEL: POSE+FACE")
        self.state_lbl = QLabel("IDLE")
        lay.addWidget(self.dot_lbl)
        lay.addWidget(self.cap_lbl)
        lay.addWidget(self._sep(theme))
        lay.addWidget(self.vis_lbl)
        lay.addStretch()
        lay.addWidget(self.state_lbl)
        self.set_theme(theme)

    def _sep(self, theme: UITheme) -> QLabel:
        s = QLabel("·")
        s.setStyleSheet(f"color: {theme.text_secondary}; font-weight: 700;")
        return s

    def set_theme(self, theme: UITheme) -> None:
        self._theme = theme
        fonts = load_bundled_fonts()
        ff = fonts["grotesk"] if theme.is_brutal else fonts["inter"]
        self.dot_lbl.setStyleSheet(f"font-size: 10px; color: {theme.text_secondary};")
        for lbl in (self.cap_lbl, self.vis_lbl, self.state_lbl):
            lbl.setStyleSheet(
                f"font-family: '{ff}', 'Consolas', sans-serif;"
                f"font-size: 11px; font-weight: 600; color: {theme.text_secondary};"
            )

    def update_pipeline(self, capture_txt: str, vision_txt: str, out_txt: str, active: bool) -> None:
        fonts = load_bundled_fonts()
        ff = fonts["grotesk"] if self._theme.is_brutal else fonts["inter"]
        self.cap_lbl.setText(f"CAM: {capture_txt}")
        self.vis_lbl.setText(f"MODEL: {vision_txt}")
        self.state_lbl.setText(out_txt)
        out_color = (
            ("#171E19" if self._theme.is_brutal else "#0F172A")
            if active
            else self._theme.text_secondary
        )
        dot_color = "#10B981" if active else self._theme.text_secondary
        self.dot_lbl.setStyleSheet(f"font-size: 10px; color: {dot_color};")
        self.state_lbl.setStyleSheet(
            f"font-family: '{ff}', 'Consolas', sans-serif;"
            f"font-size: 11px; font-weight: 700; color: {out_color};"
        )


class ToggleSwitch(QAbstractButton):
    """Smooth pill toggle switch with 160ms OutCubic thumb transition."""

    def __init__(
        self,
        text: str = "",
        accent_hex: str = "#0F172A",
        is_dark: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setText(text)
        self._accent = QColor(accent_hex)
        self._is_dark = is_dark
        self._is_brutal = False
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

    def set_theme_colors(self, accent_hex: str, is_dark: bool, is_brutal: bool = False) -> None:
        self._accent = QColor(accent_hex)
        self._is_dark = is_dark
        self._is_brutal = is_brutal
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
        fonts = load_bundled_fonts()
        ff = fonts["grotesk"] if self._is_brutal else fonts["inter"]
        from PySide6.QtGui import QFontMetrics

        fm = QFontMetrics(QFont(ff, 9, QFont.Weight.DemiBold))
        text_w = fm.horizontalAdvance(self.text()) + (18 if self.text() else 0)
        return QSize(42 + text_w, 24)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track_w, track_h = 36.0, 20.0
        ty = (self.height() - track_h) / 2.0
        track_rect = QRectF(1.0, ty, track_w, track_h)

        off_bg = QColor("#B7C6C2") if self._is_brutal else QColor("#CBD5E1")
        bg = QColor(
            int(off_bg.red() + (self._accent.red() - off_bg.red()) * self._knob_pos),
            int(off_bg.green() + (self._accent.green() - off_bg.green()) * self._knob_pos),
            int(off_bg.blue() + (self._accent.blue() - off_bg.blue()) * self._knob_pos),
        )
        painter.setPen(QPen(QColor("#000000"), 1.6) if self._is_brutal else Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(track_rect, 10.0, 10.0)

        knob_d = 13.0
        kx = 4.0 + self._knob_pos * (track_w - knob_d - 6.0)
        ky = ty + 3.5
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(kx, ky, knob_d, knob_d))

        if self.text():
            fonts = load_bundled_fonts()
            ff = fonts["grotesk"] if self._is_brutal else fonts["inter"]
            painter.setPen(QColor("#000000") if self._is_brutal else QColor("#0F172A"))
            painter.setFont(QFont(ff, 9, QFont.Weight.DemiBold))
            painter.drawText(
                QRectF(track_w + 10.0, 0.0, self.width() - track_w - 10.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )


class SectionCard(QFrame):
    """Elevated card container for Preferences."""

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

        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        clip = QPainterPath()
        r = 8.0 if self._theme.is_brutal else 12.0
        clip.addRoundedRect(rect, r, r)
        painter.setClipPath(clip)

        bg = QColor("#F4F4F5") if self._theme.is_brutal else QColor("#E2E8F0")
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
            fonts = load_bundled_fonts()
            ff = fonts["grotesk"] if self._theme.is_brutal else fonts["inter"]
            painter.setPen(QColor(self._theme.text_secondary))
            painter.setFont(QFont(ff, 9, QFont.Weight.Medium))
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._placeholder,
            )

        painter.setClipping(False)
        bw = 2.0 if self._theme.is_brutal else 1.0
        bd_col = QColor("#000000") if self._theme.is_brutal else QColor("#CBD5E1")
        painter.setPen(QPen(bd_col, bw))
        painter.drawRoundedRect(rect, r, r)
