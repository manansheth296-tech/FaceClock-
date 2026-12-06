"""Beginner-friendly Phone Camera & Dual Camera setup guide with live QR code."""

from __future__ import annotations

from dataclasses import replace

import qrcode
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from faceclock.core.controller import StudyController
from faceclock.ui.glass_theme import get_theme


def make_qr_pixmap(url: str, size_px: int = 180) -> QPixmap:
    """Render a crisp QR code QPixmap for the given URL."""
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    pil_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    raw = pil_img.tobytes("raw", "RGB")
    q_img = QImage(
        raw, pil_img.width, pil_img.height, pil_img.width * 3, QImage.Format.Format_RGB888
    ).copy()
    return QPixmap.fromImage(q_img).scaled(
        size_px,
        size_px,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )


class CameraGuideDialog(QDialog):
    """Step-by-step Phone Camera (built-in DroidCam) and Dual Camera setup guide."""

    config_updated = Signal(object)

    def __init__(self, controller: StudyController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._theme = get_theme(controller.config.theme)
        t = self._theme

        self.setWindowTitle("Phone & Dual Camera Setup Guide")
        self.resize(620, 500)
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: {t.win_bg}; color: {t.text_primary}; font-family: 'Segoe UI', sans-serif; }}
            QFrame#guideCard {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 14px; }}
            QTabWidget::pane {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 12px; }}
            QTabBar::tab {{
                background-color: {t.btn_bg}; color: {t.text_secondary}; padding: 8px 14px;
                border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 4px; font-weight: 600;
            }}
            QTabBar::tab:selected {{ background-color: {t.btn_hover}; color: {t.accent_light}; }}
            QLineEdit {{
                background-color: {t.well_bg}; color: {t.text_primary};
                border: 1px solid {t.card_border}; border-radius: 8px; padding: 6px 8px;
                font-family: 'JetBrains Mono', 'Consolas', monospace; font-size: 12px;
            }}
            QPushButton {{
                background-color: {t.btn_bg}; color: {t.text_primary};
                border: 1px solid {t.card_border}; border-radius: 9px; padding: 7px 14px; font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            QPushButton#primaryBtn {{
                background-color: {t.accent_dark}; color: {t.accent_btn_text}; border: none; font-weight: 700;
            }}
            """
        )

        url = self.controller.ensure_phone_cam_server()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        top_card = QFrame()
        top_card.setObjectName("guideCard")
        top_lay = QHBoxLayout(top_card)
        top_lay.setContentsMargins(14, 14, 14, 14)
        top_lay.setSpacing(16)

        self.qr_lbl = QLabel()
        self.qr_lbl.setFixedSize(170, 170)
        self.qr_lbl.setStyleSheet("background: #FFFFFF; border-radius: 10px; padding: 6px;")
        self.qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_lbl.setPixmap(make_qr_pixmap(url, 158))
        top_lay.addWidget(self.qr_lbl)

        self.live_phone_preview = QLabel("Phone Preview\n(waiting...)")
        self.live_phone_preview.setFixedSize(180, 135)
        self.live_phone_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_phone_preview.setStyleSheet(
            f"background-color: {t.well_bg}; border: 1px solid {t.card_border}; border-radius: 10px;"
            f"color: {t.text_secondary}; font-size: 11px; font-weight: 600;"
        )
        top_lay.addWidget(self.live_phone_preview)

        info_col = QVBoxLayout()
        info_col.setSpacing(8)
        hdr = QLabel("Built-in FaceClock Phone Camera")
        hdr.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {t.text_primary};")
        sub = QLabel(
            "Turn any Android or iPhone into a study camera over your local Wi-Fi — no DroidCam or Play Store app needed."
        )
        sub.setWordWrap(True)
        sub.setStyleSheet(f"font-size: 12px; color: {t.text_secondary};")

        url_row = QHBoxLayout()
        self.url_edit = QLineEdit(url)
        self.url_edit.setReadOnly(True)
        copy_btn = QPushButton("Copy URL")
        copy_btn.clicked.connect(self._copy_url)
        url_row.addWidget(self.url_edit, stretch=1)
        url_row.addWidget(copy_btn)

        self.conn_lbl = QLabel("Status: Waiting for phone browser to connect...")
        self.conn_lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {t.accent_light};")

        info_col.addWidget(hdr)
        info_col.addWidget(sub)
        info_col.addLayout(url_row)
        info_col.addWidget(self.conn_lbl)
        info_col.addStretch()
        top_lay.addLayout(info_col, stretch=1)
        root.addWidget(top_card)

        tabs = QTabWidget()
        tabs.addTab(self._build_phone_tab(), "1. Connect Phone")
        tabs.addTab(self._build_dual_tab(), "2. Dual Camera Setup")
        tabs.addTab(self._build_help_tab(), "3. Troubleshooting")
        root.addWidget(tabs, stretch=1)

        bot_row = QHBoxLayout()
        self.quick_dual_btn = QPushButton("Enable Dual Camera (Webcam + Phone Cam)")
        self.quick_dual_btn.setObjectName("primaryBtn")
        self.quick_dual_btn.clicked.connect(self._enable_dual_with_phone)
        close_btn = QPushButton("Done")
        close_btn.clicked.connect(self.accept)
        bot_row.addWidget(self.quick_dual_btn)
        bot_row.addStretch()
        bot_row.addWidget(close_btn)
        root.addLayout(bot_row)

        self._poll = QTimer(self)
        self._poll.setInterval(120)
        self._poll.timeout.connect(self._refresh_status)
        self._poll.start()
        self._refresh_status()

    def _build_phone_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        txt = QLabel(
            "<b>Step 1:</b> Make sure your phone and PC are on the <b>same Wi-Fi network</b>.<br><br>"
            "<b>Step 2:</b> Scan the QR code above with your phone camera (or type the URL into Chrome / Safari).<br><br>"
            "<b>Step 3:</b> Your phone browser will show a one-time local security prompt because the stream stays "
            "on your private Wi-Fi. Tap <b>Advanced → Proceed</b>.<br><br>"
            "<b>Step 4:</b> Tap <b>Start Camera</b> on your phone, then choose <b>FaceClock Phone Cam</b> in "
            "<i>Preferences → Detection &amp; Camera</i> (or click <b>Enable Dual Camera</b> below)."
        )
        txt.setWordWrap(True)
        txt.setStyleSheet("font-size: 12px; line-height: 1.4;")
        lay.addWidget(txt)
        lay.addStretch()
        return w

    def _build_dual_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        txt = QLabel(
            "<b>Why Dual Camera?</b><br>"
            "• <b>Camera 1 (Main Webcam):</b> Faces you at your laptop/monitor.<br>"
            "• <b>Camera 2 (Phone / Side Cam):</b> Points from the side or toward your desk notebook.<br><br>"
            "<b>How it works:</b><br>"
            "• If <b>either</b> camera sees you studying (even when your head is down writing), your study timer keeps running.<br>"
            "• If <b>either</b> camera spots a phone in your hand, FaceClock pauses automatically.<br>"
            "• Both live previews appear side-by-side in <b>Focus Studio</b>."
        )
        txt.setWordWrap(True)
        txt.setStyleSheet("font-size: 12px; line-height: 1.4;")
        lay.addWidget(txt)
        lay.addStretch()
        return w

    def _build_help_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        txt = QLabel(
            "• <b>Page won't load on phone?</b> Check that both devices are on the same Wi-Fi (not Guest Wi-Fi) "
            "and allow Python / FaceClock through Windows Defender Firewall.<br><br>"
            "• <b>Camera permission blocked in browser?</b> Make sure you opened the <code>https://</code> link, "
            "not <code>http://</code>.<br><br>"
            "• <b>Old Android phone?</b> You can also use an MJPEG app like IP Webcam and paste "
            "<code>http://&lt;phone-ip&gt;:8080/video</code> under <b>Phone IP Camera (MJPEG / RTSP)</b> in Preferences."
        )
        txt.setWordWrap(True)
        txt.setStyleSheet("font-size: 12px; line-height: 1.4;")
        lay.addWidget(txt)
        lay.addStretch()
        return w

    def _copy_url(self) -> None:
        QApplication.clipboard().setText(self.url_edit.text())
        self.conn_lbl.setText("Status: URL copied to clipboard!")

    def _refresh_status(self) -> None:
        from faceclock.core.controller import prescale_for_preview

        frm = self.controller.phone_cam_server.get_latest_frame()
        if frm is not None:
            h, w = frm.shape[:2]
            self.conn_lbl.setText(f"Status: Phone Cam connected ({w}x{h}) — streaming locally!")
            q_img = prescale_for_preview(frm, (180, 135))
            self.live_phone_preview.setPixmap(QPixmap.fromImage(q_img))
        else:
            self.conn_lbl.setText("Status: Waiting for phone browser to tap Start Camera...")
            self.live_phone_preview.setPixmap(QPixmap())
            self.live_phone_preview.setText("Phone Preview\n(waiting...)")

    def _enable_dual_with_phone(self) -> None:
        new_cfg = replace(
            self.controller.config,
            enable_dual_camera=True,
            secondary_camera_source="phone_cam",
        )
        self.controller.apply_config(new_cfg)
        self.config_updated.emit(new_cfg)
        self.accept()
