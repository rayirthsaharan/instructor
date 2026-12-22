"""The form for adding or editing a program."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCompleter, QHBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import PageFrame, refresh_current, undo_then
from turnout.ui.widgets import Button, ChipSelect, Field, Label, TextInput


def _split(text: str) -> list[str]:
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


class ProgramFormScreen(Screen):
    """Name, area and the causes a program serves."""

    title = "Add program"
    help_topic = "programs"
    menu_key = "programs"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.program_id: int | None = None
        self.frame = PageFrame(self, "Add program")
        self.fields: dict[str, Field] = {}
        self.name = TextInput("Food pantry")
        self.area = TextInput("Eastside")
        self.causes_extra = TextInput("Other causes, separated by commas")
        self.cause_chips = ChipSelect([])
        self.save_button = Button("Add program", "primary", on_click=lambda: self.save())

    def on_show(self, params: dict[str, Any]) -> None:
        """Start empty, or fill in the program being edited."""
        self.program_id = params.get("program_id")
        self.clear_notices()
        layout = self.frame.fresh()
        causes, areas = self.ctx.programs.vocabulary()
        self.name = TextInput("Food pantry")
        self.area = TextInput("Eastside")
        completer = QCompleter(list(areas), self.area)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.area.setCompleter(completer)
        self.causes_extra = TextInput("Other causes, separated by commas")
        self.cause_chips = ChipSelect([(c, c) for c in causes])
        self.cause_chips.setAccessibleName("Causes")
        self.fields = {
            "name": Field("Program name", self.name),
            "area": Field("Area", self.area, optional=True, hint="Where the work happens."),
        }
        layout.addWidget(self.fields["name"])
        layout.addWidget(self.fields["area"])
        layout.addWidget(Label("Causes", "label"))
        if causes:
            layout.addWidget(self.cause_chips)
        layout.addWidget(Field("Add other causes", self.causes_extra, optional=True))
        self.save_button = Button("Add program", "primary", on_click=lambda: self.save())
        row = QHBoxLayout()
        row.setSpacing(theme.current().space(3))
        row.addWidget(self.save_button)
        row.addWidget(Button("Cancel", "outline", on_click=self.cancel))
        row.addStretch(1)
        layout.addLayout(row)
        self.watch_edits()
        self.bind_enter(self.save_button)
        heading = "Add program"
        if self.program_id is not None:
            program = next(
                (p for p in self.ctx.programs.overview().rows if p.program_id == self.program_id),
                None,
            )
            if program is not None:
                heading = f"Edit {program.name}"
                self.name.setText(program.name)
                self.area.setText(program.area)
                self.cause_chips.set_selected(list(program.causes))
                self.save_button.setText("Save changes")
        self.frame.set_heading(
            heading, "A program groups shifts, such as a pantry or a tutoring night."
        )

    def snapshot(self) -> dict[str, Any]:
        """Back reopens the form for the same program."""
        return {"program_id": self.program_id}

    def focus_target(self) -> QWidget:
        """Start in the name field."""
        return self.name

    def causes(self) -> tuple[str, ...]:
        """Chosen chips plus typed extras, without repeats."""
        seen: dict[str, str] = {}
        for item in [*self.cause_chips.selected(), *_split(self.causes_extra.text())]:
            seen.setdefault(item.lower(), item)
        return tuple(seen.values())

    def save(self) -> None:
        """Save; errors from the service appear under the name or area."""
        name, area, causes = self.name.text(), self.area.text(), self.causes()
        if self.program_id is None:
            result = self.ctx.programs.create(name, area, causes)
        else:
            result = self.ctx.programs.update(self.program_id, name, area, causes)
        if result.ok:
            self.clear_notices()
            undo_then(self, result, lambda: refresh_current(self))
            self.go("programs")
            return
        self.show_result(result, self.fields, self.save)

    def cancel(self) -> None:
        """Leave without saving."""
        shell = self.app.shell
        if shell.can_go_back:
            shell.back()
        else:
            self.go("programs")
