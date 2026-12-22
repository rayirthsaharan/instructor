"""The gallery builds in every theme and text size with no clipped words; the UI stays tidy."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QWidget

from turnout.ui import theme
from turnout.ui.gallery import build_ask_shell, build_coverage_shell, build_widget_gallery

UI_DIR = Path(__file__).resolve().parents[2] / "turnout" / "ui"
CASES = [(name, scale) for name in ("standard", "high_contrast") for scale in (1.0, 1.25, 1.5)]


def clipped_labels(root: QWidget) -> list[str]:
    """Names of visible labels whose text does not fit the space they were given."""
    problems = []
    for label in root.findChildren(QLabel):
        if not label.isVisibleTo(root) or not label.text():
            continue
        if label.wordWrap():
            if label.heightForWidth(label.width()) > label.height() + 1:
                problems.append(f"wrapped label too short: {label.text()!r}")
        elif label.fontMetrics().horizontalAdvance(label.text()) > label.width() + 1:
            problems.append(f"label too narrow: {label.text()!r}")
    return problems


@pytest.mark.parametrize(("name", "scale"), CASES)
def test_coverage_page_has_no_clipped_words(qtbot, name: str, scale: float) -> None:  # type: ignore[no-untyped-def]
    theme.manager().configure(name, scale)
    shell = build_coverage_shell()
    qtbot.addWidget(shell)
    shell.show()
    qtbot.waitExposed(shell)
    assert (shell.width(), shell.height()) >= (1024, 680)
    assert clipped_labels(shell) == []
    assert not shell.grab().isNull()


@pytest.mark.parametrize(("name", "scale"), CASES)
def test_widget_gallery_has_no_clipped_words(qtbot, name: str, scale: float) -> None:  # type: ignore[no-untyped-def]
    theme.manager().configure(name, scale)
    gallery = build_widget_gallery()
    qtbot.addWidget(gallery)
    gallery.show()
    qtbot.waitExposed(gallery)
    assert clipped_labels(gallery) == []
    assert not gallery.grab().isNull()


def test_live_theme_switch_restyles_an_open_window(qtbot) -> None:  # type: ignore[no-untyped-def]
    shell = build_coverage_shell()
    qtbot.addWidget(shell)
    shell.show()
    before = shell.grab().toImage()
    theme.manager().configure("high_contrast", 1.5)
    qtbot.wait(50)  # layouts re-run on the next event loop turn
    after = shell.grab().toImage()
    assert before != after
    assert shell._nav.width() == theme.current().nav_w
    assert clipped_labels(shell) == []


def test_ask_overlay_screen_builds(qtbot) -> None:  # type: ignore[no-untyped-def]
    shell = build_ask_shell()
    qtbot.addWidget(shell)
    shell.show()
    assert shell.ask.isVisible() and shell.ask.input.text().startswith("Who can drive")


def test_no_hex_colors_outside_the_theme_files() -> None:
    allowed = {"theme.py"}
    pattern = re.compile(r"#[0-9A-Fa-f]{6}\b")
    offenders = [
        path.name
        for path in UI_DIR.rglob("*.py")
        if path.name not in allowed and pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_ui_layer_does_not_reach_into_storage_or_sql() -> None:
    banned = re.compile(r"^\s*(?:from|import)\s+(?:sqlite3|turnout\.storage)", re.M)
    offenders = [
        p.name for p in UI_DIR.rglob("*.py") if banned.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_ui_never_reads_the_clock() -> None:
    pattern = re.compile(r"datetime\.now|date\.today|datetime\.today|time\.time\(")
    offenders = [
        p.name for p in UI_DIR.rglob("*.py") if pattern.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_screenshot_helper_writes_a_2x_png(tmp_path: Path, monkeypatch, qtbot) -> None:  # type: ignore[no-untyped-def]
    import importlib.util

    spec = importlib.util.spec_from_file_location("shots", Path(__file__).with_name("shots.py"))
    assert spec and spec.loader
    shots = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shots)
    monkeypatch.setattr(shots, "OUT", tmp_path)
    shell = build_coverage_shell()
    qtbot.addWidget(shell)
    path = shots.save(shell, "coverage")
    assert path.exists() and path.stat().st_size > 10_000
