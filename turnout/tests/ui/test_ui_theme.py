"""Theme tokens: fonts, real weight differences, contrast, scaling and live switching."""

from __future__ import annotations

import hashlib

import pytest
from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QImage, QPainter
from PySide6.QtWidgets import QPushButton

from turnout.ui import theme
from turnout.ui.theme import FONT_FAMILY, HIGH_CONTRAST, STANDARD, TYPE_SCALE, Palette
from turnout.ui.theme_qss import build_qss
from turnout.ui.widgets import Button


def _luminance(hex_color: str) -> float:
    def channel(i: int) -> float:
        value = int(hex_color[1 + 2 * i : 3 + 2 * i], 16) / 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(0) + 0.7152 * channel(1) + 0.0722 * channel(2)


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two hex colors."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_bundled_family_has_four_styles() -> None:
    assert FONT_FAMILY in QFontDatabase.families()
    assert set(QFontDatabase.styles(FONT_FAMILY)) >= {"Regular", "SemiBold", "Bold", "ExtraBold"}


def test_the_four_weights_really_render_differently() -> None:
    sample = "Coverage Hamburgefons"
    widths, hashes = [], []
    for weight in (400, 600, 700, 800):
        font = QFont(FONT_FAMILY)
        font.setPixelSize(40)
        font.setWeight(QFont.Weight(weight))
        image = QImage(600, 80, QImage.Format.Format_Grayscale8)
        image.fill(255)
        painter = QPainter(image)
        painter.setFont(font)
        painter.drawText(5, 55, sample)
        painter.end()
        widths.append(QFontMetricsF(font).horizontalAdvance(sample))
        hashes.append(hashlib.md5(bytes(image.constBits())).hexdigest())
    assert len(set(hashes)) == 4
    assert widths == sorted(widths) and len(set(widths)) == 4  # heavier weights are wider


def test_type_scale_matches_the_plan() -> None:
    assert (TYPE_SCALE["h1"].size, TYPE_SCALE["h2"].size) == (28, 19)
    assert (TYPE_SCALE["body"].size, TYPE_SCALE["small"].size) == (16, 14.5)
    assert min(style.size for style in TYPE_SCALE.values()) >= 14


@pytest.mark.parametrize("palette", [STANDARD, HIGH_CONTRAST], ids=["standard", "high_contrast"])
def test_text_colors_meet_wcag_aa(palette: Palette) -> None:
    pairs = [
        (palette.ink, palette.surface),
        (palette.quiet, palette.surface),
        (palette.quiet, palette.ground),
        (palette.blue, palette.surface),
        (palette.red, palette.surface),
        (palette.green, palette.surface),
        (palette.surface, palette.ink),
        (palette.nav_text, palette.ink),
        (palette.nav_quiet, palette.ink),
        (palette.ink, palette.high_vis),
        (palette.red, palette.red_bg),
        (palette.green, palette.green_bg),
        (palette.ink, palette.warning_bg),
        (palette.disabled_text, palette.disabled_bg),
    ]
    for foreground, background in pairs:
        assert contrast(foreground, background) >= 4.5, (foreground, background)


def test_high_contrast_is_stronger_than_standard() -> None:
    assert contrast(HIGH_CONTRAST.quiet, "#FFFFFF") > contrast(STANDARD.quiet, "#FFFFFF")
    assert contrast(HIGH_CONTRAST.ink, "#FFFFFF") >= 20


def test_text_scale_snaps_to_allowed_values() -> None:
    assert theme.nearest_scale(1.3) == 1.25
    assert theme.nearest_scale(9) == 1.5
    assert theme.nearest_scale(0.1) == 1.0


def test_changing_text_size_applies_live_to_existing_widgets(qtbot) -> None:  # type: ignore[no-untyped-def]
    button = Button("Book Daniel")
    qtbot.addWidget(button)
    button.show()
    before = button.sizeHint()
    theme.manager().configure(text_scale=1.5)
    after = button.sizeHint()
    assert after.height() > before.height()
    assert after.width() > before.width()
    assert "font-size: 24px" in build_qss(theme.current())


def test_controls_are_at_least_40_px_high_and_scale() -> None:
    assert theme.current().control_h >= 40
    theme.manager().configure(text_scale=1.5)
    assert theme.current().control_h == 63


def test_theme_switch_changes_stylesheet_and_emits(qtbot) -> None:  # type: ignore[no-untyped-def]
    with qtbot.waitSignal(theme.manager().changed):
        theme.manager().configure("high_contrast")
    assert theme.current().high_contrast
    assert HIGH_CONTRAST.ink in build_qss(theme.current())
    button = QPushButton()
    qtbot.addWidget(button)
    assert button.palette().window().color().name().upper() == HIGH_CONTRAST.surface


def test_reduced_motion_removes_animation_time() -> None:
    assert theme.current().duration() == 200
    theme.manager().configure(reduced_motion=True)
    assert theme.current().duration() == 0


def test_spacing_is_a_multiple_of_four() -> None:
    t = theme.current()
    assert [t.space(n) for n in (1, 2, 3)] == [4, 8, 12]


def test_whole_pixel_fonts_for_paper_have_no_fractions() -> None:
    font = theme.current().font("small", whole_pixels=True)
    assert font.pixelSize() == 15
    assert font.letterSpacing() == 0
