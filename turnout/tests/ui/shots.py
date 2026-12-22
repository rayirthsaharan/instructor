"""Save screenshots of the gallery to turnout/screenshots/ at devicePixelRatio 2.

Run from turnout/:  QT_QPA_PLATFORM=offscreen python tests/ui/shots.py [name ...]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from turnout.ui import theme  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "screenshots"


def save(widget: QWidget, name: str) -> Path:
    """Render ``widget`` at 2x into ``screenshots/<name>.png`` and return the path."""
    OUT.mkdir(exist_ok=True)
    widget.show()
    if not hasattr(widget, "current_page"):  # a plain gallery: park focus on the container
        widget.setFocus(Qt.FocusReason.MouseFocusReason)
    QApplication.processEvents()
    pixmap = widget.grab()
    path = OUT / f"{name}.png"
    pixmap.save(str(path))
    return path


def save_and_print(widget: QWidget, name: str) -> Path:
    """Save a screenshot and print where it went."""
    path = save(widget, name)
    print(path)
    return path


def main(names: list[str]) -> None:
    """Take every screenshot, or only the named ones."""
    from turnout.ui.gallery import build_ask_shell, build_coverage_shell, build_widget_gallery

    app = QApplication(sys.argv)
    manager = theme.manager()
    manager.install(app)
    jobs = {
        "coverage": ("standard", 1.0, build_coverage_shell),
        "ask": ("standard", 1.0, build_ask_shell),
        "coverage-150": ("standard", 1.5, build_coverage_shell),
        "coverage-hc": ("high_contrast", 1.0, build_coverage_shell),
        "widgets": ("standard", 1.0, build_widget_gallery),
        "widgets-hc": ("high_contrast", 1.0, build_widget_gallery),
        "widgets-150": ("standard", 1.5, build_widget_gallery),
    }
    app_runs = {
        "app": ("standard", 1.0, ""),
        "app-150": ("standard", 1.5, "-150"),
        "app-hc": ("high_contrast", 1.0, "-hc"),
    }
    for name, (theme_name, scale, suffix) in app_runs.items():
        if names and name not in names:
            continue
        from app_shots import run_all

        run_all(save_and_print, theme_name, scale, suffix)
    for name, (theme_name, scale, build) in jobs.items():
        if names and name not in names:
            continue
        manager.configure(theme_name, scale)
        widget = build()
        print(save(widget, name))
        widget.close()
        widget.deleteLater()


if __name__ == "__main__":
    main(sys.argv[1:])
