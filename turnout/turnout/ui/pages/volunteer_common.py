"""Parts shared by the three volunteer screens: page body, progress card and shift rows."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QHBoxLayout, QLayout, QVBoxLayout, QWidget

from turnout.services.results import Result, Undo
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.widgets import (
    Button,
    Label,
    ProgressBar,
    ScrollPage,
    SectionCard,
    rich_text,
)


def with_refresh(result: Result[Any], refresh: Callable[[], None]) -> Result[Any]:
    """The same result, but its Undo also reloads the screen so the list is not out of date."""
    original = result.undo
    if original is None:
        return result

    def undo_and_refresh() -> None:
        original()
        refresh()

    return replace(result, undo=Undo(original.label, undo_and_refresh))


def column_layout(widget: QWidget) -> QVBoxLayout:
    """A vertical layout with no margins or gaps, set on ``widget``."""
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    return layout


def clear_layout(layout: QLayout) -> None:
    """Remove and delete every widget in ``layout``."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget() if item is not None else None
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


def build_body(screen: Screen) -> ScrollPage:
    """Give a screen one scrolling body that fills it, and return the body."""
    outer = QVBoxLayout(screen)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = ScrollPage()
    outer.addWidget(scroll)
    return scroll


def add_heading(
    screen: Screen, scroll: ScrollPage, title: str, subtitle: str = ""
) -> tuple[Label, Label]:
    """The page heading, an optional quiet line, and the How this works link on the right."""
    head = QHBoxLayout()
    titles = QVBoxLayout()
    titles.setSpacing(0)
    heading = Label(title, "h1", wrap=True)
    sub = Label(subtitle, "body", "quiet", wrap=True)
    sub.setVisible(bool(subtitle))
    titles.addWidget(heading)
    titles.addWidget(sub)
    head.addLayout(titles, 1)
    head.addWidget(screen.how_this_works_button(), 0, Qt.AlignmentFlag.AlignTop)
    scroll.content.addLayout(head)
    scroll.content.addLayout(screen.notice_box)
    return heading, sub


class ProgressCard(SectionCard):
    """Ground card: hours toward the goal on the left, one more fact on the right."""

    def __init__(self, name: str) -> None:
        super().__init__()
        t = theme.current()
        row = QHBoxLayout()
        row.setSpacing(t.space(8))
        left = QVBoxLayout()
        left.setSpacing(t.space(2))
        self.summary = Label("", "body", wrap=True, rich=True)
        self.bar = ProgressBar(name)
        left.addWidget(self.summary)
        left.addWidget(self.bar)
        right = QVBoxLayout()
        right.setSpacing(0)
        self.side_title = Label("", "body", "quiet", wrap=True)
        self.side_text = Label("", "body_strong", wrap=True)
        right.addWidget(self.side_title)
        right.addWidget(self.side_text)
        right.addStretch(1)
        row.addLayout(left, 3)
        row.addLayout(right, 2)
        self.body.addLayout(row)

    def show_progress(
        self, done: float, goal: float | None, bold: str, rest: str, spoken: str
    ) -> None:
        """Set the sentence, with ``bold`` in strong type, and fill the bar when there is a goal."""
        self.summary.setText(rich_text((bold, True), (f" {rest}" if rest else "", False)))
        self.bar.setVisible(bool(goal))
        if goal:
            self.bar.set_progress(done, goal, spoken)
        self.setAccessibleName(spoken)

    def show_side(self, title: str, text: str) -> None:
        """The right-hand fact, for example "Your next shift"."""
        self.side_title.setText(title)
        self.side_text.setText(text)
        self.side_title.setVisible(bool(title))
        self.side_text.setVisible(bool(text))


class ShiftLine(QWidget):
    """One row in a list of shifts: date and time, what and where, and an action on the right."""

    def __init__(
        self,
        date_label: str,
        time_label: str,
        heading: str,
        lines: list[tuple[str, str | None]],
        action: Button | None = None,
        status: str = "",
    ) -> None:
        super().__init__()
        t = theme.current()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, t.space(4.5), 0, t.space(4.5))
        row.setSpacing(t.space(5))
        when = QVBoxLayout()
        when.setContentsMargins(0, 0, 0, 0)
        when.setSpacing(0)
        when.addWidget(Label(date_label, "body_strong", wrap=True))
        when.addWidget(Label(time_label, "small", "quiet", wrap=True))
        when.addStretch(1)
        when_box = QWidget()
        when_box.setLayout(when)
        when_box.setFixedWidth(t.s(160))
        row.addWidget(when_box, 0, Qt.AlignmentFlag.AlignTop)
        what = QVBoxLayout()
        what.setSpacing(t.space(0.5))
        what.addWidget(Label(heading, "h2", wrap=True))
        for text, tone in lines:
            what.addWidget(Label(text, "body", tone, wrap=True))
        row.addLayout(what, 1)
        side = QHBoxLayout()
        side.setSpacing(t.space(3))
        if status:
            side.addWidget(Label(status, "small_strong"), 0, Qt.AlignmentFlag.AlignVCenter)
        if action is not None:
            side.addWidget(action, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(side, 0)
        row.setAlignment(side, Qt.AlignmentFlag.AlignVCenter)
        spoken = ", ".join([date_label, time_label, heading, *[text for text, _ in lines]])
        self.setAccessibleName(spoken)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the thin rule above the row."""
        painter = QPainter(self)
        painter.fillRect(0, 0, self.width(), 1, theme.current().color("line"))
        painter.end()
