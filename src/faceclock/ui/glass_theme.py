"""Version 3 design system, 5-theme palettes, QSS builder, and Windows 11 Acrylic helpers."""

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
        win_bg="rgba(9, 13, 22, 245)",
        bg_grad_0="rgba(10, 14, 24, 232)",
        bg_grad_1="rgba(16, 22, 36, 224)",
        bg_grad_2="rgba(8, 12, 20, 240)",
        rail_bg="rgba(13, 18, 30, 220)",
        rail_border="rgba(148, 163, 184, 0.12)",
        nav_active_bg="rgba(56, 189, 248, 0.16)",
        card_top="rgba(22, 30, 48, 228)",
        card_bot="rgba(15, 21, 35, 236)",
        card_border="rgba(148, 163, 184, 0.16)",
        well_bg="rgba(10, 15, 27, 205)",
        well_border="rgba(148, 163, 184, 0.12)",
        text_primary="#F8FAFC",
        text_secondary="#94A3B8",
        btn_bg="rgba(30, 41, 59, 0.85)",
        btn_hover="rgba(51, 65, 85, 0.95)",
        btn_border="rgba(148, 163, 184, 0.22)",
        accent_light="#38BDF8",
        accent_dark="#0284C7",
        accent_hover_light="#7DD3FC",
        accent_hover_dark="#0EA5E9",
        accent_border="rgba(56, 189, 248, 0.48)",
        accent_tint_bg="rgba(56, 189, 248, 0.16)",
        accent_tint_border="rgba(56, 189, 248, 0.36)",
        accent_btn_text="#FFFFFF",
    ),
    "Aurora Forest": UITheme(
        name="Aurora Forest",
        is_dark=True,
        win_bg="rgba(7, 17, 15, 245)",
        bg_grad_0="rgba(8, 20, 17, 232)",
        bg_grad_1="rgba(13, 30, 25, 224)",
        bg_grad_2="rgba(6, 15, 13, 240)",
        rail_bg="rgba(10, 24, 20, 220)",
        rail_border="rgba(52, 211, 153, 0.14)",
        nav_active_bg="rgba(16, 185, 129, 0.18)",
        card_top="rgba(16, 36, 30, 228)",
        card_bot="rgba(11, 25, 21, 236)",
        card_border="rgba(52, 211, 153, 0.18)",
        well_bg="rgba(7, 17, 14, 205)",
        well_border="rgba(52, 211, 153, 0.12)",
        text_primary="#ECFDF5",
        text_secondary="#86EFAC",
        btn_bg="rgba(20, 48, 40, 0.85)",
        btn_hover="rgba(27, 67, 55, 0.95)",
        btn_border="rgba(52, 211, 153, 0.24)",
        accent_light="#34D399",
        accent_dark="#059669",
        accent_hover_light="#6EE7B7",
        accent_hover_dark="#10B981",
        accent_border="rgba(52, 211, 153, 0.50)",
        accent_tint_bg="rgba(16, 185, 129, 0.18)",
        accent_tint_border="rgba(52, 211, 153, 0.36)",
        accent_btn_text="#FFFFFF",
    ),
    "Warm Espresso": UITheme(
        name="Warm Espresso",
        is_dark=True,
        win_bg="rgba(20, 15, 12, 245)",
        bg_grad_0="rgba(24, 18, 14, 232)",
        bg_grad_1="rgba(34, 25, 20, 224)",
        bg_grad_2="rgba(18, 13, 10, 240)",
        rail_bg="rgba(28, 21, 17, 220)",
        rail_border="rgba(251, 191, 36, 0.14)",
        nav_active_bg="rgba(245, 158, 11, 0.18)",
        card_top="rgba(40, 30, 24, 228)",
        card_bot="rgba(28, 21, 17, 236)",
        card_border="rgba(251, 191, 36, 0.18)",
        well_bg="rgba(20, 14, 11, 205)",
        well_border="rgba(251, 191, 36, 0.12)",
        text_primary="#FEF3C7",
        text_secondary="#D6B88D",
        btn_bg="rgba(56, 42, 33, 0.85)",
        btn_hover="rgba(76, 57, 45, 0.95)",
        btn_border="rgba(251, 191, 36, 0.24)",
        accent_light="#FBBF24",
        accent_dark="#D97706",
        accent_hover_light="#FCD34D",
        accent_hover_dark="#F59E0B",
        accent_border="rgba(251, 191, 36, 0.50)",
        accent_tint_bg="rgba(245, 158, 11, 0.18)",
        accent_tint_border="rgba(251, 191, 36, 0.36)",
        accent_btn_text="#FFFFFF",
    ),
    "Nordic Frost (Light)": UITheme(
        name="Nordic Frost (Light)",
        is_dark=False,
        win_bg="rgba(241, 245, 249, 250)",
        bg_grad_0="rgba(248, 250, 252, 245)",
        bg_grad_1="rgba(241, 245, 249, 240)",
        bg_grad_2="rgba(226, 232, 240, 245)",
        rail_bg="rgba(255, 255, 255, 235)",
        rail_border="rgba(15, 23, 42, 0.10)",
        nav_active_bg="rgba(37, 99, 235, 0.12)",
        card_top="rgba(255, 255, 255, 248)",
        card_bot="rgba(248, 250, 252, 248)",
        card_border="rgba(15, 23, 42, 0.11)",
        well_bg="rgba(241, 245, 249, 240)",
        well_border="rgba(15, 23, 42, 0.08)",
        text_primary="#0F172A",
        text_secondary="#475569",
        btn_bg="rgba(241, 245, 249, 0.95)",
        btn_hover="rgba(226, 232, 240, 0.98)",
        btn_border="rgba(15, 23, 42, 0.14)",
        accent_light="#2563EB",
        accent_dark="#1D4ED8",
        accent_hover_light="#3B82F6",
        accent_hover_dark="#2563EB",
        accent_border="rgba(37, 99, 235, 0.45)",
        accent_tint_bg="rgba(37, 99, 235, 0.12)",
        accent_tint_border="rgba(37, 99, 235, 0.30)",
        accent_btn_text="#FFFFFF",
    ),
    "Obsidian Rose": UITheme(
        name="Obsidian Rose",
        is_dark=True,
        win_bg="rgba(17, 11, 18, 245)",
        bg_grad_0="rgba(20, 13, 22, 232)",
        bg_grad_1="rgba(30, 18, 32, 224)",
        bg_grad_2="rgba(14, 9, 15, 240)",
        rail_bg="rgba(24, 15, 26, 220)",
        rail_border="rgba(244, 114, 182, 0.14)",
        nav_active_bg="rgba(236, 72, 153, 0.18)",
        card_top="rgba(34, 21, 36, 228)",
        card_bot="rgba(23, 14, 25, 236)",
        card_border="rgba(244, 114, 182, 0.18)",
        well_bg="rgba(17, 10, 18, 205)",
        well_border="rgba(244, 114, 182, 0.12)",
        text_primary="#FDF2F8",
        text_secondary="#F9A8D4",
        btn_bg="rgba(49, 30, 52, 0.85)",
        btn_hover="rgba(68, 41, 72, 0.95)",
        btn_border="rgba(244, 114, 182, 0.24)",
        accent_light="#F472B6",
        accent_dark="#DB2777",
        accent_hover_light="#F9A8D4",
        accent_hover_dark="#EC4899",
        accent_border="rgba(244, 114, 182, 0.50)",
        accent_tint_bg="rgba(244, 114, 182, 0.18)",
        accent_tint_border="rgba(244, 114, 182, 0.36)",
        accent_btn_text="#FFFFFF",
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
    """Build the FaceClock Version 3 Studio stylesheet for the given theme."""
    t = get_theme(theme_name)
    disabled_fg = "rgba(148, 163, 184, 0.50)" if t.is_dark else "rgba(100, 116, 139, 0.55)"
    disabled_bg = "rgba(255, 255, 255, 0.03)" if t.is_dark else "rgba(15, 23, 42, 0.04)"
    disabled_bd = "rgba(255, 255, 255, 0.06)" if t.is_dark else "rgba(15, 23, 42, 0.08)"
    return f"""
QMainWindow, QDialog {{
    background-color: {t.win_bg};
    color: {t.text_primary};
    font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;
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
QFrame#stageSurface, QFrame#sectionCard {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 {t.card_top},
        stop:1 {t.card_bot}
    );
    border: 1px solid {t.card_border};
    border-radius: 16px;
}}
QFrame#glassWell {{
    background-color: {t.well_bg};
    border: 1px solid {t.well_border};
    border-radius: 12px;
}}
QLabel {{
    color: {t.text_primary};
    background: transparent;
    border: none;
}}
QPushButton {{
    background-color: {t.btn_bg};
    color: {t.text_primary};
    border: 1px solid {t.btn_border};
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {t.btn_hover};
    border-color: {t.accent_border};
}}
QPushButton:disabled {{
    color: {disabled_fg};
    background-color: {disabled_bg};
    border-color: {disabled_bd};
}}
QPushButton#primaryBtn {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 {t.accent_dark},
        stop:1 {t.accent_light}
    );
    color: {t.accent_btn_text};
    border: none;
    font-weight: 700;
}}
QPushButton#primaryBtn:hover {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 {t.accent_hover_dark},
        stop:1 {t.accent_hover_light}
    );
}}
QPushButton#primaryBtn:disabled {{
    color: {disabled_fg};
    background: {disabled_bg};
    border: 1px solid {disabled_bd};
}}
QPushButton#navBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 9px 12px;
    text-align: left;
    color: {t.text_secondary};
    font-size: 13px;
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
QPushButton#recoveryBtn {{
    background-color: {t.accent_tint_bg};
    color: {t.accent_light};
    border: 1px solid {t.accent_tint_border};
    border-radius: 9px;
    padding: 5px 12px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#recoveryBtn:hover {{
    background-color: {t.accent_dark};
    color: {t.accent_btn_text};
}}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {{
    background-color: {t.well_bg};
    color: {t.text_primary};
    border: 1px solid {t.card_border};
    border-radius: 9px;
    padding: 6px 10px;
    font-size: 12px;
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{
    border-color: {t.accent_light};
}}
QComboBox QAbstractItemView {{
    background-color: {t.card_bot};
    color: {t.text_primary};
    selection-background-color: {t.accent_dark};
    selection-color: #FFFFFF;
    border: 1px solid {t.card_border};
}}
QCheckBox {{
    color: {t.text_primary};
    font-size: 12px;
    font-weight: 600;
    spacing: 8px;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid {t.btn_border};
    background-color: {t.well_bg};
}}
QCheckBox::indicator:checked {{
    background-color: {t.accent_dark};
    border-color: {t.accent_light};
}}
QTabWidget::pane {{
    background: transparent;
    border: none;
}}
QTabBar::tab {{
    background-color: {t.btn_bg};
    color: {t.text_secondary};
    padding: 8px 16px;
    border-radius: 9px;
    margin-right: 6px;
    font-size: 12px;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    background-color: {t.nav_active_bg};
    color: {t.accent_light};
    border: 1px solid {t.accent_tint_border};
}}
QProgressBar {{
    background-color: {t.well_bg};
    border: 1px solid {t.well_border};
    border-radius: 5px;
    height: 8px;
}}
QProgressBar::chunk {{
    background-color: {t.accent_light};
    border-radius: 4px;
}}
QListWidget {{
    background-color: {t.well_bg};
    border: 1px solid {t.well_border};
    border-radius: 12px;
    color: {t.text_primary};
    outline: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 7px;
}}
QScrollBar::handle:vertical {{
    background: {t.btn_border};
    border-radius: 3px;
    min-height: 24px;
}}
"""


def build_main_qss(theme_name: str) -> str:
    """Backward-compatible alias for build_studio_qss."""
    return build_studio_qss(theme_name)
