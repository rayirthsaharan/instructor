"""Gallery: every widget in every state, plus the static Coverage page.

Run ``python -m turnout.ui.gallery`` (optionally ``--page coverage``, ``--theme
high_contrast``, ``--text 150``). Tests and screenshots import ``build_*`` functions.
"""

from __future__ import annotations

import argparse
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.gallery_coverage import CoveragePage
from turnout.ui.gallery_widgets import build_widget_gallery
from turnout.ui.shell import MenuItem, Shell
from turnout.ui.widgets import (
    Button,
    FlowLayout,
    Label,
    PersonRow,
    RemovableTag,
    ScrollPage,
)

__all__ = [
    "build_ask_shell",
    "build_coverage_shell",
    "build_widget_gallery",
    "build_widget_window",
    "main",
]


def build_coverage_shell() -> Shell:
    """A Shell showing the static Coverage page, as in docs/mockups/coverage.png."""
    shell = Shell()
    shell.set_menu(
        [
            MenuItem("coverage", "Coverage"),
            MenuItem("people", "People"),
            MenuItem("programs", "Programs"),
            MenuItem("reports", "Reports"),
            MenuItem("help", "Help"),
        ],
        "Rosa Delgado",
        "Coordinator",
    )
    shell.register("coverage", CoveragePage())
    shell.go("coverage")
    return shell


def build_ask_shell() -> Shell:
    """The Coverage page with the Ask overlay open and an Undo bar, as in docs/mockups/ask.png."""
    shell = build_coverage_shell()
    results = QWidget()
    results.setObjectName("askresults")
    column = QVBoxLayout(results)
    column.setContentsMargins(18, 16, 18, 16)
    column.setSpacing(8)
    column.addWidget(Label("I read this as", "small", "quiet"))
    tags = QWidget()
    flow = FlowLayout(tags, 8)
    for text in ("Volunteers", "Driver certificate", "Sat April 17, 8:00 to 11:00"):
        flow.addWidget(RemovableTag(text))
    column.addWidget(tags)
    column.addWidget(Label("3 people can drive then", "h2"))
    for name, detail in (
        ("Daniel Okafor", "91, attended 11 of 12"),
        ("Priya Raman", "85, new"),
        ("Luis Ortega", "77, attended 19 of 20"),
    ):
        column.addWidget(PersonRow(name, detail, compact=True))
    column.addWidget(Button("Open this shift in Coverage", "link"), 0, Qt.AlignmentFlag.AlignLeft)
    column.addWidget(Label("You could also ask", "small", "quiet"))
    for question in ("Which shifts are short next week?", "How do I add a repeating shift?"):
        column.addWidget(Label(question, "body"))
    shell.ask.set_results(results)
    shell.ask.open("Who can drive on Saturday morning?")
    return shell


def build_widget_window() -> QWidget:
    """The widget showcase inside a scrolling window, for looking at by hand."""
    page = ScrollPage()
    page.setWindowTitle("Turnout widget gallery")
    page.content.addWidget(build_widget_gallery())
    page.resize(1024, 680)
    return page


def main(argv: list[str]) -> int:
    """Open the gallery. Options: --page widgets|coverage|ask, --theme, --text 100|125|150."""
    parser = argparse.ArgumentParser(prog="python -m turnout.ui.gallery")
    parser.add_argument("--page", choices=("widgets", "coverage", "ask"), default="widgets")
    parser.add_argument("--theme", choices=("standard", "high_contrast"), default="standard")
    parser.add_argument("--text", type=int, choices=(100, 125, 150), default=100)
    parser.add_argument("--reduced-motion", action="store_true")
    args = parser.parse_args(argv[1:])
    app = QApplication(argv)
    theme.manager().install(app)
    theme.manager().configure(args.theme, args.text / 100, args.reduced_motion)
    builders = {
        "widgets": build_widget_window,
        "coverage": build_coverage_shell,
        "ask": build_ask_shell,
    }
    window = builders[args.page]()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
