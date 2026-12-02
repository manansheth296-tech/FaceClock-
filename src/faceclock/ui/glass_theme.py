"""Shared Liquid Glass full themes and Windows 11 DWM Acrylic backdrop helper."""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class UITheme:
    """Complete Liquid Glass theme (surfaces, text, borders, and matching accent)."""

    name: str
    is_dark: bool
    win_bg: str
    bg_grad_0: str
    bg_grad_1: str
    bg_grad_2: str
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
        win_bg="rgba(14, 18, 28, 226)",
        bg_grad_0="rgba(22, 28, 42, 228)",
        bg_grad_1="rgba(14, 18, 28, 232)",
        bg_grad_2="rgba(16, 26, 38, 228)",
        card_top="rgba(255, 255, 255, 0.085)",
        card_bot="rgba(255, 255, 255, 0.035)",
        card_border="rgba(255, 255, 255, 0.14)",
        well_bg="rgba(8, 11, 17, 0.60)",
        well_border="rgba(255, 255, 255, 0.09)",
        text_primary="#F1F5F9",
        text_secondary="#94A3B8",
        btn_bg="rgba(255, 255, 255, 0.09)",
        btn_hover="rgba(255, 255, 255, 0.16)",
        btn_border="rgba(255, 255, 255, 0.16)",
        accent_light="#38BDF8",
        accent_dark="#0284C7",
        accent_hover_light="#7DD3FC",
        accent_hover_dark="#0EA5E9",
        accent_border="rgba(186, 230, 253, 0.55)",
        accent_tint_bg="rgba(56, 189, 248, 0.14)",
        accent_tint_border="rgba(56, 189, 248, 0.34)",
        accent_btn_text="#082F49",
    ),
    "Aurora Forest": UITheme(
        name="Aurora Forest",
        is_dark=True,
        win_bg="rgba(11, 22, 18, 228)",
        bg_grad_0="rgba(14, 34, 28, 230)",
        bg_grad_1="rgba(10, 20, 17, 234)",
        bg_grad_2="rgba(16, 30, 24, 230)",
        card_top="rgba(167, 243, 208, 0.08)",
        card_bot="rgba(16, 185, 129, 0.03)",
        card_border="rgba(167, 243, 208, 0.16)",
        well_bg="rgba(6, 14, 11, 0.62)",
        well_border="rgba(167, 243, 208, 0.10)",
        text_primary="#ECFDF5",
        text_secondary="#9CA3AF",
        btn_bg="rgba(255, 255, 255, 0.08)",
        btn_hover="rgba(167, 243, 208, 0.14)",
        btn_border="rgba(167, 243, 208, 0.18)",
        accent_light="#34D399",
        accent_dark="#059669",
        accent_hover_light="#6EE7B7",
        accent_hover_dark="#10B981",
        accent_border="rgba(167, 243, 208, 0.55)",
        accent_tint_bg="rgba(52, 211, 153, 0.14)",
        accent_tint_border="rgba(52, 211, 153, 0.34)",
        accent_btn_text="#022C22",
    ),
    "Warm Espresso": UITheme(
        name="Warm Espresso",
        is_dark=True,
        win_bg="rgba(24, 20, 17, 230)",
        bg_grad_0="rgba(36, 28, 22, 232)",
        bg_grad_1="rgba(22, 18, 15, 234)",
        bg_grad_2="rgba(30, 24, 18, 232)",
        card_top="rgba(253, 230, 138, 0.08)",
        card_bot="rgba(217, 119, 6, 0.03)",
        card_border="rgba(253, 230, 138, 0.16)",
        well_bg="rgba(14, 11, 9, 0.62)",
        well_border="rgba(253, 230, 138, 0.10)",
        text_primary="#FEF3C7",
        text_secondary="#A8A29E",
        btn_bg="rgba(255, 255, 255, 0.08)",
        btn_hover="rgba(253, 230, 138, 0.14)",
        btn_border="rgba(253, 230, 138, 0.18)",
        accent_light="#FBBF24",
        accent_dark="#D97706",
        accent_hover_light="#FCD34D",
        accent_hover_dark="#F59E0B",
        accent_border="rgba(253, 230, 138, 0.55)",
        accent_tint_bg="rgba(251, 191, 36, 0.14)",
        accent_tint_border="rgba(251, 191, 36, 0.34)",
        accent_btn_text="#451A03",
    ),
    "Nordic Frost (Light)": UITheme(
        name="Nordic Frost (Light)",
        is_dark=False,
        win_bg="rgba(236, 242, 248, 238)",
        bg_grad_0="rgba(245, 248, 252, 242)",
        bg_grad_1="rgba(232, 239, 247, 244)",
        bg_grad_2="rgba(238, 244, 250, 242)",
        card_top="rgba(255, 255, 255, 0.86)",
        card_bot="rgba(255, 255, 255, 0.68)",
        card_border="rgba(15, 23, 42, 0.12)",
        well_bg="rgba(241, 245, 249, 0.85)",
        well_border="rgba(15, 23, 42, 0.09)",
        text_primary="#0F172A",
        text_secondary="#475569",
        btn_bg="rgba(255, 255, 255, 0.82)",
        btn_hover="rgba(241, 245, 249, 0.95)",
        btn_border="rgba(15, 23, 42, 0.14)",
        accent_light="#2563EB",
        accent_dark="#1D4ED8",
        accent_hover_light="#3B82F6",
        accent_hover_dark="#2563EB",
        accent_border="rgba(37, 99, 235, 0.45)",
        accent_tint_bg="rgba(37, 99, 235, 0.10)",
        accent_tint_border="rgba(37, 99, 235, 0.28)",
        accent_btn_text="#FFFFFF",
    ),
    "Obsidian Rose": UITheme(
        name="Obsidian Rose",
        is_dark=True,
        win_bg="rgba(22, 16, 24, 228)",
        bg_grad_0="rgba(34, 22, 36, 230)",
        bg_grad_1="rgba(20, 15, 22, 234)",
        bg_grad_2="rgba(28, 18, 28, 230)",
        card_top="rgba(254, 205, 211, 0.08)",
        card_bot="rgba(244, 63, 94, 0.03)",
        card_border="rgba(254, 205, 211, 0.16)",
        well_bg="rgba(12, 8, 14, 0.62)",
        well_border="rgba(254, 205, 211, 0.10)",
        text_primary="#FFF1F2",
        text_secondary="#A1A1AA",
        btn_bg="rgba(255, 255, 255, 0.08)",
        btn_hover="rgba(254, 205, 211, 0.14)",
        btn_border="rgba(254, 205, 211, 0.18)",
        accent_light="#FB7185",
        accent_dark="#E11D48",
        accent_hover_light="#FDA4AF",
        accent_hover_dark="#F43F5E",
        accent_border="rgba(254, 205, 211, 0.55)",
        accent_tint_bg="rgba(251, 113, 133, 0.15)",
        accent_tint_border="rgba(251, 113, 133, 0.34)",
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


def build_main_qss(theme_name: str) -> str:
    """Build the MainWindow Liquid Glass stylesheet for the given theme."""
    t = get_theme(theme_name)
    disabled_fg = "rgba(148, 163, 184, 0.45)" if t.is_dark else "rgba(100, 116, 139, 0.50)"
    disabled_bg = "rgba(255, 255, 255, 0.03)" if t.is_dark else "rgba(15, 23, 42, 0.04)"
    disabled_bd = "rgba(255, 255, 255, 0.06)" if t.is_dark else "rgba(15, 23, 42, 0.08)"
    return f"""
QMainWindow {{
    background-color: {t.win_bg};
    color: {t.text_primary};
    font-family: 'Segoe UI', sans-serif;
}}
QWidget#centralGlass {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 {t.bg_grad_0},
        stop:0.55 {t.bg_grad_1},
        stop:1 {t.bg_grad_2}
    );
}}
QFrame#glassCard {{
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
QComboBox {{
    background-color: {t.btn_bg};
    color: {t.text_primary};
    border: 1px solid {t.btn_border};
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QComboBox:hover {{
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
QCheckBox {{
    color: {t.text_secondary};
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}
QPushButton {{
    background: {t.btn_bg};
    color: {t.text_primary};
    border: 1px solid {t.btn_border};
    border-radius: 12px;
    padding: 9px 14px;
    font-weight: 600;
    font-size: 12px;
}}
QPushButton:hover {{
    background: {t.btn_hover};
    border-color: {t.accent_tint_border};
}}
QPushButton:disabled {{
    color: {disabled_fg};
    background: {disabled_bg};
    border-color: {disabled_bd};
}}
QPushButton#primaryBtn {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 {t.accent_light},
        stop:1 {t.accent_dark}
    );
    color: {t.accent_btn_text};
    border: 1px solid {t.accent_border};
    font-weight: 700;
}}
QPushButton#primaryBtn:hover {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 {t.accent_hover_light},
        stop:1 {t.accent_hover_dark}
    );
}}
QPushButton#primaryBtn:disabled {{
    background: {disabled_bg};
    color: {disabled_fg};
    border: 1px solid {disabled_bd};
}}
QPushButton#blueBtn {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 #93C5FD,
        stop:1 #3B82F6
    );
    color: #081A3B;
    border: 1px solid rgba(191, 219, 254, 0.6);
    font-weight: 700;
}}
QPushButton#blueBtn:hover {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 #BFDBFE,
        stop:1 #60A5FA
    );
}}
QPushButton#blueBtn:disabled {{
    background: {disabled_bg};
    color: {disabled_fg};
    border: 1px solid {disabled_bd};
}}
"""
