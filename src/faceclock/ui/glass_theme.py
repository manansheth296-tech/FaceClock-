"""5-Theme Design System: Minimalist Editorial, Neo-Brutalist, Technical Minimalist, Red Sun, Blueprint."""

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
    "mono": "Consolas",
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
    _FONT_FAMILIES["mono"] = "Cascadia Mono"
    return _FONT_FAMILIES


@dataclass(frozen=True)
class UITheme:
    """Theme token set shared across Studio, Insights, Preferences, and Mini HUD."""

    name: str
    style_id: str  # "editorial" | "brutalist" | "technical" | "redsun" | "blueprint"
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
        style_id="editorial",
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
        style_id="brutalist",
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
        shadow_offset=7,
        display_font="Space Grotesk",
        body_font="Space Grotesk",
    ),
    "Technical Minimalist": UITheme(
        name="Technical Minimalist",
        style_id="technical",
        is_dark=False,
        is_brutal=False,
        win_bg="#F7F7F5",
        bg_grad_0="#F7F7F5",
        bg_grad_1="#F7F7F5",
        bg_grad_2="#F7F7F5",
        rail_bg="#F7F7F5",
        rail_border="#C8C8C4",
        nav_active_bg="#1A3C2B",
        card_top="#F7F7F5",
        card_bot="#F7F7F5",
        card_border="#B8B8B3",
        well_bg="#EFEFED",
        well_border="#B8B8B3",
        text_primary="#1A3C2B",
        text_secondary="#4A554E",
        btn_bg="#F7F7F5",
        btn_hover="#E8EDE9",
        btn_border="#3A3A38",
        accent_light="#1A3C2B",
        accent_dark="#1A3C2B",
        accent_hover_light="#24523B",
        accent_hover_dark="#24523B",
        accent_border="#1A3C2B",
        accent_tint_bg="#9EFFBF",
        accent_tint_border="#1A3C2B",
        accent_btn_text="#FFFFFF",
        sage_bg="#9EFFBF",
        charcoal_bg="#1A3C2B",
        card_radius=2,
        btn_radius=2,
        border_width=1,
        shadow_offset=0,
        display_font="Space Grotesk",
        body_font="Cascadia Mono",
    ),
    "Red Sun (Coral & Ink)": UITheme(
        name="Red Sun (Coral & Ink)",
        style_id="redsun",
        is_dark=False,
        is_brutal=False,
        win_bg="#FFF9F7",
        bg_grad_0="#FFF9F7",
        bg_grad_1="#FFF4F0",
        bg_grad_2="#FDF1EE",
        rail_bg="#FFFFFF",
        rail_border="#F3D8D0",
        nav_active_bg="#EF4623",
        card_top="#FFFFFF",
        card_bot="#FFFFFF",
        card_border="#EFE0DC",
        well_bg="#FDF1EE",
        well_border="#F3D0C6",
        text_primary="#2D3B42",
        text_secondary="#5C6C75",
        btn_bg="#FFFFFF",
        btn_hover="#FDF1EE",
        btn_border="#D5DCE0",
        accent_light="#EF4623",
        accent_dark="#EF4623",
        accent_hover_light="#D93B1A",
        accent_hover_dark="#D93B1A",
        accent_border="#EF4623",
        accent_tint_bg="#FDF1EE",
        accent_tint_border="#EF4623",
        accent_btn_text="#FFFFFF",
        sage_bg="#FDF1EE",
        charcoal_bg="#2D3B42",
        card_radius=24,
        btn_radius=16,
        border_width=1,
        shadow_offset=0,
        display_font="Instrument Serif",
        body_font="Inter",
    ),
    "Architectural Blueprint": UITheme(
        name="Architectural Blueprint",
        style_id="blueprint",
        is_dark=True,
        is_brutal=False,
        win_bg="#003366",
        bg_grad_0="#003366",
        bg_grad_1="#002D5A",
        bg_grad_2="#00264D",
        rail_bg="#002B55",
        rail_border="#6699CC",
        nav_active_bg="#00FFFF",
        card_top="#003366",
        card_bot="#003366",
        card_border="#7AA6D6",
        well_bg="#002850",
        well_border="#5E8EC2",
        text_primary="#FFFFFF",
        text_secondary="#99CCFF",
        btn_bg="#002B55",
        btn_hover="#004080",
        btn_border="#99CCFF",
        accent_light="#00FFFF",
        accent_dark="#FF3333",
        accent_hover_light="#66FFFF",
        accent_hover_dark="#E02424",
        accent_border="#00FFFF",
        accent_tint_bg="rgba(0, 255, 255, 0.14)",
        accent_tint_border="#00FFFF",
        accent_btn_text="#FFFFFF",
        sage_bg="#002850",
        charcoal_bg="#002244",
        card_radius=2,
        btn_radius=2,
        border_width=1,
        shadow_offset=0,
        display_font="Cascadia Mono",
        body_font="Cascadia Mono",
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
    """Build cohesive QSS for all 5 themes."""
    fonts = load_bundled_fonts()
    t = get_theme(theme_name)
    if t.style_id in ("technical", "blueprint"):
        body_ff = fonts["mono"]
    elif t.style_id == "brutalist":
        body_ff = fonts["grotesk"]
    else:
        body_ff = fonts["inter"]

    bw = t.border_width
    br = t.btn_radius
    cr = t.card_radius

    meipass = getattr(sys, "_MEIPASS", None)
    chev_file = "chevron_down_light.svg" if t.is_dark else "chevron_down.svg"
    chevron_path = (
        Path(meipass) / "assets" / "icons" / chev_file
        if meipass
        else Path(__file__).resolve().parents[3] / "assets" / "icons" / chev_file
    )
    chevron_url = chevron_path.as_posix()

    if t.style_id == "brutalist":
        tab_active_bg, tab_active_fg = "#171E19", "#FFE17C"
        disabled_bg, disabled_fg, disabled_bd = "#E5E7EB", "#6B7280", "#9CA3AF"
        header_bd = "2px solid #000000"
        input_bg = "#FFFFFF"
        popup_sel_bg, popup_sel_fg = "#FFE17C", "#000000"
        scroll_col = "#475569"
        underline_col = "#000000"
    elif t.style_id == "technical":
        tab_active_bg, tab_active_fg = "#1A3C2B", "#FFFFFF"
        disabled_bg, disabled_fg, disabled_bd = "#E8E8E4", "#8C8C87", "#C8C8C4"
        header_bd = "1px solid #B8B8B3"
        input_bg = "#FFFFFF"
        popup_sel_bg, popup_sel_fg = "#9EFFBF", "#1A3C2B"
        scroll_col = "#8C8C87"
        underline_col = "#1A3C2B"
    elif t.style_id == "redsun":
        tab_active_bg, tab_active_fg = "#EF4623", "#FFFFFF"
        disabled_bg, disabled_fg, disabled_bd = "#F3E5E2", "#9CA3AF", "#E5D5D1"
        header_bd = "1px solid #F3D8D0"
        input_bg = "#FFFFFF"
        popup_sel_bg, popup_sel_fg = "#FDF1EE", "#EF4623"
        scroll_col = "#D9B8B0"
        underline_col = "#EF4623"
    elif t.style_id == "blueprint":
        tab_active_bg, tab_active_fg = "#00FFFF", "#003366"
        disabled_bg, disabled_fg, disabled_bd = "#002244", "#5C85AD", "#3A648F"
        header_bd = "1px solid #6699CC"
        input_bg = "#00264D"
        popup_sel_bg, popup_sel_fg = "#00FFFF", "#003366"
        scroll_col = "#5E8EC2"
        underline_col = "#00FFFF"
    else:  # editorial
        tab_active_bg, tab_active_fg = "#0F172A", "#FFFFFF"
        disabled_bg, disabled_fg, disabled_bd = "#E2E8F0", "#94A3B8", "#CBD5E1"
        header_bd = "1px solid #E2E8F0"
        input_bg = "#FFFFFF"
        popup_sel_bg, popup_sel_fg = "#F1F5F9", "#0F172A"
        scroll_col = "#CBD5E1"
        underline_col = "#0F172A"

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
QPushButton#segBtn {{
    background: transparent;
    border: none;
    border-bottom: {3 if t.is_brutal else 2}px solid transparent;
    border-radius: 0px;
    padding: 8px 14px;
    min-height: 22px;
    color: {t.text_secondary};
    font-size: {11 if t.style_id in ('technical', 'blueprint') else 13}px;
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
    border-bottom: {3 if t.is_brutal else 2}px solid {underline_col};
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
    border-radius: {min(12, cr)}px;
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
    border-radius: {br}px;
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
    background-color: {input_bg};
    color: {t.text_primary};
    border: {bw}px solid {t.card_border};
    border-radius: {br if t.style_id in ('technical', 'blueprint') else (10 if t.is_brutal else 16)}px;
    padding: 6px 14px;
    min-height: 20px;
    font-size: 12px;
    font-weight: {600 if t.is_brutal else 500};
}}
QComboBox {{
    padding-right: 30px;
}}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border-color: {t.accent_border};
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{
    border-color: {t.accent_light};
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
    background-color: {input_bg};
    color: {t.text_primary};
    border: {bw}px solid {t.card_border};
    border-radius: {2 if t.style_id in ('technical', 'blueprint') else (10 if t.is_brutal else 14)}px;
    padding: 6px;
    outline: none;
    selection-background-color: {popup_sel_bg};
    selection-color: {popup_sel_fg};
}}
QComboBox QAbstractItemView::item {{
    background-color: {input_bg};
    color: {t.text_primary};
    padding: 7px 12px;
    min-height: 22px;
    border-radius: {2 if t.style_id in ('technical', 'blueprint') else (6 if t.is_brutal else 10)}px;
}}
QComboBox QAbstractItemView::item:selected, QComboBox QAbstractItemView::item:hover {{
    background-color: {popup_sel_bg};
    color: {popup_sel_fg};
    font-weight: 700;
}}
QTabWidget::pane {{
    background: transparent;
    border: none;
}}
QTabBar::tab {{
    background-color: {input_bg};
    color: {t.text_secondary};
    padding: 7px 18px;
    min-height: 18px;
    border-radius: {br}px;
    margin-right: 6px;
    font-size: 12px;
    font-weight: 600;
    border: {bw}px solid {t.card_border};
}}
QTabBar::tab:selected {{
    background-color: {tab_active_bg};
    color: {tab_active_fg};
    border: {bw}px solid {tab_active_bg};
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
    background: {scroll_col};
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
