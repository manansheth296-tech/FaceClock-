"""Theme palette definitions and Windows 11 DWM Acrylic helpers for FaceClock Studio."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
import sys


@dataclass(frozen=True)
class UITheme:
    """Complete window, rail, surface, text, and accent palette for a UI theme."""

    name: str
    is_dark: bool
    win_bg: str
    bg_grad_0: str
    bg_grad_1: str
    bg_grad_2: str
    rail_bg: str
    rail_border: str
    nav_active_bg: str
    card_top: str
    card_bot: str
    card_border: str
    well_bg: str
    well_border: str
    text_primary: str
    text_secondary: str
    btn_bg: str
    btn_hover: str
    btn_border: str
    accent_light: str
    accent_dark: str
    accent_hover_light: str
    accent_hover_dark: str
    accent_border: str
    accent_tint_bg: str
    accent_tint_border: str
    accent_btn_text: str


THEMES: dict[str, UITheme] = {
    "Midnight Glass": UITheme(
        name="Midnight Glass",
        is_dark=True,
        win_bg="rgba(11, 15, 23, 240)",
        bg_grad_0="rgba(12, 16, 26, 224)",
        bg_grad_1="rgba(18, 24, 38, 214)",
        bg_grad_2="rgba(10, 14, 22, 232)",
        rail_bg="rgba(16, 21, 33, 185)",
        rail_border="rgba(255, 255, 255, 0.08)",
        nav_active_bg="rgba(56, 189, 248, 0.16)",
        card_top="rgba(28, 36, 52, 172)",
        card_bot="rgba(18, 24, 36, 184)",
        card_border="rgba(255, 255, 255, 0.11)",
        well_bg="rgba(8, 12, 20, 128)",
        well_border="rgba(255, 255, 255, 0.08)",
        text_primary="#F1F5F9",
        text_secondary="#94A3B8",
        btn_bg="rgba(255, 255, 255, 0.07)",
        btn_hover="rgba(255, 255, 255, 0.14)",
        btn_border="rgba(255, 255, 255, 0.12)",
        accent_light="#38BDF8",
        accent_dark="#0284C7",
        accent_hover_light="#7DD3FC",
        accent_hover_dark="#0EA5E9",
        accent_border="rgba(125, 211, 252, 0.55)",
        accent_tint_bg="rgba(56, 189, 248, 0.15)",
        accent_tint_border="rgba(56, 189, 248, 0.36)",
        accent_btn_text="#041928",
    ),
    "Aurora Forest": UITheme(
        name="Aurora Forest",
        is_dark=True,
        win_bg="rgba(10, 20, 18, 240)",
        bg_grad_0="rgba(10, 22, 19, 226)",
        bg_grad_1="rgba(16, 33, 29, 214)",
        bg_grad_2="rgba(9, 18, 16, 232)",
        rail_bg="rgba(12, 26, 22, 188)",
        rail_border="rgba(167, 243, 208, 0.10)",
        nav_active_bg="rgba(52, 211, 153, 0.16)",
        card_top="rgba(22, 42, 37, 174)",
        card_bot="rgba(13, 26, 23, 186)",
        card_border="rgba(167, 243, 208, 0.14)",
        well_bg="rgba(7, 16, 14, 130)",
        well_border="rgba(167, 243, 208, 0.10)",
        text_primary="#ECFDF5",
        text_secondary="#86B6A7",
        btn_bg="rgba(167, 243, 208, 0.08)",
        btn_hover="rgba(167, 243, 208, 0.16)",
        btn_border="rgba(167, 243, 208, 0.16)",
        accent_light="#34D399",
        accent_dark="#059669",
        accent_hover_light="#6EE7B7",
        accent_hover_dark="#10B981",
        accent_border="rgba(110, 231, 183, 0.55)",
        accent_tint_bg="rgba(52, 211, 153, 0.15)",
        accent_tint_border="rgba(52, 211, 153, 0.36)",
        accent_btn_text="#032217",
    ),
    "Warm Espresso": UITheme(
        name="Warm Espresso",
        is_dark=True,
        win_bg="rgba(22, 17, 15, 240)",
        bg_grad_0="rgba(24, 18, 15, 226)",
        bg_grad_1="rgba(34, 26, 21, 214)",
        bg_grad_2="rgba(19, 14, 12, 232)",
        rail_bg="rgba(28, 21, 18, 188)",
        rail_border="rgba(253, 230, 138, 0.10)",
        nav_active_bg="rgba(245, 158, 11, 0.18)",
        card_top="rgba(46, 35, 28, 174)",
        card_bot="rgba(28, 21, 17, 186)",
        card_border="rgba(253, 230, 138, 0.14)",
        well_bg="rgba(16, 11, 9, 132)",
        well_border="rgba(253, 230, 138, 0.10)",
        text_primary="#FEF3C7",
        text_secondary="#C2A88B",
        btn_bg="rgba(253, 230, 138, 0.08)",
        btn_hover="rgba(253, 230, 138, 0.16)",
        btn_border="rgba(253, 230, 138, 0.16)",
        accent_light="#FBBF24",
        accent_dark="#D97706",
        accent_hover_light="#FCD34D",
        accent_hover_dark="#F59E0B",
        accent_border="rgba(252, 211, 77, 0.55)",
        accent_tint_bg="rgba(245, 158, 11, 0.16)",
        accent_tint_border="rgba(251, 191, 36, 0.36)",
        accent_btn_text="#241403",
    ),
    "Nordic Frost (Light)": UITheme(
        name="Nordic Frost (Light)",
        is_dark=False,
        win_bg="rgba(241, 245, 251, 245)",
        bg_grad_0="rgba(244, 247, 252, 238)",
        bg_grad_1="rgba(232, 239, 249, 230)",
        bg_grad_2="rgba(225, 233, 246, 238)",
        rail_bg="rgba(255, 255, 255, 195)",
        rail_border="rgba(15, 23, 42, 0.08)",
        nav_active_bg="rgba(37, 99, 235, 0.12)",
        card_top="rgba(255, 255, 255, 220)",
        card_bot="rgba(248, 250, 253, 224)",
        card_border="rgba(15, 23, 42, 0.10)",
        well_bg="rgba(226, 232, 240, 148)",
        well_border="rgba(15, 23, 42, 0.08)",
        text_primary="#0F172A",
        text_secondary="#475569",
        btn_bg="rgba(15, 23, 42, 0.05)",
        btn_hover="rgba(15, 23, 42, 0.10)",
        btn_border="rgba(15, 23, 42, 0.12)",
        accent_light="#2563EB",
        accent_dark="#1D4ED8",
        accent_hover_light="#3B82F6",
        accent_hover_dark="#2563EB",
        accent_border="rgba(37, 99, 235, 0.45)",
        accent_tint_bg="rgba(37, 99, 235, 0.11)",
        accent_tint_border="rgba(37, 99, 235, 0.28)",
        accent_btn_text="#FFFFFF",
    ),
    "Obsidian Rose": UITheme(
        name="Obsidian Rose",
        is_dark=True,
        win_bg="rgba(20, 14, 22, 240)",
        bg_grad_0="rgba(22, 15, 24, 226)",
        bg_grad_1="rgba(32, 21, 36, 214)",
        bg_grad_2="rgba(17, 12, 19, 232)",
        rail_bg="rgba(26, 18, 29, 188)",
        rail_border="rgba(251, 207, 232, 0.10)",
        nav_active_bg="rgba(244, 114, 182, 0.16)",
        card_top="rgba(43, 29, 48, 174)",
        card_bot="rgba(26, 18, 30, 186)",
        card_border="rgba(251, 207, 232, 0.14)",
        well_bg="rgba(14, 9, 16, 132)",
        well_border="rgba(251, 207, 232, 0.10)",
        text_primary="#FDF2F8",
        text_secondary="#C4A6B8",
        btn_bg="rgba(251, 207, 232, 0.08)",
        btn_hover="rgba(251, 207, 232, 0.16)",
        btn_border="rgba(251, 207, 232, 0.16)",
        accent_light="#F472B6",
        accent_dark="#DB2777",
        accent_hover_light="#F9A8D4",
        accent_hover_dark="#EC4899",
        accent_border="rgba(249, 168, 212, 0.55)",
        accent_tint_bg="rgba(244, 114, 182, 0.16)",
        accent_tint_border="rgba(244, 114, 182, 0.36)",
        accent_btn_text="#2D071B",
    ),
}


def get_theme(name: str) -> UITheme:
    """Return the selected UITheme, defaulting to Midnight Glass."""
    return THEMES.get(name, THEMES["Midnight Glass"])


def enable_windows_acrylic(hwnd: int, is_dark: bool = True) -> None:
    """Enable Windows 11 DWM Acrylic/Transient backdrop on a window if supported."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi  # type: ignore[attr-defined]
        dark = ctypes.c_int(1 if is_dark else 0)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        backdrop = ctypes.c_int(3)
        dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
    except Exception:
        pass


def build_studio_qss(theme_name: str) -> str:
    """Build the FaceClock Studio stylesheet for the given theme."""
    t = get_theme(theme_name)
    disabled_fg = "rgba(148, 163, 184, 0.50)" if t.is_dark else "rgba(100, 116, 139, 0.55)"
    disabled_bg = "rgba(255, 255, 255, 0.03)" if t.is_dark else "rgba(15, 23, 42, 0.04)"
    disabled_bd = "rgba(255, 255, 255, 0.06)" if t.is_dark else "rgba(15, 23, 42, 0.08)"
    return f"""
QMainWindow {{
    background-color: {t.win_bg};
    color: {t.text_primary};
    font-family: 'Segoe UI', sans-serif;
}}
QWidget#studioRoot {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 {t.bg_grad_0},
        stop:0.55 {t.bg_grad_1},
        stop:1 {t.bg_grad_2}
    );
}}
QFrame#navRail {{
    background-color: {t.rail_bg};
    border-right: 1px solid {t.rail_border};
}}
QFrame#stageSurface {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 {t.card_top},
        stop:1 {t.card_bot}
    );
    border: 1px solid {t.card_border};
    border-radius: 18px;
}}
QFrame#glassWell {{
    background-color: {t.well_bg};
    border: none;
    border-radius: 12px;
}}
QPushButton#navBtn {{
    text-align: left;
    background: transparent;
    color: {t.text_secondary};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#navBtn:hover {{
    background-color: {t.btn_bg};
    color: {t.text_primary};
}}
QPushButton#navBtn[active="true"] {{
    background-color: {t.nav_active_bg};
    color: {t.accent_light};
    border: 1px solid {t.accent_tint_border};
    font-weight: 700;
}}
QLabel {{
    color: {t.text_primary};
    background: transparent;
}}
QCheckBox {{
    color: {t.text_secondary};
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {t.card_border};
    background-color: {t.well_bg};
}}
QCheckBox::indicator:checked {{
    background-color: {t.accent_dark};
    border-color: {t.accent_border};
}}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {{
    background-color: {t.btn_bg};
    color: {t.text_primary};
    border: 1px solid {t.btn_border};
    border-radius: 10px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    background-color: {t.btn_hover};
    border-color: {t.accent_tint_border};
}}
QComboBox::drop-down {{
    border: none;
    width: 18px;
}}
QComboBox QAbstractItemView {{
    background-color: {t.win_bg};
    color: {t.text_primary};
    border: 1px solid {t.card_border};
    selection-background-color: {t.accent_tint_bg};
    selection-color: {t.text_primary};
}}
QPushButton {{
    background-color: {t.btn_bg};
    color: {t.text_primary};
    border: 1px solid {t.btn_border};
    border-radius: 11px;
    padding: 8px 14px;
    font-weight: 600;
    font-size: 12px;
}}
QPushButton:hover {{
    background-color: {t.btn_hover};
    border-color: {t.accent_tint_border};
}}
QPushButton:disabled {{
    color: {disabled_fg};
    background-color: {disabled_bg};
    border-color: {disabled_bd};
}}
QPushButton#primaryBtn {{
    background-color: {t.accent_dark};
    color: {t.accent_btn_text};
    border: 1px solid {t.accent_border};
    font-weight: 700;
}}
QPushButton#primaryBtn:hover {{
    background-color: {t.accent_hover_dark};
}}
QPushButton#primaryBtn:disabled {{
    background-color: {disabled_bg};
    color: {disabled_fg};
    border: 1px solid {disabled_bd};
}}
QTabWidget::pane {{
    background-color: {t.card_top};
    border: 1px solid {t.card_border};
    border-radius: 14px;
}}
QTabBar::tab {{
    background-color: {t.well_bg};
    color: {t.text_secondary};
    padding: 8px 16px;
    border-top-left-radius: 9px;
    border-top-right-radius: 9px;
    margin-right: 4px;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    background-color: {t.accent_tint_bg};
    color: {t.accent_light};
    border: 1px solid {t.accent_tint_border};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {t.well_bg};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent_light};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {t.text_primary};
    border: 2px solid {t.accent_light};
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}}
"""


def build_main_qss(theme_name: str) -> str:
    """Backward-compatible alias for build_studio_qss."""
    return build_studio_qss(theme_name)
