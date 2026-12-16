"""Theme-adaptive dialog prompting IP camera (MJPEG/RTSP) setup when no local camera exists."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from faceclock.config import AppConfig
from faceclock.ui.glass_theme import (
    UITheme,
    enable_windows_acrylic,
    get_theme,
    load_bundled_fonts,
)


def has_local_cameras() -> bool:
    """Return True if at least one local/virtual video input device is detected."""
    try:
        return len(QMediaDevices.videoInputs()) > 0
    except Exception:
        return False


def should_prompt_ip_camera(config: AppConfig, local_camera_count: int) -> bool:
    """Return True only when zero local cameras exist and IP stream is not active."""
    if local_camera_count > 0:
        return False
    return config.camera_source_mode != "ip_stream"


class _ThemedDialogCard(QFrame):
    """Card container that renders theme-specific borders and hard shadows."""

    def __init__(self, theme: UITheme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setObjectName("noCamCard")

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        t = self._theme
        if t.style_id == "blueprint":
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            pen = QPen(QColor("#00FFFF"))
            pen.setWidth(1)
            painter.setPen(pen)
            r = self.rect().adjusted(4, 4, -5, -5)
            for cx, cy, dx, dy in (
                (r.left(), r.top(), 1, 1),
                (r.right(), r.top(), -1, 1),
                (r.left(), r.bottom(), 1, -1),
                (r.right(), r.bottom(), -1, -1),
            ):
                painter.drawLine(cx, cy, cx + 8 * dx, cy)
                painter.drawLine(cx, cy, cx, cy + 8 * dy)
            painter.end()


class NoCameraDialog(QDialog):
    """Prompt shown ONLY when 0 local cameras are available, styled per active theme."""

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._theme = get_theme(config.theme)
        self._fonts = load_bundled_fonts()
        self.selected_ip_url: str = ""
        self.open_settings_requested: bool = False

        t = self._theme
        self.setWindowTitle("No Camera Detected — Connect Phone / IP Camera")
        self.setModal(True)
        self.setMinimumWidth(480)
        self.resize(520, 340)
        enable_windows_acrylic(int(self.winId()), is_dark=t.is_dark)

        self._apply_theme_styles()
        self._build_ui()

    def _apply_theme_styles(self) -> None:
        t = self._theme
        f = self._fonts
        if t.style_id in ("technical", "blueprint"):
            body_ff = f["mono"]
            title_ff = f["grotesk"] if t.style_id == "technical" else f["mono"]
        elif t.style_id == "brutalist":
            body_ff = f["grotesk"]
            title_ff = f["grotesk"]
        elif t.style_id == "redsun":
            body_ff = f["inter"]
            title_ff = f["serif"]
        else:
            body_ff = f["inter"]
            title_ff = f["serif"]

        card_bg = "#FFE17C" if t.style_id == "brutalist" else t.card_top
        if t.style_id == "redsun":
            card_bg = "#FDF1EE"
        bw = max(1, t.border_width)
        cr = t.card_radius
        br = t.btn_radius

        self.setStyleSheet(
            f"""
            QDialog {{
                background-color: {t.win_bg};
                color: {t.text_primary};
                font-family: '{body_ff}', 'Segoe UI', sans-serif;
            }}
            QFrame#noCamCard {{
                background-color: {card_bg};
                border: {bw}px solid {t.card_border};
                border-radius: {cr}px;
            }}
            QLabel#badgeLbl {{
                background-color: {t.accent_tint_bg};
                color: {t.accent_dark};
                border: 1px solid {t.accent_tint_border};
                border-radius: {min(br, 10)}px;
                padding: 3px 10px;
                font-family: '{f["mono"]}', Consolas, monospace;
                font-size: 10px;
                font-weight: 700;
            }}
            QLabel#titleLbl {{
                font-family: '{title_ff}', Georgia, sans-serif;
                font-size: {22 if t.style_id in ("editorial", "redsun") else 18}px;
                font-weight: {700 if t.style_id != "editorial" else 400};
                color: {t.text_primary};
                border: none;
                background: transparent;
            }}
            QLabel#descLbl {{
                font-size: 13px;
                color: {t.text_secondary};
                border: none;
                background: transparent;
            }}
            QLineEdit {{
                background-color: {t.well_bg};
                color: {t.text_primary};
                border: {bw}px solid {t.well_border};
                border-radius: {min(br, 10)}px;
                padding: 9px 12px;
                font-family: '{f["mono"]}', Consolas, monospace;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: {max(bw, 2)}px solid {t.accent_dark};
            }}
            QPushButton {{
                background-color: {t.btn_bg};
                color: {t.text_primary};
                border: {bw}px solid {t.btn_border};
                border-radius: {br}px;
                padding: 9px 16px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {t.btn_hover};
            }}
            QPushButton#primaryBtn {{
                background-color: {t.accent_dark};
                color: {t.accent_btn_text};
                border: {bw}px solid {t.accent_border};
            }}
            QPushButton#primaryBtn:hover {{
                background-color: {t.accent_hover_dark};
            }}
            """
        )

    def _build_ui(self) -> None:
        t = self._theme
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)

        card = _ThemedDialogCard(t)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        badge_text = {
            "editorial": "NO LOCAL SENSOR",
            "brutalist": "NO WEBCAM FOUND",
            "technical": "00 // NO_LOCAL_SENSOR",
            "redsun": "CAMERA FALLBACK",
            "blueprint": "SYS // NO_CAM_00",
        }.get(t.style_id, "NO LOCAL CAMERA")

        badge = QLabel(badge_text)
        badge.setObjectName("badgeLbl")
        badge.setSizePolicy(badge.sizePolicy().horizontalPolicy(), badge.sizePolicy().verticalPolicy())
        badge_row = QHBoxLayout()
        badge_row.addWidget(badge)
        badge_row.addStretch(1)
        lay.addLayout(badge_row)

        title = QLabel("No Camera Detected")
        title.setObjectName("titleLbl")
        lay.addWidget(title)

        desc = QLabel(
            "No built-in or USB webcam was found on this PC. Connect a phone or "
            "IP camera stream (MJPEG / RTSP) directly to track your study presence."
        )
        desc.setObjectName("descLbl")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_edit = QLineEdit(self._config.ip_camera_url)
        self.url_edit.setPlaceholderText("http://192.168.1.45:8080/video  or  rtsp://...")
        self.test_btn = QPushButton("Test")
        self.test_btn.setFixedWidth(72)
        self.test_btn.clicked.connect(self._on_test_url)
        url_row.addWidget(self.url_edit, stretch=1)
        url_row.addWidget(self.test_btn)
        lay.addLayout(url_row)

        self.status_lbl = QLabel(
            "Tip: Apps like IP Webcam (Android) or Camo/DroidCam HTTP stream provide an MJPEG or RTSP URL."
        )
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet(
            f"font-size: 11px; color: {t.text_secondary}; border: none; background: transparent;"
        )
        lay.addWidget(self.status_lbl)

        lay.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.settings_btn = QPushButton("Open Settings")
        self.settings_btn.clicked.connect(self._on_open_settings)
        self.dismiss_btn = QPushButton("Dismiss")
        self.dismiss_btn.clicked.connect(self.reject)
        self.connect_btn = QPushButton("Connect IP Camera")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.clicked.connect(self._on_connect)
        btn_row.addWidget(self.settings_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.dismiss_btn)
        btn_row.addWidget(self.connect_btn)
        lay.addLayout(btn_row)

        root.addWidget(card)

    def _on_test_url(self) -> None:
        from faceclock.core.controller import is_valid_camera_frame, validate_ip_camera_url

        ok, msg_or_url = validate_ip_camera_url(self.url_edit.text())
        if not ok:
            self.status_lbl.setText(f"Invalid URL: {msg_or_url}")
            self.status_lbl.setStyleSheet(
                f"font-size: 11px; font-weight: 700; color: {self._theme.accent_dark}; border: none; background: transparent;"
            )
            return

        self.status_lbl.setText("Testing stream connection...")
        self.test_btn.setEnabled(False)
        try:
            import cv2

            cap = cv2.VideoCapture(msg_or_url)
            ok_read, frame = cap.read() if cap.isOpened() else (False, None)
            cap.release()
            if ok_read and is_valid_camera_frame(frame):
                self.status_lbl.setText("Stream connected! Ready to use.")
                self.status_lbl.setStyleSheet(
                    f"font-size: 11px; font-weight: 700; color: {self._theme.accent_light}; border: none; background: transparent;"
                )
            else:
                self.status_lbl.setText("Could not read frames from that URL. Check IP/port and Wi-Fi.")
        except Exception as exc:
            self.status_lbl.setText(f"Connection failed: {exc}")
        finally:
            self.test_btn.setEnabled(True)

    def _on_connect(self) -> None:
        from faceclock.core.controller import validate_ip_camera_url

        ok, msg_or_url = validate_ip_camera_url(self.url_edit.text())
        if not ok:
            self.status_lbl.setText(f"Enter a valid MJPEG or RTSP URL: {msg_or_url}")
            return
        self.selected_ip_url = msg_or_url
        self.accept()

    def _on_open_settings(self) -> None:
        self.open_settings_requested = True
        self.reject()
