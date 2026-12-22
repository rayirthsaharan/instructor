"""Design tokens, fonts, text scaling and live theme switching.

This is the only module that holds colors, sizes and font weights. Everything else asks
the current ``Theme`` for them, so switching to high contrast or 150% text restyles the
whole app at once.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

FONT_FAMILY = "Atkinson Hyperlegible Next"
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
TEXT_SCALES = (1.0, 1.25, 1.5)
SPACE_UNIT = 4  # every gap in the app is a multiple of this
ANIMATION_MS = 200  # the one motion in the app: a booked place filling with ink


@dataclass(frozen=True)
class Palette:
    """Every color the app may use, as hex strings."""

    ink: str
    ink_hover: str
    high_vis: str
    blue: str
    quiet: str
    line: str
    ground: str
    red: str
    red_bg: str
    green: str
    green_bg: str
    surface: str
    track: str
    track_strong: str
    nav_text: str
    nav_quiet: str
    compare: str
    disabled_bg: str
    disabled_text: str
    warning_bg: str
    scrim: str
    shadow: str


STANDARD = Palette(
    ink="#1B1E3D",
    ink_hover="#2B2F5C",
    high_vis="#DDF23D",
    blue="#2A45CC",
    quiet="#565A78",
    line="#CDD0DF",
    ground="#EFF1F7",
    red="#B0211B",
    red_bg="#FCEBEA",
    green="#1C6E45",
    green_bg="#E6F3EC",
    surface="#FFFFFF",
    track="#DDE0EC",
    track_strong="#D3D7E6",
    nav_text="#DADDEE",
    nav_quiet="#C3C7DF",
    compare="#7C86B8",
    disabled_bg="#EFF1F7",
    disabled_text="#62667F",
    warning_bg="#FBF8DC",
    scrim="#B8FFFFFF",
    shadow="#441B1E3D",
)

HIGH_CONTRAST = Palette(
    ink="#000000",
    ink_hover="#262626",
    high_vis="#FFFF00",
    blue="#0A1FA8",
    quiet="#2B2B2B",
    line="#595959",
    ground="#E6E6E6",
    red="#8A0000",
    red_bg="#FFFFFF",
    green="#004D1F",
    green_bg="#FFFFFF",
    surface="#FFFFFF",
    track="#BDBDBD",
    track_strong="#BDBDBD",
    nav_text="#FFFFFF",
    nav_quiet="#FFFFFF",
    compare="#555555",
    disabled_bg="#E6E6E6",
    disabled_text="#4A4A4A",
    warning_bg="#FFFFFF",
    scrim="#D9FFFFFF",
    shadow="#66000000",
)

PALETTES = {"standard": STANDARD, "high_contrast": HIGH_CONTRAST}


@dataclass(frozen=True)
class TypeStyle:
    """One step of the type scale: CSS pixels at 100% text size, weight, line height."""

    size: float
    weight: int
    line: float = 1.4  # line height as a multiple of the size; the mockups use 1.4
    tracking: float = 0.0  # letter spacing in em; big headings are tightened a little


TYPE_SCALE: dict[str, TypeStyle] = {
    "h1": TypeStyle(28, 800, 1.15, -0.01),
    "h2": TypeStyle(19, 700, 1.25),
    "body": TypeStyle(16, 400),
    "body_strong": TypeStyle(16, 700),
    "small": TypeStyle(14.5, 400),
    "small_strong": TypeStyle(14.5, 700),
    "caption": TypeStyle(14, 400),
    "table": TypeStyle(15, 400),
    "table_head": TypeStyle(15, 700),
    "label": TypeStyle(16, 700),
    "button": TypeStyle(16, 700),
    "nav": TypeStyle(16, 600),
    "brand": TypeStyle(23, 800, 1.4, -0.01),
    "score": TypeStyle(21, 800),
    "key_number": TypeStyle(26, 800),
    "kiosk_title": TypeStyle(36, 800, 1.15, -0.01),
    "kiosk_text": TypeStyle(20, 400),
    "kiosk_name": TypeStyle(22, 700),
    "kiosk_button": TypeStyle(18, 700),
    "kiosk_detail": TypeStyle(17, 400),
}


@dataclass(frozen=True)
class Theme:
    """Everything a widget needs to draw itself: palette, text scale and metrics."""

    name: str
    palette: Palette
    text_scale: float = 1.0
    reduced_motion: bool = False

    @property
    def high_contrast(self) -> bool:
        """True for the high contrast theme (thicker lines, no soft colors)."""
        return self.name == "high_contrast"

    def hex(self, color: str) -> str:
        """Return the hex string of a palette color such as ``"ink"``."""
        value: str = getattr(self.palette, color)
        return value

    def color(self, color: str) -> QColor:
        """Return a palette color as a QColor."""
        return QColor(self.hex(color))

    def s(self, pixels: float) -> int:
        """Scale a pixel size with the text size setting."""
        return round(pixels * self.text_scale)

    def space(self, steps: float) -> int:
        """Return a gap of ``steps`` x 4 pixels. Gaps do not scale with text."""
        return round(steps * SPACE_UNIT)

    def font(self, role: str, whole_pixels: bool = False) -> QFont:
        """Build the QFont for a type role at the current text size.

        ``whole_pixels=True`` is for paper: point sizes depend on the device's dpi, so
        printing uses whole pixel sizes and no letter spacing.
        """
        style = TYPE_SCALE[role]
        font = QFont(FONT_FAMILY)
        size = style.size * self.text_scale
        if whole_pixels:
            font.setPixelSize(int(size + 0.5))
            font.setWeight(QFont.Weight(style.weight))
            return font
        if float(size).is_integer():
            font.setPixelSize(int(size))
        else:
            font.setPointSizeF(size * 0.75)  # 96 dpi: the type scale has sizes like 14.5
        font.setWeight(QFont.Weight(style.weight))
        if style.tracking:
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, style.tracking * size)
        return font

    def line_height(self, role: str) -> int:
        """Height of one line of a type role, as the mockups space it."""
        style = TYPE_SCALE[role]
        return round(style.size * style.line * self.text_scale)

    def px(self, role: str) -> int:
        """Return the pixel height of a type role at the current text size."""
        return int(TYPE_SCALE[role].size * self.text_scale + 0.5)

    def weight(self, role: str) -> int:
        """Return the numeric font weight of a type role."""
        return TYPE_SCALE[role].weight

    def duration(self, milliseconds: int = ANIMATION_MS) -> int:
        """Return an animation length, or 0 when reduced motion is on."""
        return 0 if self.reduced_motion else milliseconds

    # Control and shape metrics. Heights scale so text never clips inside a control.
    @property
    def control_h(self) -> int:
        """Height of buttons and inputs (at least 40, as the accessibility plan asks)."""
        return self.s(42)

    @property
    def kiosk_h(self) -> int:
        """Height of check-in buttons."""
        return self.s(56)

    @property
    def radius(self) -> int:
        """Corner radius of buttons and inputs."""
        return 6

    @property
    def radius_card(self) -> int:
        """Corner radius of cards and panels."""
        return 8

    @property
    def radius_tag(self) -> int:
        """Corner radius of small tags."""
        return 4

    @property
    def border(self) -> float:
        """Line width of outline buttons and tags."""
        return 2.0

    @property
    def frame(self) -> float:
        """Line width of an input at rest."""
        return 2.0 if self.high_contrast else 1.5

    @property
    def frame_error(self) -> float:
        """Line width of an input with an error."""
        return 3.0 if self.high_contrast else 2.5

    @property
    def focus_w(self) -> float:
        """Width of the keyboard focus ring (the plan asks for 3 px or more)."""
        return 4.0 if self.high_contrast else 3.0

    @property
    def nav_w(self) -> int:
        """Menu width; it grows a little with text so labels stay on one line."""
        return round(176 * (1 + (self.text_scale - 1) / 2))

    @property
    def panel_w(self) -> int:
        """Width of a side panel such as Who to ask."""
        return round(316 * (1 + (self.text_scale - 1) / 2))


_DEFAULT = Theme("standard", STANDARD)


class ThemeManager(QObject):
    """Holds the current theme and re-styles the whole application when it changes."""

    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._theme = _DEFAULT
        self._fonts_loaded = False

    @property
    def theme(self) -> Theme:
        """The theme in force right now."""
        return self._theme

    def install(self, app: QApplication) -> None:
        """Load the bundled fonts, pick the Fusion style and apply the current theme."""
        if not self._fonts_loaded:
            for path in sorted(FONT_DIR.glob("*.ttf")):
                QFontDatabase.addApplicationFont(str(path))
            self._fonts_loaded = True
        app.setStyle("Fusion")  # a neutral base so no platform look leaks through
        self._apply(app)

    def configure(
        self,
        name: str | None = None,
        text_scale: float | None = None,
        reduced_motion: bool | None = None,
    ) -> None:
        """Change any of the three settings and restyle the app immediately."""
        theme = self._theme
        if name is not None:
            theme = replace(theme, name=name, palette=PALETTES[name])
        if text_scale is not None:
            theme = replace(theme, text_scale=nearest_scale(text_scale))
        if reduced_motion is not None:
            theme = replace(theme, reduced_motion=reduced_motion)
        self._theme = theme
        app = QApplication.instance()
        if isinstance(app, QApplication):
            self._apply(app)
        self.changed.emit()

    def _apply(self, app: QApplication) -> None:
        from turnout.ui.theme_qss import build_qss  # deferred: theme_qss imports this module

        app.setFont(self._theme.font("body"))
        app.setPalette(_palette(self._theme))
        app.setStyleSheet(build_qss(self._theme))
        for widget in app.allWidgets():
            widget.updateGeometry()
            widget.update()


def _palette(t: Theme) -> QPalette:
    """A palette in Turnout colors, so widgets the style sheet misses still look right."""
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: "surface",
        QPalette.ColorRole.WindowText: "ink",
        QPalette.ColorRole.Base: "surface",
        QPalette.ColorRole.AlternateBase: "ground",
        QPalette.ColorRole.Text: "ink",
        QPalette.ColorRole.Button: "surface",
        QPalette.ColorRole.ButtonText: "ink",
        QPalette.ColorRole.Highlight: "blue",
        QPalette.ColorRole.HighlightedText: "surface",
        QPalette.ColorRole.ToolTipBase: "ink",
        QPalette.ColorRole.ToolTipText: "surface",
        QPalette.ColorRole.PlaceholderText: "quiet",
    }
    for role, name in roles.items():
        palette.setColor(role, t.color(name))
    for role in (
        QPalette.ColorRole.Text,
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, t.color("disabled_text"))
    return palette


def nearest_scale(value: float) -> float:
    """Snap any number to the closest allowed text size (100, 125 or 150%)."""
    return min(TEXT_SCALES, key=lambda allowed: abs(allowed - value))


_manager: ThemeManager | None = None


def manager() -> ThemeManager:
    """Return the one ThemeManager, creating it on first use."""
    global _manager
    if _manager is None:
        _manager = ThemeManager()
    return _manager


def current() -> Theme:
    """Return the theme in force right now."""
    return manager().theme
