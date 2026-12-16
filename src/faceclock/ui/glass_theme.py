"""Cockpit Instrument Design System: flat matte tokens, QSS, and 2px/4px geometry."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UITheme:
    """Flat, high-contrast instrument palette (no gradients, no glassmorphism, no purple)."""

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
        win_bg="#0E1012",
        bg_grad_0="#0E1012",
        bg_grad_1="#0E1012",
        bg_grad_2="#0E1012",
        rail_bg="#121418",
        rail_border="#262B33",
        nav_active_bg="rgba(255, 85, 0, 0.14)",
        card_top="#15181C",
        card_bot="#15181C",
        card_border="#262B33",
        well_bg="#1B1F24",
        well_border="#262B33",
        text_primary="#F2F4F7",
        text_secondary="#8B949E",
        btn_bg="#1B1F24",
        btn_hover="#252A31",
        btn_border="#363D48",
        accent_light="#FF5500",
        accent_dark="#FF5500",
        accent_hover_light="#FF6E26",
        accent_hover_dark="#FF6E26",
        accent_border="#FF5500",
        accent_tint_bg="rgba(255, 85, 0, 0.14)",
        accent_tint_border="rgba(255, 85, 0, 0.45)",
        accent_btn_text="#0E1012",
    ),
    "Aurora Forest": UITheme(
        name="Aurora Forest",
        is_dark=True,
        win_bg="#0B0F0D",
        bg_grad_0="#0B0F0D",
        bg_grad_1="#0B0F0D",
        bg_grad_2="#0B0F0D",
        rail_bg="#101512",
        rail_border="#222D27",
        nav_active_bg="rgba(16, 185, 129, 0.14)",
        card_top="#131916",
        card_bot="#131916",
        card_border="#222D27",
        well_bg="#19211D",
        well_border="#222D27",
        text_primary="#EEF2F0",
        text_secondary="#86998F",
        btn_bg="#19211D",
        btn_hover="#222D27",
        btn_border="#314138",
        accent_light="#10B981",
        accent_dark="#10B981",
        accent_hover_light="#34D399",
        accent_hover_dark="#34D399",
        accent_border="#10B981",
        accent_tint_bg="rgba(16, 185, 129, 0.14)",
        accent_tint_border="rgba(16, 185, 129, 0.45)",
        accent_btn_text="#0B0F0D",
    ),
    "Warm Espresso": UITheme(
        name="Warm Espresso",
        is_dark=True,
        win_bg="#12100E",
        bg_grad_0="#12100E",
        bg_grad_1="#12100E",
        bg_grad_2="#12100E",
        rail_bg="#171412",
        rail_border="#2C2621",
        nav_active_bg="rgba(245, 158, 11, 0.14)",
        card_top="#1B1815",
        card_bot="#1B1815",
        card_border="#2C2621",
        well_bg="#231F1B",
        well_border="#2C2621",
        text_primary="#F4F1ED",
        text_secondary="#A69B8F",
        btn_bg="#231F1B",
        btn_hover="#2E2924",
        btn_border="#3F3730",
        accent_light="#F59E0B",
        accent_dark="#F59E0B",
        accent_hover_light="#FBBF24",
        accent_hover_dark="#FBBF24",
        accent_border="#F59E0B",
        accent_tint_bg="rgba(245, 158, 11, 0.14)",
        accent_tint_border="rgba(245, 158, 11, 0.45)",
        accent_btn_text="#12100E",
    ),
    "Nordic Frost (Light)": UITheme(
        name="Nordic Frost (Light)",
        is_dark=False,
        win_bg="#F1F3F5",
        bg_grad_0="#F1F3F5",
        bg_grad_1="#F1F3F5",
        bg_grad_2="#F1F3F5",
        rail_bg="#E8EBEE",
        rail_border="#D0D5DD",
        nav_active_bg="rgba(255, 85, 0, 0.12)",
        card_top="#FFFFFF",
        card_bot="#FFFFFF",
        card_border="#D0D5DD",
        well_bg="#F6F7F9",
        well_border="#D0D5DD",
        text_primary="#111315",
        text_secondary="#5A6370",
        btn_bg="#F6F7F9",
        btn_hover="#E8EBEE",
        btn_border="#C4CAD4",
        accent_light="#FF5500",
        accent_dark="#FF5500",
        accent_hover_light="#E04B00",
        accent_hover_dark="#E04B00",
        accent_border="#FF5500",
        accent_tint_bg="rgba(255, 85, 0, 0.10)",
        accent_tint_border="rgba(255, 85, 0, 0.40)",
        accent_btn_text="#FFFFFF",
    ),
    "Obsidian Rose": UITheme(
        name="Obsidian Rose",
        is_dark=True,
        win_bg="#100F10",
        bg_grad_0="#100F10",
        bg_grad_1="#100F10",
        bg_grad_2="#100F10",
        rail_bg="#151315",
        rail_border="#2B2629",
        nav_active_bg="rgba(244, 63, 94, 0.14)",
        card_top="#191618",
        card_bot="#191618",
        card_border="#2B2629",
        well_bg="#211D20",
        well_border="#2B2629",
        text_primary="#F5F2F3",
        text_secondary="#9C8F94",
        btn_bg="#211D20",
        btn_hover="#2B262A",
        btn_border="#3E363B",
        accent_light="#F43F5E",
        accent_dark="#F43F5E",
        accent_hover_light="#FB7185",
        accent_hover_dark="#FB7185",
        accent_border="#F43F5E",
        accent_tint_bg="rgba(244, 63, 94, 0.14)",
        accent_tint_border="rgba(244, 63, 94, 0.45)",
        accent_btn_text="#FFFFFF",
    ),
}


def get_theme(name: str) -> UITheme:
    """Return the selected UITheme, defaulting to Midnight Glass."""
    return THEMES.get(name, THEMES["Midnight Glass"])


def enable_windows_acrylic(hwnd: int, is_dark: bool = True) -> None:
    """Set Windows 11 dark/light titlebar attribute only (no glassmorphism blur)."""
    import ctypes
    import sys

    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi  # type: ignore[attr-defined]
        dark = ctypes.c_int(1 if is_dark else 0)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
    except Exception:
        pass


def build_studio_qss(theme_name: str) -> str:
    """Build the refined modern Focus Studio stylesheet."""
    t = get_theme(theme_name)
    disabled_fg = "#525A65" if t.is_dark else "#98A2B3"
    disabled_bg = "#14171C" if t.is_dark else "#ECEFF3"
    disabled_bd = "#1F242C" if t.is_dark else "#D8DDE6"
    pressed_bg = "#1F242C" if t.is_dark else "#DCE1E8"
    return f"""
QMainWindow, QDialog {{
    background-color: {t.win_bg};
    color: {t.text_primary};
    font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;
}}
QWidget#studioRoot {{
    background-color: {t.win_bg};
}}
QFrame#navRail {{
    background-color: {t.rail_bg};
    border-right: 1px solid {t.rail_border};
}}
QFrame#topHeader {{
    background-color: {t.rail_bg};
    border-bottom: 1px solid {t.rail_border};
}}
QFrame#segmentedBar {{
    background-color: {t.well_bg};
    border: 1px solid {t.card_border};
    border-radius: 10px;
}}
QPushButton#segBtn {{
    background: transparent;
    border: none;
    border-radius: 7px;
    padding: 6px 18px;
    color: {t.text_secondary};
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#segBtn:hover {{
    color: {t.text_primary};
}}
QPushButton#segBtn[active="true"] {{
    background-color: {t.card_top};
    color: {t.accent_light};
    border: 1px solid {t.accent_tint_border};
    font-weight: 700;
}}
QFrame#stageSurface, QFrame#sectionCard {{
    background-color: {t.card_top};
    border: 1px solid {t.card_border};
    border-radius: 12px;
}}
QFrame#glassWell {{
    background-color: {t.well_bg};
    border: 1px solid {t.well_border};
    border-radius: 8px;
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
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {t.btn_hover};
    border-color: {t.accent_tint_border};
}}
QPushButton:pressed {{
    background-color: {pressed_bg};
}}
QPushButton:disabled {{
    color: {disabled_fg};
    background-color: {disabled_bg};
    border-color: {disabled_bd};
}}
QPushButton#primaryBtn {{
    background-color: {t.accent_dark};
    color: {t.accent_btn_text};
    border: none;
    border-radius: 8px;
    font-weight: 700;
}}
QPushButton#primaryBtn:hover {{
    background-color: {t.accent_hover_dark};
}}
QPushButton#primaryBtn:disabled {{
    color: {disabled_fg};
    background-color: {disabled_bg};
    border: 1px solid {disabled_bd};
}}
QPushButton#navBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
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
    border-radius: 7px;
    padding: 5px 11px;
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
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{
    border-color: {t.accent_light};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background-color: {t.card_top};
    color: {t.text_primary};
    selection-background-color: {t.accent_dark};
    selection-color: {t.accent_btn_text};
    border: 1px solid {t.card_border};
    border-radius: 8px;
    padding: 4px;
}}
QTabWidget::pane {{
    background: transparent;
    border: none;
}}
QTabBar::tab {{
    background-color: {t.btn_bg};
    color: {t.text_secondary};
    padding: 8px 16px;
    border-radius: 8px;
    margin-right: 6px;
    font-size: 12px;
    font-weight: 600;
    border: 1px solid {t.card_border};
}}
QTabBar::tab:selected {{
    background-color: {t.nav_active_bg};
    color: {t.accent_light};
    border: 1px solid {t.accent_tint_border};
    font-weight: 700;
}}
QProgressBar {{
    background-color: {t.well_bg};
    border: 1px solid {t.well_border};
    border-radius: 4px;
    height: 6px;
}}
QProgressBar::chunk {{
    background-color: {t.accent_light};
    border-radius: 3px;
}}
QListWidget {{
    background-color: transparent;
    border: none;
    color: {t.text_primary};
    outline: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 4px 0;
}}
QScrollBar::handle:vertical {{
    background: {t.btn_border};
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {t.well_border};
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
    border-radius: 6px;
}}
"""


def build_main_qss(theme_name: str) -> str:
    """Backward-compatible alias for build_studio_qss."""
    return build_studio_qss(theme_name)
