"""Material 3 color tokens, Windows theme detection, and global QSS generator."""

from __future__ import annotations

from dataclasses import dataclass
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication


@dataclass(frozen=True)
class M3Tokens:
    """Complete Material 3 tonal surface and semantic color palette."""

    name: str
    is_dark: bool
    primary: str
    on_primary: str
    primary_container: str
    on_primary_container: str
    secondary: str
    on_secondary: str
    secondary_container: str
    on_secondary_container: str
    tertiary: str
    tertiary_container: str
    surface: str
    surface_dim: str
    surface_container_lowest: str
    surface_container_low: str
    surface_container: str
    surface_container_high: str
    surface_container_highest: str
    on_surface: str
    on_surface_variant: str
    outline: str
    outline_variant: str
    error: str
    on_error: str
    error_container: str
    on_error_container: str
    inverse_surface: str
    inverse_on_surface: str
    inverse_primary: str


PALETTES: dict[tuple[str, bool], M3Tokens] = {
    ("indigo", False): M3Tokens(
        name="indigo",
        is_dark=False,
        primary="#4355B9",
        on_primary="#FFFFFF",
        primary_container="#DEE1FF",
        on_primary_container="#001159",
        secondary="#5B5D72",
        on_secondary="#FFFFFF",
        secondary_container="#DFE1F9",
        on_secondary_container="#181A2C",
        tertiary="#77536D",
        tertiary_container="#FFD7F1",
        surface="#FBF8FF",
        surface_dim="#DBD9E0",
        surface_container_lowest="#FFFFFF",
        surface_container_low="#F5F2FA",
        surface_container="#EFEDF4",
        surface_container_high="#E9E7EF",
        surface_container_highest="#E3E1E9",
        on_surface="#1B1B21",
        on_surface_variant="#46464F",
        outline="#767680",
        outline_variant="#C6C5D0",
        error="#BA1A1A",
        on_error="#FFFFFF",
        error_container="#FFDAD6",
        on_error_container="#410002",
        inverse_surface="#303036",
        inverse_on_surface="#F2EFF7",
        inverse_primary="#BAC3FF",
    ),
    ("indigo", True): M3Tokens(
        name="indigo",
        is_dark=True,
        primary="#BAC3FF",
        on_primary="#08218A",
        primary_container="#293CA0",
        on_primary_container="#DEE1FF",
        secondary="#C3C5DD",
        on_secondary="#2D2F42",
        secondary_container="#434659",
        on_secondary_container="#DFE1F9",
        tertiary="#E6BAD7",
        tertiary_container="#5D3C55",
        surface="#121318",
        surface_dim="#121318",
        surface_container_lowest="#0D0E13",
        surface_container_low="#1B1B21",
        surface_container="#1F1F25",
        surface_container_high="#292A30",
        surface_container_highest="#34343B",
        on_surface="#E3E1E9",
        on_surface_variant="#C6C5D0",
        outline="#90909A",
        outline_variant="#46464F",
        error="#FFB4AB",
        on_error="#690005",
        error_container="#93000A",
        on_error_container="#FFDAD6",
        inverse_surface="#E3E1E9",
        inverse_on_surface="#303036",
        inverse_primary="#4355B9",
    ),
    ("teal", False): M3Tokens(
        name="teal",
        is_dark=False,
        primary="#006A66",
        on_primary="#FFFFFF",
        primary_container="#9DF2EC",
        on_primary_container="#00201E",
        secondary="#4A6361",
        on_secondary="#FFFFFF",
        secondary_container="#CCE8E5",
        on_secondary_container="#051F1E",
        tertiary="#47617A",
        tertiary_container="#CEE5FF",
        surface="#F4FBF9",
        surface_dim="#D5DBD9",
        surface_container_lowest="#FFFFFF",
        surface_container_low="#EFF5F3",
        surface_container="#E9EFED",
        surface_container_high="#E3E9E7",
        surface_container_highest="#DDE4E2",
        on_surface="#161D1C",
        on_surface_variant="#3F4948",
        outline="#6F7978",
        outline_variant="#BEC9C7",
        error="#BA1A1A",
        on_error="#FFFFFF",
        error_container="#FFDAD6",
        on_error_container="#410002",
        inverse_surface="#2B3231",
        inverse_on_surface="#ECF2F0",
        inverse_primary="#80D5CF",
    ),
    ("teal", True): M3Tokens(
        name="teal",
        is_dark=True,
        primary="#80D5CF",
        on_primary="#003734",
        primary_container="#00504C",
        on_primary_container="#9DF2EC",
        secondary="#B0CCC9",
        on_secondary="#1C3533",
        secondary_container="#324B49",
        on_secondary_container="#CCE8E5",
        tertiary="#AFC9E7",
        tertiary_container="#2F4961",
        surface="#0E1514",
        surface_dim="#0E1514",
        surface_container_lowest="#090F0F",
        surface_container_low="#161D1C",
        surface_container="#1A2120",
        surface_container_high="#252B2A",
        surface_container_highest="#303635",
        on_surface="#DDE4E2",
        on_surface_variant="#BEC9C7",
        outline="#899391",
        outline_variant="#3F4948",
        error="#FFB4AB",
        on_error="#690005",
        error_container="#93000A",
        on_error_container="#FFDAD6",
        inverse_surface="#DDE4E2",
        inverse_on_surface="#2B3231",
        inverse_primary="#006A66",
    ),
    ("violet", False): M3Tokens(
        name="violet",
        is_dark=False,
        primary="#6750A4",
        on_primary="#FFFFFF",
        primary_container="#EADDFF",
        on_primary_container="#21005D",
        secondary="#625B71",
        on_secondary="#FFFFFF",
        secondary_container="#E8DEF8",
        on_secondary_container="#1D192B",
        tertiary="#7D5260",
        tertiary_container="#FFD8E4",
        surface="#FEF7FF",
        surface_dim="#DED8E1",
        surface_container_lowest="#FFFFFF",
        surface_container_low="#F7F2FA",
        surface_container="#F3EDF7",
        surface_container_high="#ECE6F0",
        surface_container_highest="#E6E0E9",
        on_surface="#1D1B20",
        on_surface_variant="#49454F",
        outline="#79747E",
        outline_variant="#CAC4D0",
        error="#B3261E",
        on_error="#FFFFFF",
        error_container="#F9DEDC",
        on_error_container="#410E0B",
        inverse_surface="#322F35",
        inverse_on_surface="#F5EFF7",
        inverse_primary="#D0BCFF",
    ),
    ("violet", True): M3Tokens(
        name="violet",
        is_dark=True,
        primary="#D0BCFF",
        on_primary="#381E72",
        primary_container="#4F378B",
        on_primary_container="#EADDFF",
        secondary="#CCC2DC",
        on_secondary="#332D41",
        secondary_container="#4A4458",
        on_secondary_container="#E8DEF8",
        tertiary="#EFB8C8",
        tertiary_container="#633B48",
        surface="#141218",
        surface_dim="#141218",
        surface_container_lowest="#0F0D13",
        surface_container_low="#1D1B20",
        surface_container="#211F26",
        surface_container_high="#2B2930",
        surface_container_highest="#36343B",
        on_surface="#E6E0E9",
        on_surface_variant="#CAC4D0",
        outline="#938F99",
        outline_variant="#49454F",
        error="#F2B8B5",
        on_error="#601410",
        error_container="#8C1D18",
        on_error_container="#F9DEDC",
        inverse_surface="#E6E0E9",
        inverse_on_surface="#322F35",
        inverse_primary="#6750A4",
    ),
    ("coral", False): M3Tokens(
        name="coral",
        is_dark=False,
        primary="#9C4233",
        on_primary="#FFFFFF",
        primary_container="#FFDAD3",
        on_primary_container="#3F0902",
        secondary="#775750",
        on_secondary="#FFFFFF",
        secondary_container="#FFDAD3",
        on_secondary_container="#2C1510",
        tertiary="#6E5D2E",
        tertiary_container="#F9E0A6",
        surface="#FFF8F6",
        surface_dim="#E8D6D2",
        surface_container_lowest="#FFFFFF",
        surface_container_low="#FFF1EE",
        surface_container="#FCEAE6",
        surface_container_high="#F6E4E0",
        surface_container_highest="#F0DFDB",
        on_surface="#231917",
        on_surface_variant="#534340",
        outline="#85736F",
        outline_variant="#D8C2BD",
        error="#BA1A1A",
        on_error="#FFFFFF",
        error_container="#FFDAD6",
        on_error_container="#410002",
        inverse_surface="#392E2C",
        inverse_on_surface="#FFEDEA",
        inverse_primary="#FFB4A6",
    ),
    ("coral", True): M3Tokens(
        name="coral",
        is_dark=True,
        primary="#FFB4A6",
        on_primary="#5E160B",
        primary_container="#7D2B1E",
        on_primary_container="#FFDAD3",
        secondary="#E7BDB5",
        on_secondary="#442924",
        secondary_container="#5D3F39",
        on_secondary_container="#FFDAD3",
        tertiary="#DCC48C",
        tertiary_container="#554519",
        surface="#1A1110",
        surface_dim="#1A1110",
        surface_container_lowest="#140C0B",
        surface_container_low="#231917",
        surface_container="#271D1B",
        surface_container_high="#322826",
        surface_container_highest="#3D3230",
        on_surface="#F0DFDB",
        on_surface_variant="#D8C2BD",
        outline="#A08C88",
        outline_variant="#534340",
        error="#FFB4AB",
        on_error="#690005",
        error_container="#93000A",
        on_error_container="#FFDAD6",
        inverse_surface="#F0DFDB",
        inverse_on_surface="#392E2C",
        inverse_primary="#9C4233",
    ),
}

DOC_ACCENTS: tuple[str, ...] = (
    "#5C6BC0",
    "#00897B",
    "#8E24AA",
    "#D84315",
    "#039BE5",
    "#7CB342",
    "#FB8C00",
    "#C2185B",
)

PALETTE_SWATCHES: dict[str, str] = {
    "indigo": "#4355B9",
    "teal": "#006A66",
    "violet": "#6750A4",
    "coral": "#9C4233",
}


def detect_system_dark_mode() -> bool:
    """Detect current Windows/Qt system dark mode preference safely."""
    app = QGuiApplication.instance()
    if app is not None:
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False

    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return int(value) == 0
        except OSError:
            pass
    return False


def resolve_tokens(theme_mode: str, palette_name: str) -> M3Tokens:
    """Resolve M3Tokens for the requested theme mode ('system'|'light'|'dark') and palette."""
    if theme_mode == "dark":
        is_dark = True
    elif theme_mode == "light":
        is_dark = False
    else:
        is_dark = detect_system_dark_mode()

    key = (palette_name if palette_name in PALETTE_SWATCHES else "indigo", is_dark)
    return PALETTES[key]


def with_alpha(hex_color: str, alpha_0_to_255: int) -> str:
    """Return an rgba(...) string for QSS from a hex color."""
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha_0_to_255 / 255.0:.3f})"


def mix_colors(hex_base: str, hex_overlay: str, ratio: float) -> QColor:
    """Blend hex_overlay onto hex_base by ratio in [0.0, 1.0]."""
    a = QColor(hex_base)
    b = QColor(hex_overlay)
    t = max(0.0, min(1.0, ratio))
    return QColor(
        round(a.red() * (1 - t) + b.red() * t),
        round(a.green() * (1 - t) + b.green() * t),
        round(a.blue() * (1 - t) + b.blue() * t),
    )


def build_stylesheet(t: M3Tokens) -> str:
    """Generate the Material 3 Qt Style Sheet for the entire VaultPDF application."""
    hover_tint = with_alpha(t.on_surface, 20)
    return f"""
    QMainWindow, QDialog {{
        background-color: {t.surface};
        color: {t.on_surface};
        font-family: "Segoe UI Variable Text", "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {t.on_surface};
        font-family: "Segoe UI Variable Text", "Segoe UI", sans-serif;
    }}

    QWidget#TopAppBar {{
        background-color: {t.surface};
        border-bottom: 1px solid {t.outline_variant};
    }}

    QWidget#SideRail, QWidget#ExportSheet {{
        background-color: {t.surface_container_low};
        border-radius: 0px;
    }}

    QWidget#SideRail {{
        border-right: 1px solid {t.outline_variant};
    }}

    QWidget#ExportSheet {{
        border-left: 1px solid {t.outline_variant};
    }}

    QFrame#M3Card {{
        background-color: {t.surface_container};
        border: 1px solid {t.outline_variant};
        border-radius: 16px;
    }}

    QFrame#M3ElevatedCard {{
        background-color: {t.surface_container_high};
        border: 1px solid {t.outline_variant};
        border-radius: 16px;
    }}

    QFrame#PageCard {{
        background-color: {t.surface_container_high};
        border: 1px solid {t.outline_variant};
        border-radius: 16px;
    }}

    QFrame#PageCard[selected="true"] {{
        background-color: {t.primary_container};
        border: 2px solid {t.primary};
        border-radius: 16px;
    }}

    QFrame#DropzoneHero {{
        background-color: {t.surface_container_low};
        border: 2px dashed {t.outline};
        border-radius: 28px;
    }}

    QFrame#DropzoneHero[dragActive="true"] {{
        background-color: {t.primary_container};
        border: 2px dashed {t.primary};
    }}

    QLabel#TitleLarge {{
        font-size: 20px;
        font-weight: 600;
        color: {t.on_surface};
    }}

    QLabel#TitleMedium {{
        font-size: 15px;
        font-weight: 600;
        color: {t.on_surface};
    }}

    QLabel#BodyMuted {{
        font-size: 12px;
        color: {t.on_surface_variant};
    }}

    QLabel#TonalBadge {{
        background-color: {t.secondary_container};
        color: {t.on_secondary_container};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#PrivacyBadge {{
        background-color: {t.primary_container};
        color: {t.on_primary_container};
        border-radius: 12px;
        padding: 4px 12px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#ErrorText {{
        color: {t.error};
        font-size: 11px;
        font-weight: 500;
    }}

    QLineEdit {{
        background-color: {t.surface_container_highest};
        color: {t.on_surface};
        border: 1px solid {t.outline_variant};
        border-radius: 10px;
        padding: 7px 10px;
        selection-background-color: {t.primary};
        selection-color: {t.on_primary};
    }}

    QLineEdit:focus {{
        border: 2px solid {t.primary};
        padding: 6px 9px;
    }}

    QLineEdit[invalid="true"] {{
        border: 2px solid {t.error};
        padding: 6px 9px;
    }}

    QComboBox {{
        background-color: {t.surface_container_highest};
        color: {t.on_surface};
        border: 1px solid {t.outline_variant};
        border-radius: 10px;
        padding: 7px 12px;
        min-height: 20px;
    }}

    QComboBox:hover {{
        border-color: {t.primary};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {t.surface_container_high};
        color: {t.on_surface};
        border: 1px solid {t.outline_variant};
        border-radius: 10px;
        selection-background-color: {t.primary_container};
        selection-color: {t.on_primary_container};
        outline: none;
        padding: 4px;
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 4px 2px 4px 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {t.outline_variant};
        border-radius: 4px;
        min-height: 32px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {t.outline};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px 4px 2px 4px;
    }}

    QScrollBar::handle:horizontal {{
        background: {t.outline_variant};
        border-radius: 4px;
        min-width: 32px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
        width: 0px;
    }}

    QSlider::groove:horizontal {{
        background: {t.surface_container_highest};
        height: 6px;
        border-radius: 3px;
    }}

    QSlider::sub-page:horizontal {{
        background: {t.primary};
        border-radius: 3px;
    }}

    QSlider::handle:horizontal {{
        background: {t.primary};
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }}

    QProgressBar {{
        background-color: {t.surface_container_highest};
        border: none;
        border-radius: 4px;
        height: 6px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: {t.primary};
        border-radius: 4px;
    }}

    QMenu {{
        background-color: {t.surface_container_high};
        color: {t.on_surface};
        border: 1px solid {t.outline_variant};
        border-radius: 12px;
        padding: 6px;
    }}

    QMenu::item {{
        padding: 8px 14px;
        border-radius: 8px;
    }}

    QMenu::item:selected {{
        background-color: {hover_tint};
    }}

    QToolTip {{
        background-color: {t.inverse_surface};
        color: {t.inverse_on_surface};
        border: none;
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 12px;
    }}
    """
