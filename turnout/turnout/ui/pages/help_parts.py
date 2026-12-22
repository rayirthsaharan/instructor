"""Pieces of the Help screen: the article list and the article page."""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QFontMetrics, QKeyEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from turnout.help.model import Article, Step
from turnout.help.prompt import PROMPT_INTRO, PROMPT_ROWS
from turnout.ui import theme
from turnout.ui.pages.volunteer_common import clear_layout
from turnout.ui.widgets import Button, Column, DataTable, Label
from turnout.ui.widgets.base import paint_focus_ring

SCREEN_NAMES = {
    "coverage": "Coverage",
    "people": "People",
    "programs": "Programs",
    "reports": "Reports",
    "settings": "Settings",
    "help": "Help",
    "shift_form": "New shift",
    "find_a_shift": "Find a shift",
    "my_schedule": "My schedule",
    "my_hours": "My hours",
}
TABLE_HEADINGS = {"keyboard": ("Keys", "What they do"), "credits": ("Software", "License and use")}


class ArticleItem(QAbstractButton):
    """One row in the article list. The chosen article has a ground background and an ink bar."""

    def __init__(self, key: str, title: str) -> None:
        super().__init__()
        self.key = key
        self.setText(title)
        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self._ring = False
        self.toggled.connect(lambda _: self.updateGeometry())  # bold text needs more room

    def _role(self) -> str:
        return "body_strong" if self.isChecked() else "body"

    def _pad(self) -> tuple[int, int]:
        t = theme.current()
        return t.space(3), t.space(2)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt name
        """Titles wrap, so the height depends on the width."""
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt name
        """Height of the wrapped title plus padding."""
        side, vertical = self._pad()
        metrics = QFontMetrics(theme.current().font(self._role()))
        room = width - 2 * side - theme.current().space(1)
        box = metrics.boundingRect(
            QRect(0, 0, max(1, room), 10000), int(Qt.TextFlag.TextWordWrap), self.text()
        )
        one = metrics.lineSpacing()
        # every row gets the same height (two lines) so the rhythm of the list is even
        return max(box.height(), 2 * one) + 2 * vertical

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """Natural size at the usual list width."""
        width = theme.current().s(220)
        return QSize(width, self.heightForWidth(width))

    def focusInEvent(self, event) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        """Show the ring for keyboard focus only."""
        self._ring = event.reason() != Qt.FocusReason.MouseFocusReason
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """Enter opens the article; Up and Down move through the list."""
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        elif key == Qt.Key.Key_Down:
            self.focusNextPrevChild(True)
        elif key == Qt.Key.Key_Up:
            self.focusNextPrevChild(False)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        """Draw the row."""
        t = theme.current()
        painter = QPainter(self)
        chosen = self.isChecked()
        if chosen or self.underMouse():
            painter.fillRect(self.rect(), t.color("ground"))
        if chosen:
            painter.fillRect(0, 0, t.space(1.25), self.height(), t.color("ink"))
        painter.setFont(t.font(self._role()))
        painter.setPen(t.color("ink"))
        side, _ = self._pad()
        painter.drawText(
            self.rect().adjusted(side + t.space(1), 0, -side, 0),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap),
            self.text(),
        )
        if self.hasFocus() and self._ring:
            paint_focus_ring(painter, self.rect().toRectF(), 2)
        painter.end()


class StepRow(QWidget):
    """A numbered step with an optional Show me button."""

    show_me = Signal(str)

    def __init__(self, number: int, step: Step) -> None:
        super().__init__()
        t = theme.current()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, t.space(1.5), 0, t.space(1.5))
        row.setSpacing(t.space(3))
        count = Label(f"{number}.", "h2")
        count.setFixedWidth(t.s(34))
        row.addWidget(count, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(Label(step.text, "body", wrap=True), 1, Qt.AlignmentFlag.AlignTop)
        if step.screen:
            button = Button("Show me", "outline")
            button.setAccessibleName(f"Show me: {step.text}")
            button.clicked.connect(lambda: self.show_me.emit(step.screen))
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        self.setAccessibleName(f"Step {number}: {step.text}")


class ArticleView(QWidget):
    """Shows one article: title, summary, steps, notes, a table and an Open button."""

    open_screen = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(theme.current().space(3))

    def show_article(self, article: Article) -> None:
        """Replace the page with ``article``."""
        clear_layout(self.column)
        self.column.addWidget(Label(article.title, "h1", wrap=True))
        self.column.addWidget(Label(article.summary, "body", "quiet", wrap=True))
        if article.key == "prompt":
            self._prompt_rows()
        for number, step in enumerate(article.steps, start=1):
            row = StepRow(number, step)
            row.show_me.connect(self.open_screen)
            self.column.addWidget(row)
        for note in article.notes:
            self.column.addWidget(Label(note, "body", wrap=True))
        if article.table:
            self.column.addWidget(self._table(article))
        if article.screen:
            name = SCREEN_NAMES.get(article.screen, article.screen)
            button = Button(f"Open {name}", "primary")
            button.clicked.connect(lambda: self.open_screen.emit(article.screen))
            self.column.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        self.column.addStretch(1)
        self.setAccessibleName(article.title)

    def _table(self, article: Article) -> DataTable:
        first, second = TABLE_HEADINGS.get(article.key, ("Name", "Details"))
        table = DataTable([Column(first), Column(second, stretch=True)], article.title)
        table.set_rows([list(pair) for pair in article.table])
        return table

    def _prompt_rows(self) -> None:
        t = theme.current()
        self.column.addWidget(Label(PROMPT_INTRO, "body", wrap=True))
        group = ""
        for row in PROMPT_ROWS:
            if row.group != group:
                group = row.group
                heading = Label(group, "h2", wrap=True)
                heading.setContentsMargins(0, t.space(3), 0, 0)
                self.column.addWidget(heading)
            self.column.addWidget(self._prompt_row(row.phrase, row.answer, row.screen, row.button))

    def _prompt_row(self, phrase: str, answer: str, screen: str, button_text: str) -> QWidget:
        t = theme.current()
        box = QWidget()
        line = QHBoxLayout(box)
        line.setContentsMargins(0, t.space(2), 0, t.space(2))
        line.setSpacing(t.space(4))
        text = QVBoxLayout()
        text.setSpacing(0)
        text.addWidget(Label(f"\u201c{phrase}\u201d", "body_strong", wrap=True))
        text.addWidget(Label(answer, "body", wrap=True))
        line.addLayout(text, 1)
        button = Button(button_text, "outline")
        button.setAccessibleName(f"{button_text}: {phrase}")
        button.clicked.connect(lambda: self.open_screen.emit(screen))
        line.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        box.setAccessibleName(f"{phrase}. {answer}")
        return box
