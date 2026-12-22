"""Pieces of the Coverage side panel: a match card, a roster row and the fill-draft view."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.services.views import FillDraft, MatchView, NotFreeView, RosterEntry
from turnout.ui import theme
from turnout.ui.widgets import Button, FlowLayout, Label, PersonRow, ScoreBars
from turnout.ui.widgets.base import paint_focus_ring, shows_ring


def button_row(*buttons: Button) -> QWidget:
    """Buttons side by side that wrap onto a second line when the panel is narrow."""
    holder = QWidget()
    flow = FlowLayout(holder, theme.current().space(3))
    for button in buttons:
        flow.addWidget(button)
    return holder


def first_sentence(text: str) -> str:
    """The text up to its first full stop (for a card that is closed)."""
    head, _dot, _rest = text.partition(". ")
    return head if head.endswith(".") else head + "."


class MatchCard(QWidget):
    """One person in "Who to ask": name, score and one reason. Enter or a click opens the bars.

    The whole card is one Tab stop. Open, it shows the score bars (factor details are in their
    tooltip), the Book button and Copy message.
    """

    def __init__(
        self,
        match: MatchView,
        expanded: bool,
        on_book: Callable[[MatchView], None],
        on_copy: Callable[[MatchView], None],
    ) -> None:
        super().__init__()
        self.match = match
        self._ring = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, t.space(2.5), 0, t.space(2.5))
        column.setSpacing(t.space(1))
        head = QHBoxLayout()
        self.name_label = Label(match.name, "h2", elide=True)
        head.addWidget(self.name_label, 1)
        head.addWidget(Label(str(match.score), "score"))
        column.addLayout(head)
        self.summary = Label("", "small", wrap=True)
        column.addWidget(self.summary)
        if not match.times_known and "not recorded" not in match.summary:
            column.addWidget(Label("Free times not recorded.", "small", "quiet", wrap=True))
        self.detail = QWidget()
        self.detail.setCursor(Qt.CursorShape.ArrowCursor)
        inner = QVBoxLayout(self.detail)
        inner.setContentsMargins(0, t.space(1), 0, 0)
        inner.setSpacing(t.space(2))
        bars = ScoreBars([(f.label, f.points, f.maximum) for f in match.factors])
        bars.setToolTip("\n".join(f"{f.label}: {f.detail}" for f in match.factors if f.detail))
        details = "; ".join(
            f"{f.label} {f.points} of {f.maximum}. {f.detail}" for f in match.factors
        )
        bars.setAccessibleDescription(details)
        inner.addWidget(bars)
        self.book = Button(match.book_label, "primary")
        self.book.clicked.connect(lambda: on_book(match))
        self.copy = Button("Copy message", "link")
        self.copy.setAccessibleName(f"Copy a message to ask {match.name}")
        self.copy.clicked.connect(lambda: on_copy(match))
        inner.addWidget(button_row(self.book, self.copy))
        column.addWidget(self.detail)
        self.set_expanded(expanded)

    def set_expanded(self, expanded: bool) -> None:
        """Show or hide the score bars and the Book button."""
        self.detail.setVisible(expanded)
        text = self.match.summary
        self.summary.setText(text if expanded else first_sentence(text))
        verb = "close" if expanded else "open"
        self.setAccessibleName(f"{self.match.name}, score {self.match.score}. {text}")
        self.setAccessibleDescription(f"Press Enter to {verb} the details.")
        self.updateGeometry()
        self.update()

    @property
    def expanded(self) -> bool:
        """True while the details are showing."""
        return not self.detail.isHidden()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Clicking the card opens or closes it."""
        self.set_expanded(not self.expanded)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter or Space opens or closes the card."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.set_expanded(not self.expanded)
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the rule above the card and the focus ring."""
        t = theme.current()
        painter = QPainter(self)
        painter.fillRect(0, 0, self.width(), 1, t.color("line"))
        if self.hasFocus() and self._ring:
            paint_focus_ring(painter, QRectF(self.rect()).adjusted(1, 1, -1, -1), t.radius)
        painter.end()


class NotFreeList(QWidget):
    """A quiet "N people aren't free" link that opens the names, each with Book anyway."""

    def __init__(
        self, people: Sequence[NotFreeView], on_book: Callable[[NotFreeView], None]
    ) -> None:
        super().__init__()
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(t.space(1))
        count = len(people)
        word = "person isn't" if count == 1 else "people aren't"
        self.toggle = Button(f"{count} {word} free. Show who", "link")
        self.toggle.setAccessibleName(f"Show the {count} qualified {word} free for this shift")
        column.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignLeft)
        self.body = QWidget()
        inner = QVBoxLayout(self.body)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(t.space(2))
        self.buttons: list[Button] = []
        for person in people:
            inner.addWidget(Label(person.name, "body_strong", elide=True))
            inner.addWidget(Label(person.reason, "small", "quiet", wrap=True))
            book = Button("Book anyway", "link")
            book.setAccessibleName(f"Book {person.name} anyway")
            book.clicked.connect(lambda _c=False, p=person: on_book(p))
            self.buttons.append(book)
            inner.addWidget(button_row(book))
        self.body.hide()
        column.addWidget(self.body)
        self.toggle.clicked.connect(self._flip)

    def _flip(self) -> None:
        self.body.setVisible(self.body.isHidden())
        self.toggle.setText(
            self.toggle.text().replace("Show who", "Hide")
            if not self.body.isHidden()
            else self.toggle.text().replace("Hide", "Show who")
        )


class RosterRow(QWidget):
    """A booked person on one line, with Copy reminder and Remove as quiet links under it."""

    def __init__(
        self,
        entry: RosterEntry,
        actions: bool,
        on_remove: Callable[[RosterEntry], None],
        on_copy: Callable[[RosterEntry], None],
    ) -> None:
        super().__init__()
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, t.space(2), 0, t.space(2))
        column.setSpacing(t.space(1))
        head = QHBoxLayout()
        head.setSpacing(t.space(2))
        head.addWidget(Label(entry.name, "body_strong", elide=True))
        head.addWidget(
            Label(f"{entry.role_name}. {entry.status_label}.", "small", "quiet", elide=True), 1
        )
        column.addLayout(head)
        self.remove_button: Button | None = None
        self.copy_button: Button | None = None
        if actions:
            first = entry.name.split(" ")[0]
            self.copy_button = Button("Copy reminder", "link")
            self.copy_button.setAccessibleName(f"Copy a reminder message for {entry.name}")
            self.copy_button.clicked.connect(lambda: on_copy(entry))
            self.remove_button = Button(f"Remove {first}", "link")
            self.remove_button.setAccessibleName(f"Remove {entry.name} from this shift")
            self.remove_button.clicked.connect(lambda: on_remove(entry))
            column.addWidget(button_row(self.copy_button, self.remove_button))
        self.setAccessibleName(f"{entry.name}, {entry.role_name}, {entry.status_label}")

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the thin rule above the row."""
        painter = QPainter(self)
        painter.fillRect(0, 0, self.width(), 1, theme.current().color("line"))
        painter.end()


def fill_view(
    draft: FillDraft, on_approve: Callable[[], None], on_back: Callable[[], None]
) -> QWidget:
    """The proposed plan: who goes where, the move that made it work (said once), approve."""
    holder = QWidget()
    t = theme.current()
    column = QVBoxLayout(holder)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(t.space(2))
    column.addWidget(Label(draft.headline, "body_strong", wrap=True))
    for item in draft.assignments:
        detail = item.role_name if draft.moves else f"{item.role_name}. {item.note}".strip()
        column.addWidget(PersonRow(item.name, detail, score=item.score))
    for text in draft.moves:
        column.addWidget(Label(text, "small", wrap=True))
    for text in draft.unfilled:
        column.addWidget(Label(text, "small", "red", wrap=True))
    count = len(draft.assignments)
    approve = Button(f"Book {count} {'person' if count == 1 else 'people'}", "primary")
    approve.setObjectName("approve_fill")
    approve.setEnabled(count > 0)
    approve.clicked.connect(on_approve)
    back = Button("Back", "outline")
    back.setAccessibleName("Back to Who to ask")
    back.clicked.connect(on_back)
    column.addWidget(button_row(approve, back))
    column.addWidget(
        Label(
            "Nothing is booked until you press the button. You can undo it afterward.",
            "small",
            "quiet",
            wrap=True,
        )
    )
    return holder
