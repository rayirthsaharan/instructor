"""Ask wiring: sends the typed question to the Ask service and shows how it was read."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.services.ask_views import Answer, Target
from turnout.ui import theme
from turnout.ui.widgets import Button, FlowLayout, Label, PersonRow, RemovableTag
from turnout.ui.widgets.base import announce

if TYPE_CHECKING:
    from turnout.ui.app import TurnoutApp

ITEM_PARAM = {"coverage": "shift_id", "person": "person_id"}


class AskPanel:
    """Connects the Ask overlay of the window to ``ctx.ask``. Removing a tag asks again."""

    def __init__(self, app: TurnoutApp) -> None:
        self.app = app
        self._text = ""
        self._removed: set[str] = set()
        self.answer: Answer | None = None
        app.shell.ask.submitted.connect(self.ask)

    def ask(self, text: str, keep_removed: bool = False) -> None:
        """Answer ``text`` for the signed-in person and show the result under the question."""
        session = self.app.session
        text = text.strip()
        if session is None or not text:
            self.app.shell.ask.set_results(None)
            return
        if text != self._text or not keep_removed:
            self._removed = set()
        self._text = text
        answer = self.app.ctx.ask.ask(text, session, frozenset(self._removed))
        self.answer = answer
        self.app.shell.ask.set_results(self._build(answer))

    def forget(self) -> None:
        """Drop the last question and answer (at sign-out)."""
        self._text = ""
        self._removed = set()
        self.answer = None

    def _remove_tag(self, tag_id: str) -> None:
        self._removed.add(tag_id)
        self.ask(self._text, keep_removed=True)

    def _go(self, target: Target) -> None:
        params: dict[str, object] = {}
        if target.item_id is not None and target.screen in ITEM_PARAM:
            params[ITEM_PARAM[target.screen]] = target.item_id
        if target.report is not None:
            params["spec"] = target.report  # Reports opens with the answer's choices
        self.app.shell.go(target.screen, **params)

    def _build(self, answer: Answer) -> QWidget:
        holder = QWidget()
        holder.setObjectName("askresults")
        t = theme.current()
        column = QVBoxLayout(holder)
        column.setContentsMargins(t.space(5), t.space(4), t.space(5), t.space(5))
        column.setSpacing(t.space(3))
        if answer.understood and answer.tags:
            column.addWidget(Label("I read this as", "small", "quiet"))
            tags = QWidget()
            flow = FlowLayout(tags, t.space(2))
            for tag in answer.tags:
                widget = RemovableTag(tag.label)
                if tag.removable:
                    widget.removed.connect(lambda i=tag.tag_id: self._remove_tag(i))
                else:
                    widget.remove_button.hide()
                flow.addWidget(widget)
            column.addWidget(tags)
        headline = Label(answer.headline, "h2" if answer.understood else "body_strong", wrap=True)
        headline.setObjectName("ask_headline")
        column.addWidget(headline)
        for note in answer.notes:
            column.addWidget(Label(note, "small", "quiet", wrap=True))
        holder.setAccessibleName("Answer")
        announce(holder, f"{answer.headline} {' '.join(answer.notes)}".strip())
        for row in answer.rows:
            column.addWidget(PersonRow(row.title, row.detail, compact=True))
        if answer.target is not None:
            link = Button(answer.target.label or "Open", "link")
            target = answer.target
            link.clicked.connect(lambda: self._go(target))
            column.addWidget(link)
        if answer.suggestions:
            column.addWidget(
                Label(
                    "You could also ask" if answer.understood else "Closest questions",
                    "small",
                    "quiet",
                )
            )
            for question in answer.suggestions:
                button = Button(question, "link")
                button.clicked.connect(lambda _checked=False, q=question: self._ask_again(q))
                line = QHBoxLayout()
                line.addWidget(button)
                line.addStretch(1)
                column.addLayout(line)
        return holder

    def _ask_again(self, question: str) -> None:
        self.app.shell.ask.input.setText(question)
        self.ask(question)
