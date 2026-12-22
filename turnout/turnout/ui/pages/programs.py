"""The Programs screen: what work is offered, how often it was short, and where to recruit."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from turnout.services.people_views import GapRow, ProgramRow, ShiftBrief
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import (
    LinkRow,
    PageFrame,
    Rule,
    actions_row,
    section,
    undo_then,
)
from turnout.ui.widgets import Button, EmptyState, Label, PersonRow, StatusTag

PEOPLE_SHOWN = 12


def _places(open_places: int) -> str:
    if open_places == 0:
        return "covered"
    return "1 place open" if open_places == 1 else f"{open_places} places open"


class ProgramsScreen(Screen):
    """Programs with their coming shifts, and the skills gap list."""

    title = "Programs"
    help_topic = "programs"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.frame = PageFrame(self, "Programs")
        self._missing: dict[str, bool] = {}  # which gap rows have their people list open

    def top_actions(self) -> list[QWidget]:
        """Add program is the main button."""
        return [Button("Add program", "primary", on_click=lambda: self.go("program_form"))]

    def on_show(self, params: dict[str, Any]) -> None:
        """Draw the programs and the gap."""
        self.clear_notices()
        self._missing.clear()
        self.redraw()

    def redraw(self) -> None:
        """Draw everything from the services."""
        overview = self.ctx.programs.overview()
        layout = self.frame.fresh()
        count = len(overview.rows)
        self.frame.set_heading(
            "Programs",
            f"{count} program{'s' if count != 1 else ''}. Shifts belong to a program."
            if count
            else "",
        )
        if not overview.rows:
            state = EmptyState("No programs yet", overview.empty_text, "Add program")
            state.action_clicked.connect(lambda: self.go("program_form"))
            layout.addWidget(state)
            return
        for program in overview.rows:
            layout.addWidget(Rule())
            layout.addWidget(self._program(program))
        self._gap(layout)

    # ----- a program
    def _program(self, p: ProgramRow) -> QWidget:
        t = theme.current()
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, t.space(1), 0, t.space(2))
        box.setSpacing(t.space(1))
        box.addWidget(Label(p.name, "h2", wrap=True))
        facts = [x for x in (p.area, ", ".join(p.causes)) if x]
        if facts:
            box.addWidget(Label(" · ".join(facts), "small", "quiet", wrap=True))
        coming = "No coming shifts" if not p.upcoming else f"{p.upcoming} coming"
        box.addWidget(Label(f"{coming}. {p.short_text}.", "body", wrap=True))
        for brief in p.next_shifts:
            box.addWidget(self._shift_row(brief))
        box.addSpacing(t.space(2))
        new = Button(f"New shift for {p.name}", "outline")
        new.clicked.connect(lambda: self.go("shift_form", program_id=p.program_id))
        edit = Button(f"Edit {p.name}", "outline")
        edit.clicked.connect(lambda: self.go("program_form", program_id=p.program_id))
        archive = Button(f"Archive {p.name}", "link")
        archive.clicked.connect(lambda: self.archive(p))
        box.addWidget(actions_row(new, edit, archive))
        holder.setAccessibleName(f"{p.name}. {coming}. {p.short_text}")
        return holder

    def _shift_row(self, brief: ShiftBrief) -> LinkRow:
        tag = StatusTag.open(brief.open_places) if brief.open_places else StatusTag.covered()
        spoken = f"{brief.title}, {brief.when}, {_places(brief.open_places)}. Opens Coverage."
        row = LinkRow(brief.when, brief.title, tag, spoken)
        row.activated.connect(lambda: self.go("coverage", shift_id=brief.shift_id))
        return row

    def archive(self, p: ProgramRow) -> None:
        """Archive a program. Its past shifts and hours stay in reports; Undo brings it back."""
        result = self.ctx.programs.archive(p.program_id)
        if result.ok:
            undo_then(self, result, self.redraw)
            self.redraw()
        else:
            self.frame.notice("error", " ".join(e.message for e in result.errors))

    # ----- skills gap
    def _gap(self, layout: QVBoxLayout) -> None:
        gap = self.ctx.recruiting.skills_gap()
        inner = section(layout, "Skills to recruit for")
        inner.addWidget(Label(gap.headline or gap.empty_text, "body_strong", wrap=True))
        for row in gap.rows:
            card = PersonRow(row.name, row.text)
            if row.kind == "certificate":
                key = row.name
                button = Button(f"Who has no {row.name.lower()}", "link")
                button.clicked.connect(lambda _=False, r=row: self._toggle_missing(r))
                card.add_widget(button, 4)
                if self._missing.get(key):
                    card.add_widget(self._missing_list(row))
            inner.addWidget(card)

    def _toggle_missing(self, row: GapRow) -> None:
        self._missing[row.name] = not self._missing.get(row.name, False)
        self.redraw()

    def _missing_list(self, row: GapRow) -> QWidget:
        people = self.ctx.recruiting.people_missing_certificate(row.name)
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        if not people:
            box.addWidget(Label("Everyone active has it.", "small", "quiet"))
        for volunteer_id, name in people[:PEOPLE_SHOWN]:
            link = Button(name, "link")
            link.setAccessibleName(f"Open {name}'s record. No {row.name.lower()}.")
            link.clicked.connect(lambda _=False, i=volunteer_id: self.go("person", person_id=i))
            box.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        if len(people) > PEOPLE_SHOWN:
            more = f"And {len(people) - PEOPLE_SHOWN} more. Search People to find them."
            box.addWidget(Label(more, "small", "quiet", wrap=True))
        holder.setAccessibleName(f"People without {row.name.lower()}")
        return holder
