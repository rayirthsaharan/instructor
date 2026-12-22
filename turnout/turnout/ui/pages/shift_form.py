"""New shift / Edit shift: live validation and the live "Before you create it" panel."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.constants import MAX_NEEDED, MIN_NEEDED
from turnout.domain.formatting import format_time, parse_date, parse_time
from turnout.domain.issues import Issue, Level
from turnout.domain.shift_rules import RoleDraft, ShiftDraft
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.widgets import (
    Button,
    ChipSelect,
    ComboBox,
    DateInput,
    Field,
    Label,
    NumberInput,
    ScrollPage,
    SectionCard,
    SharedMessage,
    TextInput,
    TimeInput,
    rich_text,
)

NONE = "None"
BOLD_START = re.compile(r"^(Only \d+ of them|\d+ volunteers?|\d+ places?)")


class RoleRow(QWidget):
    """One kind of place on the shift: role, people needed, minimum age, certificate, skills."""

    def __init__(self, index: int, certificates: list[str], skills: list[str]) -> None:
        super().__init__()
        self.index = index
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(t.space(3))
        top = QHBoxLayout()
        top.setSpacing(t.space(3.5))
        self.role_input = TextInput("For example Driver")
        self.needed_input = NumberInput(MIN_NEEDED, MAX_NEEDED, 1)
        self.age_input = NumberInput(0, 99, 0)
        self.cert_input = ComboBox([NONE, *certificates])
        self.role = Field("Role", self.role_input)
        self.needed = Field("People needed", self.needed_input)
        self.age = Field("Minimum age", self.age_input)
        self.age_input.setAccessibleDescription("Use 0 for no minimum age.")
        self.cert = Field("Certificate required", self.cert_input, optional=True)
        top.addWidget(self.role, 3)
        top.addWidget(self.needed, 2)
        top.addWidget(self.age, 2)
        column.addLayout(top)
        column.addWidget(self.cert)
        self.skill_choices = ChipSelect([(name, name) for name in skills])
        self.skill_choices.setAccessibleName("Skills needed")
        self.skills_field = Field("Skills needed", self.skill_choices, optional=True)
        self.skills_field.setVisible(bool(skills))
        column.addWidget(self.skills_field)
        self.remove_button = Button("Remove this role", "link")
        column.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.remove_button.hide()
        self.fields = {
            f"roles.{index}.name": self.role,
            f"roles.{index}.needed": self.needed,
            f"roles.{index}.min_age": self.age,
        }

    def draft(self) -> RoleDraft:
        """What is typed, as text for the service to check."""
        cert = self.cert_input.currentText()
        return RoleDraft(
            self.role.text(),
            str(self.needed_input.value()),
            str(self.age_input.value()),
            "" if cert == NONE else cert,
            tuple(self.skill_choices.selected()),
        )

    def set_draft(self, role: RoleDraft) -> None:
        """Fill the row from an existing shift."""
        self.role_input.setText(role.name)
        self.needed_input.setValue(int(role.needed or 1))
        self.age_input.setValue(int(role.min_age or 0))
        at = self.cert_input.findText(role.certificate_type or NONE)
        self.cert_input.setCurrentIndex(max(0, at))
        self.skill_choices.set_selected(list(role.required_skills))

    def watch(self, callback: Any) -> None:
        """Call ``callback(key)`` when any part of the row changes."""
        self.role_input.textEdited.connect(lambda _t: callback(f"roles.{self.index}.name"))
        self.needed_input.valueChanged.connect(lambda _v: callback(f"roles.{self.index}.needed"))
        self.age_input.valueChanged.connect(lambda _v: callback(f"roles.{self.index}.min_age"))
        self.cert_input.currentIndexChanged.connect(lambda _i: callback("roles"))
        self.skill_choices.changed.connect(lambda: callback("roles"))


class ShiftFormScreen(Screen):
    """Create a shift (or a weekly series), or edit one. Everything is checked as you type."""

    title = "New shift"
    help_topic = "new-shift"
    menu_key = "programs"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._shift_id: int | None = None
        self._loading = False
        self._touched: set[str] = set()
        self.role_rows: list[RoleRow] = []
        self._programs: list[tuple[int, str]] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.page = ScrollPage()
        outer.addWidget(self.page)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(theme.current().space(8))
        self.page.content.addLayout(self.columns)
        self.form = QWidget()
        form = QVBoxLayout(self.form)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(theme.current().space(4))
        self.heading = Label("New shift", "h1", wrap=True)
        self.lead = Label(
            "Everything is needed unless it says optional.", "body", "quiet", wrap=True
        )
        form.addWidget(self.heading)
        form.addWidget(self.lead)
        self._build_fields(form)
        self.columns.addWidget(self.form, 1)
        self.side = SectionCard("Before you create it")
        self.side_lines = QVBoxLayout()
        self.side_lines.setSpacing(theme.current().space(3))
        self.side.body.addLayout(self.side_lines)
        self.side.setMaximumWidth(theme.current().s(300))
        self.columns.addWidget(self.side, 0, Qt.AlignmentFlag.AlignTop)

    # ----- building
    def _build_fields(self, form: QVBoxLayout) -> None:
        t = theme.current()
        self.program_input = ComboBox()
        self.title_input = TextInput("For example Saturday distribution")
        self.place_input = TextInput("For example Community hall")
        self.date_input = DateInput(self.ctx.clock.today())
        self.start_input = TimeInput()
        self.end_input = TimeInput()
        self.repeat_input = ComboBox(["Does not repeat", "Every week"])
        self.until_input = DateInput(self.ctx.clock.today())
        self.program = Field("Program", self.program_input)
        self.title_field = Field("Shift name", self.title_input)
        self.place = Field("Place", self.place_input)
        self.date = Field("Date", self.date_input)
        self.start = Field("Starts", self.start_input)
        self.end = Field("Ends", self.end_input)
        self.repeat = Field("Repeats", self.repeat_input)
        self.until = Field("Repeat until", self.until_input)
        form.addWidget(self.program)
        form.addWidget(self.title_field)
        form.addWidget(self.place)
        when = QHBoxLayout()
        when.setSpacing(t.space(3.5))
        when.addWidget(self.date, 3)
        when.addWidget(self.start, 2)
        when.addWidget(self.end, 2)
        form.addLayout(when)
        self.when_message = SharedMessage([self.date, self.start, self.end])
        form.addWidget(self.when_message)
        self.roles_box = QVBoxLayout()
        self.roles_box.setSpacing(t.space(5))
        form.addLayout(self.roles_box)
        self.add_role_button = Button("Add another role", "outline")
        self.add_role_button.clicked.connect(self._add_role)
        form.addWidget(self.add_role_button, 0, Qt.AlignmentFlag.AlignLeft)
        form.addWidget(self.repeat)
        form.addWidget(self.until)
        self.creates = Label("", "small", "quiet", wrap=True)
        form.addWidget(self.creates)
        form.addLayout(self.notice_box)
        buttons = QHBoxLayout()
        buttons.setSpacing(t.space(3))
        self.submit = Button("Create shift", "primary")
        self.cancel = Button("Cancel", "outline")
        self.submit.clicked.connect(lambda: self._save())
        self.cancel.clicked.connect(self._cancel)
        buttons.addWidget(self.submit)
        buttons.addWidget(self.cancel)
        buttons.addStretch(1)
        form.addLayout(buttons)
        form.addStretch(1)
        self.fields: dict[str, Field] = {
            "program": self.program,
            "title": self.title_field,
            "place": self.place,
            "date": self.date,
            "start": self.start,
            "end": self.end,
            "end_date": self.end,
            "repeat_until": self.until,
        }
        self.title_input.textEdited.connect(lambda _t: self._changed("title"))
        self.place_input.textEdited.connect(lambda _t: self._changed("place"))
        self.program_input.currentIndexChanged.connect(self._program_changed)
        self.date_input.dateChanged.connect(lambda _d: self._date_moved())
        self.start_input.timeChanged.connect(lambda _t: self._changed("start"))
        self.end_input.timeChanged.connect(lambda _t: self._changed("end"))
        self.repeat_input.currentIndexChanged.connect(lambda _i: self._changed("repeat_until"))
        self.until_input.dateChanged.connect(lambda _d: self._changed("repeat_until"))

    def _add_role(self, focus: bool = True) -> RoleRow:
        skills, certs, _causes, _areas = self.ctx.people.vocabulary()
        row = RoleRow(len(self.role_rows), list(certs), list(skills))
        row.watch(self._changed)
        row.remove_button.clicked.connect(lambda: self._remove_role(row))
        self.role_rows.append(row)
        self.fields.update(row.fields)
        self.roles_box.addWidget(row)
        self._sync_role_buttons()
        if focus and not self._loading:
            self._changed("roles")
            row.role_input.setFocus()
        return row

    def _remove_role(self, row: RoleRow) -> None:
        if len(self.role_rows) < 2:
            return
        index = self.role_rows.index(row)
        drafts = [r.draft() for i, r in enumerate(self.role_rows) if i != index]
        self._set_roles(drafts)
        self._changed("roles")

    def _set_roles(self, drafts: list[RoleDraft]) -> None:
        for row in self.role_rows:
            for key in row.fields:
                self.fields.pop(key, None)
            row.setParent(None)
            row.deleteLater()
        self.role_rows = []
        was = self._loading
        self._loading = True
        for draft in drafts or [RoleDraft()]:
            self._add_role(focus=False).set_draft(draft)
        self._loading = was
        self._sync_role_buttons()

    def _sync_role_buttons(self) -> None:
        many = len(self.role_rows) > 1
        for row in self.role_rows:
            row.remove_button.setVisible(many)
            row.remove_button.setAccessibleName(f"Remove role {row.index + 1}")

    # ----- page protocol
    def top_actions(self) -> list[QWidget]:
        """The help link."""
        return [self.how_this_works_button()]

    def focus_target(self) -> QWidget:
        """Start on the first field."""
        return self.program_input

    def snapshot(self) -> dict[str, Any]:
        """Back to the same shift (an unsaved form starts again)."""
        return {"shift_id": self._shift_id}

    def on_show(self, params: dict[str, Any]) -> None:
        """Load a blank form, or the shift being edited."""
        self._loading = True
        self._touched = set()
        self.clear_notices()
        self._shift_id = params.get("shift_id")
        overview = self.ctx.programs.overview()
        self._programs = [(row.program_id, row.name) for row in overview.rows]
        self.program_input.clear()
        for program_id, name in self._programs:
            self.program_input.addItem(name, program_id)
        editing = self._shift_id is not None
        self.title = "Edit shift" if editing else "New shift"
        self.heading.setText(self.title)
        self.set_title(self.title)
        self.submit.setText("Save changes" if editing else "Create shift")
        self.repeat.setVisible(not editing)
        today = self.ctx.clock.today()
        draft = self.ctx.shifts.draft_for(self._shift_id) if self._shift_id is not None else None
        if draft is not None:
            self._fill(draft)
        else:
            wanted = params.get("program_id")
            at = self.program_input.findData(wanted) if wanted is not None else 0
            self.program_input.setCurrentIndex(max(0, at))
            self.title_input.setText(
                self._programs[0][1] if self._programs and wanted is None else ""
            )
            if wanted is not None and at >= 0:
                self.title_input.setText(self.program_input.currentText())
            self.place_input.clear()
            self.date_input.set_value(today + timedelta(days=1))
            self.start_input.set_value(parse_time("9:00 am") or self.start_input.value())
            self.end_input.set_value(parse_time("12:00 pm") or self.end_input.value())
            self.repeat_input.setCurrentIndex(0)
            self.until_input.set_value(today + timedelta(days=50))
            self._set_roles([RoleDraft()])
        self._loading = False
        self._live()

    def _fill(self, draft: ShiftDraft) -> None:
        at = self.program_input.findData(draft.program_id)
        self.program_input.setCurrentIndex(max(0, at))
        self.title_input.setText(draft.title)
        self.place_input.setText(draft.place)
        day = parse_date(draft.date) or self.ctx.clock.today()
        self.date_input.set_value(day)
        self.start_input.set_value(parse_time(draft.start) or self.start_input.value())
        self.end_input.set_value(parse_time(draft.end) or self.end_input.value())
        self.repeat_input.setCurrentIndex(0)
        self._set_roles(list(draft.roles))

    # ----- live checking
    def _program_changed(self) -> None:
        if self._loading:
            return
        names = {name for _id, name in self._programs}
        if not self.title_input.text() or self.title_input.text() in names:
            self.title_input.setText(self.program_input.currentText())
        self._changed("program")

    def _date_moved(self) -> None:
        if self._loading:
            return
        day = self.date_input.value()
        if self.until_input.value() <= day:
            self.until_input.set_value(day + timedelta(days=49))
        self._changed("date")

    def _changed(self, key: str) -> None:
        if self._loading:
            return
        self._touched.add(key)
        self._live()

    def build_draft(self) -> ShiftDraft:
        """Everything typed so far, as text."""
        weekly = self.repeat_input.currentIndex() == 1 and self._shift_id is None
        return ShiftDraft(
            program_id=int(self.program_input.currentData() or 0),
            title=self.title_input.text(),
            place=self.place_input.text(),
            date=self.date_input.value().isoformat(),
            start=format_time(self.start_input.value()),
            end=format_time(self.end_input.value()),
            roles=tuple(row.draft() for row in self.role_rows),
            repeat_until=self.until_input.value().isoformat() if weekly else "",
        )

    def _live(self) -> None:
        draft = self.build_draft()
        issues = self.ctx.shifts.check_draft(draft, self._shift_id)
        self._show_issues(issues)
        weekly = bool(draft.repeat_until)
        self.until.setVisible(weekly)
        preview = self.ctx.shifts.preview_series(draft)
        if self._shift_id is None and preview.count:
            if weekly and preview.count > 1:
                self.repeat_input.setItemText(1, preview.repeats_text)
            else:
                self.repeat_input.setItemText(1, "Every week")
            self.creates.setText(preview.creates_text if weekly else "")
            self.creates.setVisible(weekly)
            self.submit.setText(
                f"Create {preview.count} shifts" if weekly and preview.count > 1 else "Create shift"
            )
        else:
            self.creates.setVisible(False)
        self._show_feasibility(draft)

    def _show_issues(self, issues: tuple[Issue, ...]) -> None:
        for each in self.fields.values():
            each.clear_messages()
        stray: list[str] = []
        first_per_field: dict[int, Issue] = {}
        for issue in issues:
            field = self.fields.get(issue.field)
            touched = issue.field in self._touched or "all" in self._touched
            if field is None:
                if "all" in self._touched or issue.field in self._touched:
                    stray.append(issue.message)
                continue
            if not touched or id(field) in first_per_field:
                continue
            first_per_field[id(field)] = issue
            (field.set_error if issue.level is Level.ERROR else field.set_warning)(issue.message)
        self.clear_notices()
        if stray:
            self.say("error", " ".join(stray))

    def _show_feasibility(self, draft: ShiftDraft) -> None:
        while self.side_lines.count():
            item = self.side_lines.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        result = self.ctx.shifts.feasibility(draft)
        if result.level == "none":
            self.side_lines.addWidget(
                Label(
                    "Fill in the program, date, times and a role. This panel then tells you "
                    "whether the shift will be easy to fill.",
                    "body",
                    wrap=True,
                )
            )
            return
        for line in result.lines:
            match = BOLD_START.match(line.text)
            if match and line.emphasis or match:
                head, tail = line.text[: match.end()], line.text[match.end() :]
                text = rich_text((head, True), (tail, False))
                label = Label(text, "body", wrap=True, rich=True)
                label.setAccessibleName(line.text)
            else:
                label = Label(line.text, "body_strong" if line.emphasis else "body", wrap=True)
            self.side_lines.addWidget(label)
            if line.action_label:
                link = Button(line.action_label, "link")
                link.clicked.connect(lambda: self.go("people"))
                self.side_lines.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)

    # ----- saving
    def _save(self, confirm: bool = False) -> None:
        self._touched.add("all")
        self._touched.update(self.fields)
        draft = self.build_draft()
        if draft.program_id == 0:
            self.program.set_error("Add a program first, then create the shift.")
            self.program_input.setFocus()
            return
        if self._shift_id is None:
            result: Any = self.ctx.shifts.create(draft, confirm)
        else:
            result = self.ctx.shifts.update(self._shift_id, draft, confirm)
        if self.show_result(result, self.fields, lambda: self._save(True)):
            first = result.value[0] if isinstance(result.value, tuple) else result.value
            self.go("coverage", shift_id=first)

    def _cancel(self) -> None:
        if self.app.shell.can_go_back:
            self.app.shell.back()
        else:
            self.go("coverage")

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Put the panel under the form when the window is too narrow for two columns."""
        wide = event.size().width() >= theme.current().s(760)
        direction = QBoxLayout.Direction.LeftToRight if wide else QBoxLayout.Direction.TopToBottom
        self.columns.setDirection(direction)
        self.side.setMaximumWidth(theme.current().s(300) if wide else 16777215)
        super().resizeEvent(event)

    def sizeHint(self) -> QSize:
        """Wide and tall enough for the form."""
        return QSize(theme.current().s(760), theme.current().s(680))
