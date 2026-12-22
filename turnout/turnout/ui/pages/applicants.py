"""The applicants board: three columns, each person's steps as check boxes, and move forward."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget

from turnout.domain.models import ApplicantStage
from turnout.services.people_views import ApplicantCard, ApplicantColumn
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import PageFrame, Rule, actions_row, first_name, undo_then
from turnout.ui.widgets import Button, Checkbox, EmptyState, Label, Notice

FORWARD = {
    ApplicantStage.APPLIED: ApplicantStage.SCREENING,
    ApplicantStage.SCREENING: ApplicantStage.ACTIVE,
    ApplicantStage.ACTIVE: ApplicantStage.ACTIVE,
}


class _Columns(QWidget):
    """Puts the columns side by side, or one under another when the window is narrow."""

    def __init__(self, columns: list[QWidget]) -> None:
        super().__init__()
        self._columns = columns
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(theme.current().space(6))
        self._grid.setVerticalSpacing(theme.current().space(4))
        self._stacked: bool | None = None
        self._place(False)

    def _place(self, stacked: bool) -> None:
        if stacked == self._stacked:
            return
        self._stacked = stacked
        for i, column in enumerate(self._columns):
            self._grid.removeWidget(column)
            self._grid.addWidget(column, i if stacked else 0, 0 if stacked else i, 1, 1)
            self._grid.setColumnStretch(i, 0 if stacked else 1)
        self._grid.setColumnStretch(0, 1)

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Stack the columns when three would each be narrower than a card needs."""
        super().resizeEvent(event)
        self._place(event.size().width() < len(self._columns) * theme.current().s(230))


class ApplicantsScreen(Screen):
    """People who have applied, and what each still needs before they can start."""

    title = "Applicants"
    help_topic = "people"
    menu_key = "people"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.frame = PageFrame(self, "Applicants")
        self._blocked: dict[int, str] = {}  # why a person could not move, shown on their card

    def top_actions(self) -> list[QWidget]:
        """Add applicant is the main button."""
        return [Button("Add applicant", "primary", on_click=self.add_applicant)]

    def add_applicant(self) -> None:
        """Open the form for a new applicant."""
        self.go("person_form", as_applicant=True)

    def import_sheet(self) -> None:
        """Open the CSV import, which can add rows as applicants."""
        self.go("import_people", as_applicants=True)

    def on_show(self, params: dict[str, Any]) -> None:
        """Draw the board."""
        self.clear_notices()
        self._blocked.clear()
        self.redraw()

    def redraw(self) -> None:
        """Draw the three columns from the services."""
        board = self.ctx.recruiting.board()
        layout = self.frame.fresh()
        layout.addWidget(
            actions_row(
                Button("Import sign-ups", "outline", on_click=self.import_sheet),
                Button("All people", "outline", on_click=lambda: self.go("people")),
            )
        )
        self.frame.set_heading(
            "Applicants",
            f"{board.total} waiting. Finish all four steps, then make them an active volunteer."
            if board.total
            else "",
        )
        if not board.total:
            state = EmptyState(
                "No new applicants",
                "Import a sign-up sheet, or add someone who has applied.",
                "Import sign-ups",
            )
            state.action_clicked.connect(self.import_sheet)
            layout.addWidget(state)
            return
        layout.addWidget(_Columns([self._column(c) for c in board.columns]))

    def _column(self, column: ApplicantColumn) -> QWidget:
        t = theme.current()
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(t.space(2))
        box.addWidget(Label(f"{column.title} ({len(column.cards)})", "h2", wrap=True))
        if not column.cards:
            box.addWidget(Label("No one here.", "body", "quiet"))
        for card in column.cards:
            box.addWidget(Rule())
            box.addWidget(self._card(card, column.stage))
        box.addStretch(1)
        holder.setAccessibleName(f"{column.title}, {len(column.cards)} people")
        return holder

    def _card(self, card: ApplicantCard, column_stage: ApplicantStage) -> QWidget:
        t = theme.current()
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, t.space(1), 0, t.space(2))
        box.setSpacing(t.space(1))
        name = Button(
            card.name, "link", on_click=lambda: self.go("person", person_id=card.volunteer_id)
        )
        name.setAccessibleName(f"Open {card.name}'s record")
        box.addWidget(name, 0, Qt.AlignmentFlag.AlignLeft)
        box.addWidget(Label(f"{card.waiting}. {card.next_step}.", "small", "quiet", wrap=True))
        for step in card.steps:
            check = Checkbox(step.label, step.done)
            check.setAccessibleName(f"{card.name}: {step.label}, {step.done_label.lower()}")
            check.setEnabled(not step.done)  # a finished step is cleared with Undo, not unticked
            check.toggled.connect(lambda on, c=card, s=step: self._tick(c, s.step) if on else None)
            box.addWidget(check)
        target = FORWARD[column_stage]
        label = (
            f"Make {first_name(card.name)} active"
            if target is ApplicantStage.ACTIVE
            else f"Move {first_name(card.name)} to screening"
        )
        box.addSpacing(t.space(1))
        box.addWidget(
            Button(label, "outline", on_click=lambda: self.move_forward(card, target)),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        reason = self._blocked.get(card.volunteer_id)
        if reason:
            box.addWidget(Notice("error", reason))
        return holder

    def _tick(self, card: ApplicantCard, step: Any) -> None:
        result = self.ctx.recruiting.complete_step(card.volunteer_id, step)
        self._blocked.pop(card.volunteer_id, None)
        if result.ok:
            undo_then(self, result, self.redraw)
        self.redraw()

    def move_forward(self, card: ApplicantCard, stage: ApplicantStage) -> None:
        """Move forward. When steps are missing the reason appears on the card, nothing moves."""
        result = self.ctx.recruiting.move(card.volunteer_id, stage)
        if result.ok:
            self._blocked.pop(card.volunteer_id, None)
            undo_then(self, result, self.redraw)
        else:
            self._blocked[card.volunteer_id] = " ".join(e.message for e in result.errors)
        self.redraw()
