"""Close shift: say who came, for how long, and record the hours everyone will see."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.models import BookingStatus
from turnout.services.views import CloseInput, CloseRow
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.widgets import (
    Button,
    ChipSelect,
    EmptyState,
    Field,
    Label,
    ScrollPage,
    SectionCard,
    TextInput,
)

CHOICES = [
    (BookingStatus.ATTENDED.value, "Attended"),
    (BookingStatus.NO_SHOW.value, "No-show"),
    (BookingStatus.EXCUSED.value, "Excused"),
]


class _PersonClose(QWidget):
    """The answer for one person: what happened, how many hours, and why if it ran long."""

    def __init__(self, row: CloseRow) -> None:
        super().__init__()
        self.row = row
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, t.space(2), 0, t.space(2))
        column.setSpacing(t.space(2))
        column.addWidget(Label(f"{row.name}, {row.role_name}", "h2", elide=True))
        self.choice = ChipSelect(CHOICES, exclusive=True)
        self.choice.setAccessibleName(f"What happened for {row.name}")
        self.choice.set_selected([row.status.value])
        column.addWidget(self.choice)
        line = QHBoxLayout()
        line.setSpacing(t.space(3.5))
        self.hours_input = TextInput()
        self.hours_input.setText(row.hours)
        self.hours = Field("Hours", self.hours_input, hint="Quarter hours, such as 2.75.")
        self.reason_input = TextInput("Only needed for more than the shift length")
        self.reason = Field("Reason for extra time", self.reason_input, optional=True)
        line.addWidget(self.hours, 1, Qt.AlignmentFlag.AlignTop)
        line.addWidget(self.reason, 3, Qt.AlignmentFlag.AlignTop)
        self.details = QWidget()
        inner = QVBoxLayout(self.details)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.addLayout(line)
        column.addWidget(self.details)
        self.choice.changed.connect(self._sync)
        self._sync()

    def status(self) -> BookingStatus:
        """The chosen outcome (the default is kept if the chip was un-chosen)."""
        chosen = self.choice.selected()
        return BookingStatus(chosen[0]) if chosen else self.row.status

    def _sync(self) -> None:
        self.details.setVisible(self.status() is BookingStatus.ATTENDED)

    def answer(self) -> CloseInput:
        """What to send to the service."""
        return CloseInput(self.row.booking_id, self.status(), self.hours.text(), self.reason.text())


class CloseShiftScreen(Screen):
    """One answer per person booked. Hours default to the shift length for people who came."""

    title = "Close shift"
    help_topic = "close-shift"
    menu_key = "coverage"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._shift_id: int | None = None
        self._correct = False
        self.people: list[_PersonClose] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        page = ScrollPage()
        outer.addWidget(page)
        self.column = page.content
        self.heading = Label("Close shift", "h1", elide=True)
        self.lead = Label("", "body", "quiet", wrap=True)
        self.column.addWidget(self.heading)
        self.column.addWidget(self.lead)
        self.rows_box = QVBoxLayout()
        self.column.addLayout(self.rows_box)
        self.empty = EmptyState("No one is booked", "Close the shift when you are ready.")
        self.column.addWidget(self.empty)
        self.reason_input = TextInput("For example: the sign-in sheet was entered wrongly")
        self.reason = Field("Reason for the correction", self.reason_input)
        self.reason.hide()
        self.column.addWidget(self.reason)
        self.column.addLayout(self.notice_box)
        buttons = QHBoxLayout()
        self.submit = Button("Close shift", "primary")
        self.cancel = Button("Cancel", "outline")
        self.submit.clicked.connect(lambda: self._close())
        self.cancel.clicked.connect(self._back)
        buttons.addWidget(self.submit)
        buttons.addWidget(self.cancel)
        buttons.addStretch(1)
        self.column.addLayout(buttons)
        self.column.addStretch(1)
        self.card = SectionCard("")
        self.card.hide()

    def snapshot(self) -> dict[str, Any]:
        """Stay on the same shift."""
        return {"shift_id": self._shift_id, "correct": self._correct}

    def on_show(self, params: dict[str, Any]) -> None:
        """Load the form with each person's default answer."""
        self._shift_id = params.get("shift_id", self._shift_id)
        self._correct = bool(params.get("correct", False))
        self.reason.setVisible(self._correct)
        self.reason_input.clear()
        self.submit.setText("Save correction" if self._correct else "Close shift")
        self.clear_notices()
        while self.rows_box.count():
            item = self.rows_box.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.people = []
        attendance = self.ctx.attendance
        loader = attendance.correct_form if self._correct else attendance.close_form
        form = loader(self._shift_id) if self._shift_id else None
        if form is None:
            self.heading.setText("Close shift")
            self.lead.setText("This shift could not be found.")
            self.submit.setEnabled(False)
            self.empty.setVisible(False)
            return
        self.submit.setEnabled(True)
        verb = "Correct attendance for" if self._correct else "Close"
        self.set_title(f"{verb} {form.title}")
        self.heading.setText(f"{verb} {form.title}")
        if self._correct:
            self.lead.setText(
                f"The shift was {form.shift_hours} hours. Change what was recorded and say why. "
                "The correction is logged with your reason, and you can undo it."
            )
        else:
            self.lead.setText(
                f"The shift was {form.shift_hours} hours. People who checked in are marked as "
                "attended for the whole shift. Change anyone who stayed a different time."
            )
        self.empty.setVisible(not form.rows)
        for row in form.rows:
            person = _PersonClose(row)
            self.people.append(person)
            self.rows_box.addWidget(person)
        self.watch_edits()
        self.bind_enter(self.submit)

    def top_actions(self) -> list[QWidget]:
        """The help link."""
        return [self.how_this_works_button()]

    def focus_target(self) -> QWidget:
        """The first person's answer, or the page."""
        return self.people[0].choice if self.people else self

    def _fields(self) -> dict[str, Field]:
        fields = {f"hours.{p.row.booking_id}": p.hours for p in self.people}
        if self._correct:
            fields["reason"] = self.reason
        return fields

    def _close(self, confirm: bool = False) -> None:
        if self._shift_id is None:
            return
        answers = [p.answer() for p in self.people]
        if self._correct:
            result = self.ctx.attendance.correct(
                self._shift_id, answers, self.reason_input.text(), confirm
            )
        else:
            result = self.ctx.attendance.close(self._shift_id, answers, confirm)
        if self.show_result(result, self._fields(), lambda: self._close(True)):
            self.go("coverage", shift_id=self._shift_id)

    def _back(self) -> None:
        if self.app.shell.can_go_back:
            self.app.shell.back()
        else:
            self.go("coverage", shift_id=self._shift_id)
