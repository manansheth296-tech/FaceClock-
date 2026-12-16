"""Dual-theme Design System: Minimalist Editorial (default) & Neo-Brutalist."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

from PySide6.QtGui import QFontDatabase

_FONTS_LOADED = False
_FONT_FAMILIES: dict[str, str] = {
    "serif": "Georgia",
    "inter": "Segoe UI",
    "grotesk": "Segoe UI",
}


def load_bundled_fonts() -> dict[str, str]:
    """Load bundled TTF fonts into Qt once and return resolved family names."""
    global _FONTS_LOADED
    if _FONTS_LOADED:
        return _FONT_FAMILIES
    _FONTS_LOADED = True

    meipass = getattr(sys, "_MEIPASS", None)
    fonts_dir = (
        Path(meipass) / "assets" / "fonts"
        if meipass
        else Path(__file__).resolve().parents[3] / "assets" / "fonts"
    )
    mapping = {
        "serif": ("InstrumentSerif-Regular.ttf", "Georgia"),
        "inter": ("Inter-Variable.ttf", "Segoe UI"),
        "grotesk": ("SpaceGrotesk-Variable.ttf", "Segoe UI"),
    }
    for key, (filename, fallback) in mapping.items():
        path = fonts_dir / filename
        if path.exists():
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id >= 0:
                families = QFontDatabase.applicationFontFamilies(font_id)
                if families:
                    _FONT_FAMILIES[key] = families[0]
                    continue
        _FONT_FAMILIES[key] = fallback
    return _FONT_FAMILIES


@dataclass(frozen=True)
class UITheme:
    """Theme token set shared across Studio, Insights, Preferences, and Mini HUD."""

    name: str
    is_dark: bool
    is_brutal: bool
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
    sage_bg: str
    charcoal_bg: str
    card_radius: int
    btn_radius: int
    border_width: int
    shadow_offset: int
    display_font: str
    body_font: str


THEMES: dict[str, UITheme] = {
    "Minimalist Editorial": UITheme(
        name="Minimalist Editorial",
        is_dark=False,
        is_brutal=False,
        win_bg="#EEF2F6",
        bg_grad_0="#F7F9FC",
        bg_grad_1="#EEF2F6",
        bg_grad_2="#E3EBF2",
        rail_bg="#FFFFFF",
        rail_border="#E2E8F0",
        nav_active_bg="#0F172A",
        card_top="#FFFFFF",
        card_bot="#F8FAFC",
        card_border="#E2E8F0",
        well_bg="#F1F5F9",
        well_border="#CBD5E1",
        text_primary="#0F172A",
        text_secondary="#475569",
        btn_bg="#FFFFFF",
        btn_hover="#F1F5F9",
        btn_border="#CBD5E1",
        accent_light="#0F172A",
        accent_dark="#000000",
        accent_hover_light="#1E293B",
        accent_hover_dark="#1E293B",
        accent_border="#0F172A",
        accent_tint_bg="rgba(15, 23, 42, 0.08)",
        accent_tint_border="rgba(15, 23, 42, 0.25)",
        accent_btn_text="#FFFFFF",
        sage_bg="#E2E8F0",
        charcoal_bg="#0F172A",
        card_radius=18,
        btn_radius=18,
        border_width=1,
        shadow_offset=0,
        display_font="Instrument Serif",
        body_font="Inter",
    ),
    "Neo-Brutalist": UITheme(
        name="Neo-Brutalist",
        is_dark=False,
        is_brutal=True,
        win_bg="#FFE17C",
        bg_grad_0="#FFE17C",
        bg_grad_1="#FFE17C",
        bg_grad_2="#FFE17C",
        rail_bg="#FFE17C",
        rail_border="#000000",
        nav_active_bg="#171E19",
        card_top="#FFFFFF",
        card_bot="#FFFFFF",
        card_border="#000000",
        well_bg="#F4F4F5",
        well_border="#000000",
        text_primary="#000000",
        text_secondary="#171E19",
        btn_bg="#FFFFFF",
        btn_hover="#FFE17C",
        btn_border="#000000",
        accent_light="#171E19",
        accent_dark="#000000",
        accent_hover_light="#171E19",
        accent_hover_dark="#171E19",
        accent_border="#000000",
        accent_tint_bg="#B7C6C2",
        accent_tint_border="#000000",
        accent_btn_text="#FFFFFF",
        sage_bg="#B7C6C2",
        charcoal_bg="#171E19",
        card_radius=12,
        btn_radius=10,
        border_width=2,
        shadow_offset=6,
        display_font="Space Grotesk",
        body_font="Space Grotesk",
    ),
}


def get_theme(name: str) -> UITheme:
    """Return the selected UITheme, defaulting to Minimalist Editorial."""
    return THEMES.get(name, THEMES["Minimalist Editorial"])


def enable_windows_acrylic(hwnd: int, is_dark: bool = False) -> None:
    """Set Windows 11 dark/light titlebar attribute."""
    import ctypes

    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi  # type: ignore[attr-defined]
        dark = ctypes.c_int(1 if is_dark else 0)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
    except Exception:
        pass


def build_studio_qss(theme_name: str) -> str:
    """Build stylesheet for Minimalist Editorial or Neo-Brutalist theme."""
    fonts = load_bundled_fonts()
    t = get_theme(theme_name)
    body_ff = fonts["grotesk"] if t.is_brutal else fonts["inter"]
    bw = t.border_width
    br = t.btn_radius
    cr = t.card_radius

    if t.is_brutal:
        seg_bg = "#FFFFFF"
        seg_active_bg = "#171E19"
        seg_active_fg = "#FFE17C"
        tab_active_bg = "#171E19"
        tab_active_fg = "#FFE17C"
        disabled_bg = "#E5E7EB"
        disabled_fg = "#6B7280"
        disabled_bd = "#9CA3AF"
        header_bd = "2px solid #000000"
    else:
        seg_bg = "#E2E8F0"
        seg_active_bg = "#000000"
        seg_active_fg = "#FFFFFF"
        tab_active_bg = "#0F172A"
        tab_active_fg = "#FFFFFF"
        disabled_bg = "#E2E8F0"
        disabled_fg = "#94A3B8"
        disabled_bd = "#CBD5E1"
        header_bd = "1px solid #E2E8F0"

    meipass = getattr(sys, "_MEIPASS", None)
    chevron_path = (
        Path(meipass) / "assets" / "icons" / "chevron_down.svg"
        if meipass
        else Path(__file__).resolve().parents[3] / "assets" / "icons" / "chevron_down.svg"
    )
    chevron_url = chevron_path.as_posix()

    return f"""
QMainWindow, QDialog {{
    background-color: {t.win_bg};
    color: {t.text_primary};
    font-family: '{body_ff}', 'Segoe UI', sans-serif;
}}
QFrame#topHeader {{
    background-color: {t.rail_bg};
    border-bottom: {header_bd};
}}
QFrame#segmentedBar {{
    background-color: {seg_bg};
    border: {bw}px solid {t.card_border};
    border-radius: {12 if t.is_brutal else 20}px;
}}
QPushButton#segBtn {{
    background: transparent;
    border: none;
    border-bottom: {3 if t.is_brutal else 2}px solid transparent;
    border-radius: 0px;
    padding: 8px 14px;
    min-height: 22px;
    color: {t.text_secondary};
    font-size: 13px;
    font-weight: {700 if t.is_brutal else 500};
    outline: none;
}}
QPushButton#segBtn:hover {{
    color: {t.text_primary};
}}
QPushButton#segBtn[active="true"] {{
    background: transparent;
    color: {t.text_primary};
    border: none;
    border-bottom: {3 if t.is_brutal else 2}px solid {t.text_primary};
    border-radius: 0px;
    font-weight: 700;
}}
QFrame#stageSurface, QFrame#sectionCard {{
    background-color: {t.card_top};
    border: {bw}px solid {t.card_border};
    border-radius: {cr}px;
}}
QFrame#glassWell {{
    background-color: {'#FFFFFF' if t.is_brutal else t.well_bg};
    border: {bw}px solid {t.well_border};
    border-radius: {10 if t.is_brutal else 12}px;
}}
QLabel {{
    color: {t.text_primary};
    background: transparent;
    border: none;
}}
QPushButton {{
    background-color: {t.btn_bg};
    color: {t.text_primary};
    border: {bw}px solid {t.btn_border};
    border-radius: {10 if t.is_brutal else 16}px;
    padding: 7px 16px;
    min-height: 18px;
    font-size: 12px;
    font-weight: {700 if t.is_brutal else 600};
    outline: none;
}}
QPushButton:hover {{
    background-color: {t.btn_hover};
    border-color: {t.accent_border};
}}
QPushButton:disabled {{
    color: {disabled_fg};
    background-color: {disabled_bg};
    border: {bw}px solid {disabled_bd};
}}
QPushButton#primaryBtn {{
    background-color: {t.accent_dark};
    color: {t.accent_btn_text};
    border: {bw}px solid {t.accent_dark};
    border-radius: {br}px;
    font-weight: 700;
}}
QPushButton#primaryBtn:hover {{
    background-color: {t.accent_hover_dark};
}}
QPushButton#primaryBtn:disabled {{
    color: {disabled_fg};
    background-color: {disabled_bg};
    border: {bw}px solid {disabled_bd};
}}
QPushButton#recoveryBtn {{
    background-color: {t.sage_bg};
    color: {t.text_primary};
    border: {bw}px solid {t.card_border};
    border-radius: {br}px;
    padding: 5px 12px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#recoveryBtn:hover {{
    background-color: {t.accent_dark};
    color: {t.accent_btn_text};
}}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {{
    background-color: #FFFFFF;
    color: {t.text_primary};
    border: {bw}px solid {t.card_border};
    border-radius: {10 if t.is_brutal else 16}px;
    padding: 6px 14px;
    min-height: 20px;
    font-size: 12px;
    font-weight: {600 if t.is_brutal else 500};
}}
QComboBox {{
    padding-right: 30px;
}}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border-color: {t.accent_dark};
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{
    border-color: {t.accent_dark};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 26px;
    border: none;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: url("{chevron_url}");
    width: 13px;
    height: 13px;
}}
QComboBox QAbstractItemView {{
    background-color: #FFFFFF;
    color: {t.text_primary};
    border: {bw}px solid {t.card_border};
    border-radius: {10 if t.is_brutal else 14}px;
    padding: 6px;
    outline: none;
    selection-background-color: {'#FFE17C' if t.is_brutal else '#F1F5F9'};
    selection-color: {'#000000' if t.is_brutal else '#0F172A'};
}}
QComboBox QAbstractItemView::item {{
    background-color: #FFFFFF;
    color: {t.text_primary};
    padding: 7px 12px;
    min-height: 22px;
    border-radius: {6 if t.is_brutal else 10}px;
}}
QComboBox QAbstractItemView::item:selected, QComboBox QAbstractItemView::item:hover {{
    background-color: {'#FFE17C' if t.is_brutal else '#F1F5F9'};
    color: {'#000000' if t.is_brutal else '#0F172A'};
    font-weight: 700;
}}
QTabWidget::pane {{
    background: transparent;
    border: none;
}}
QTabBar::tab {{
    background-color: #FFFFFF;
    color: {t.text_secondary};
    padding: 7px 18px;
    min-height: 18px;
    border-radius: {10 if t.is_brutal else 16}px;
    margin-right: 6px;
    font-size: 12px;
    font-weight: 600;
    border: {bw}px solid {t.card_border};
}}
QTabBar::tab:selected {{
    background-color: {tab_active_bg};
    color: {tab_active_fg};
    border: {bw}px solid {t.accent_dark};
    font-weight: 700;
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
    background: {'#475569' if t.is_brutal else '#CBD5E1'};
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


def build_main_qss(theme_name: str) -> str:
    """Backward-compatible alias for build_studio_qss."""
    return build_studio_qss(theme_name)
