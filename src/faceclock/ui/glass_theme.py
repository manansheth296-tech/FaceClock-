"""Shared Liquid Glass QSS tokens, accent palettes, and Windows 11 DWM Acrylic helper."""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class AccentPalette:
    """Color tokens for a selectable Liquid Glass accent theme."""

    name: str
    light: str
    dark: str
    hover_light: str
    hover_dark: str
    border: str
    tint_bg: str
    tint_border: str
    btn_text: str


ACCENT_THEMES: dict[str, AccentPalette] = {
    "Arctic Blue": AccentPalette(
        name="Arctic Blue",
        light="#38BDF8",
        dark="#0284C7",
        hover_light="#7DD3FC",
        hover_dark="#0EA5E9",
        border="rgba(186, 230, 253, 0.55)",
        tint_bg="rgba(56, 189, 248, 0.14)",
        tint_border="rgba(56, 189, 248, 0.32)",
        btn_text="#082F49",
    ),
    "Emerald Mint": AccentPalette(
        name="Emerald Mint",
        light="#34D399",
        dark="#059669",
        hover_light="#6EE7B7",
        hover_dark="#10B981",
        border="rgba(167, 243, 208, 0.55)",
        tint_bg="rgba(52, 211, 153, 0.14)",
        tint_border="rgba(52, 211, 153, 0.32)",
        btn_text="#022C22",
    ),
    "Warm Amber": AccentPalette(
        name="Warm Amber",
        light="#FBBF24",
        dark="#D97706",
        hover_light="#FCD34D",
        hover_dark="#F59E0B",
        border="rgba(253, 230, 138, 0.55)",
        tint_bg="rgba(251, 191, 36, 0.14)",
        tint_border="rgba(251, 191, 36, 0.32)",
        btn_text="#451A03",
    ),
    "Cobalt Indigo": AccentPalette(
        name="Cobalt Indigo",
        light="#818CF8",
        dark="#4F46E5",
        hover_light="#A5B4FC",
        hover_dark="#6366F1",
        border="rgba(199, 210, 254, 0.55)",
        tint_bg="rgba(129, 140, 248, 0.15)",
        tint_border="rgba(129, 140, 248, 0.34)",
        btn_text="#1E1B4B",
    ),
    "Rose Coral": AccentPalette(
        name="Rose Coral",
        light="#FB7185",
        dark="#E11D48",
        hover_light="#FDA4AF",
        hover_dark="#F43F5E",
        border="rgba(254, 205, 211, 0.55)",
        tint_bg="rgba(251, 113, 133, 0.15)",
        tint_border="rgba(251, 113, 133, 0.34)",
        btn_text="#4C0519",
    ),
}


def get_accent(name: str) -> AccentPalette:
    """Return the selected AccentPalette, defaulting to Arctic Blue."""
    return ACCENT_THEMES.get(name, ACCENT_THEMES["Arctic Blue"])


def enable_windows_acrylic(hwnd: int) -> None:
    """Enable Windows 11 DWM Acrylic/Transient backdrop on a window if supported."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi  # type: ignore[attr-defined]
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        backdrop = ctypes.c_int(3)
        dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
    except Exception:
        pass


def build_main_qss(accent_name: str) -> str:
    """Build the MainWindow Liquid Glass stylesheet for the given accent palette."""
    a = get_accent(accent_name)
    return f"""
QMainWindow {{
    background-color: rgba(16, 20, 28, 225);
    color: #F1F5F9;
    font-family: 'Segoe UI', sans-serif;
}}
QWidget#centralGlass {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(22, 27, 38, 228),
        stop:0.55 rgba(16, 20, 28, 232),
        stop:1 rgba(18, 26, 36, 228)
    );
}}
QFrame#glassCard {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255, 255, 255, 0.085),
        stop:1 rgba(255, 255, 255, 0.035)
    );
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 18px;
}}
QFrame#glassWell {{
    background-color: rgba(8, 11, 17, 0.58);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 12px;
}}
QCheckBox {{
    color: #CBD5E1;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}
QPushButton {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255, 255, 255, 0.11),
        stop:1 rgba(255, 255, 255, 0.05)
    );
    color: #F1F5F9;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 12px;
    padding: 9px 14px;
    font-weight: 600;
    font-size: 12px;
}}
QPushButton:hover {{
    background: rgba(255, 255, 255, 0.16);
    border-color: rgba(255, 255, 255, 0.28);
}}
QPushButton:disabled {{
    color: rgba(148, 163, 184, 0.45);
    background: rgba(255, 255, 255, 0.03);
    border-color: rgba(255, 255, 255, 0.06);
}}
QPushButton#primaryBtn {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 {a.light},
        stop:1 {a.dark}
    );
    color: {a.btn_text};
    border: 1px solid {a.border};
    font-weight: 700;
}}
QPushButton#primaryBtn:hover {{
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 {a.hover_light},
        stop:1 {a.hover_dark}
    );
}}
QPushButton#primaryBtn:disabled {{
    background: rgba(255, 255, 255, 0.04);
    color: rgba(148, 163, 184, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.06);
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
    background: rgba(255, 255, 255, 0.04);
    color: rgba(148, 163, 184, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.06);
}}
"""


LIQUID_GLASS_MAIN_QSS = build_main_qss("Arctic Blue")
