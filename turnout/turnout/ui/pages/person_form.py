"""The form for adding or editing a person or an applicant, with every check from the services."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCompleter, QHBoxLayout, QWidget

from turnout.domain.issues import Issue, Level
from turnout.domain.validation import VolunteerDraft
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import PageFrame, refresh_current, section, undo_then
from turnout.ui.pages.person_form_parts import AvailabilityRows, CertificateRows
from turnout.ui.widgets import Button, ChipSelect, Field, Label, TextInput

DATE_HINT = "Month, day, year, such as 4/17/2011."
EMAIL_TAKEN = "email_taken"
LIVE_FIELDS = ("name", "email", "phone", "birth_date", "emergency_name", "emergency_phone")


def _split(text: str) -> list[str]:
    """Words typed with commas between them, trimmed, with blanks dropped."""
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


def _merge(chosen: list[str], extra: str) -> tuple[str, ...]:
    """Chosen chips plus typed extras, without repeats (ignoring capital letters)."""
    seen: dict[str, str] = {}
    for item in [*chosen, *_split(extra)]:
        seen.setdefault(item.lower(), item)
    return tuple(seen.values())


class PersonFormScreen(Screen):
    """Add a person or applicant, or edit an existing record."""

    title = "Add person"
    help_topic = "people"
    menu_key = "people"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.person_id: int | None = None
        self.as_applicant = False
        self.frame = PageFrame(self, "Add person")
        self.fields: dict[str, Field] = {}
        self._existing_id: int | None = None

    # ----- building
    def _build(self) -> None:
        """Draw the form again, so skills and certificate types added elsewhere are offered."""
        t = theme.current()
        layout = self.frame.fresh()
        self.fields = {}
        skills, cert_types, causes, areas = self.ctx.people.vocabulary()
        self.name = TextInput()
        self.email = TextInput("name@example.org")
        self.phone = TextInput("(555) 555-0142")
        self.birth = TextInput("4/17/2011")
        self.area = TextInput()
        completer = QCompleter(list(areas), self.area)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.area.setCompleter(completer)
        self.emergency_name = TextInput()
        self.emergency_phone = TextInput("(555) 555-0142")
        self.goal = TextInput("40")
        specs: list[tuple[str, str, str, TextInput, bool, str]] = [
            ("name", "Full name", "", self.name, False, ""),
            ("email", "Email", "", self.email, True, ""),
            ("phone", "Phone", "", self.phone, True, ""),
            ("birth_date", "Birth date", "", self.birth, False, DATE_HINT),
            ("area", "Area", "", self.area, True, "The neighborhood they live in or serve."),
            ("emergency_name", "Name", "", self.emergency_name, True, ""),
            ("emergency_phone", "Phone", "", self.emergency_phone, True, ""),
            ("goal_hours", "Hours goal", "", self.goal, True, "For example 40 service hours."),
        ]
        for key, label, _, widget, optional, hint in specs:
            self.fields[key] = Field(label, widget, optional=optional, hint=hint)
        self.fields["emergency_name"].input.setAccessibleName("Emergency contact name")
        self.fields["emergency_phone"].input.setAccessibleName("Emergency contact phone")

        about = section(layout, "About them")
        about.addWidget(self.fields["name"])
        about.addLayout(self._pair("email", "phone"))
        self.email_link = Button("", "link")
        self.email_link.hide()
        self.email_link.clicked.connect(self._open_existing)
        about.addWidget(self.email_link, 0, Qt.AlignmentFlag.AlignLeft)
        about.addLayout(self._pair("birth_date", "area"))

        contact = section(layout, "Emergency contact")
        contact.addWidget(Label("Needed for volunteers under 18.", "small", "quiet", wrap=True))
        contact.addLayout(self._pair("emergency_name", "emergency_phone"))

        what = section(layout, "Skills and interests")
        self.skill_chips = ChipSelect([(s, s) for s in skills])
        self.skill_chips.setAccessibleName("Skills")
        self.skills_extra = TextInput("Other skills, separated by commas")
        self.interest_chips = ChipSelect([(c, c) for c in causes])
        self.interest_chips.setAccessibleName("Interests")
        self.interests_extra = TextInput("Other interests, separated by commas")
        for label, chips, extra in (
            ("Skills", self.skill_chips, self.skills_extra),
            ("Interests", self.interest_chips, self.interests_extra),
        ):
            what.addWidget(Label(label, "label"))
            if chips.selected() or label == "Skills" and skills or label == "Interests" and causes:
                what.addWidget(chips)
            what.addWidget(Field(f"Add other {label.lower()}", extra, optional=True))

        cert_section = section(layout, "Certificates")
        self.certificates = CertificateRows(cert_types)
        self.fields["certificates"] = Field(
            "Certificates and training", self.certificates, optional=True
        )
        cert_section.addWidget(self.fields["certificates"])

        free = section(layout, "When they are free")
        self.availability = AvailabilityRows()
        self.fields["availability"] = Field("Weekly free times", self.availability, optional=True)
        free.addWidget(self.fields["availability"])

        goal = section(layout, "Goal")
        goal.addWidget(self.fields["goal_hours"])

        buttons = QHBoxLayout()
        buttons.setSpacing(t.space(3))
        self.save_button = Button("Add person", "primary", on_click=lambda: self.save())
        self.cancel_button = Button("Cancel", "outline", on_click=self.cancel)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.watch_edits()
        self.bind_enter(self.save_button)
        for key in LIVE_FIELDS:
            box = self.fields[key].input
            if isinstance(box, TextInput):
                box.editingFinished.connect(lambda k=key: self._check_one(k))

    def _pair(self, left: str, right: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(theme.current().space(4))
        row.addWidget(self.fields[left], 1, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.fields[right], 1, Qt.AlignmentFlag.AlignTop)
        return row

    # ----- showing
    def on_show(self, params: dict[str, Any]) -> None:
        """Start empty, or fill in the person being edited."""
        self.person_id = params.get("person_id")
        self.as_applicant = bool(params.get("as_applicant", False))
        self.clear_notices()
        self._build()
        self._clear_messages()
        draft = VolunteerDraft()
        heading = "Add applicant" if self.as_applicant else "Add person"
        label = heading
        subtitle = "Everything is needed unless it says optional."
        if self.person_id is not None:
            detail = self.ctx.people.detail(self.person_id)
            if detail is not None:
                draft = detail.draft
                heading = f"Edit {detail.name}"
                label = "Save changes"
        self.frame.set_heading(heading, subtitle)
        self.save_button.setText(label)
        self._fill(draft)

    def snapshot(self) -> dict[str, Any]:
        """Back reopens the form for the same person."""
        return {"person_id": self.person_id, "as_applicant": self.as_applicant}

    def focus_target(self) -> QWidget:
        """Start in the name field."""
        return self.name

    def _fill(self, d: VolunteerDraft) -> None:
        self.name.setText(d.name)
        self.email.setText(d.email)
        self.phone.setText(d.phone)
        self.birth.setText(d.birth_date)
        self.area.setText(d.area)
        self.emergency_name.setText(d.emergency_name)
        self.emergency_phone.setText(d.emergency_phone)
        self.goal.setText(d.goal_hours)
        self.skill_chips.set_selected(list(d.skills))
        self.interest_chips.set_selected(list(d.interests))
        self.skills_extra.clear()
        self.interests_extra.clear()
        self.certificates.set_drafts(d.certificates)
        self.availability.set_drafts(d.availability)

    def _clear_messages(self) -> None:
        for field in self.fields.values():
            field.clear_messages()
        self.email_link.hide()
        self._existing_id = None

    # ----- reading the form
    def draft(self) -> VolunteerDraft:
        """Everything typed, as text, for the services to check."""
        return VolunteerDraft(
            name=self.name.text(),
            email=self.email.text(),
            phone=self.phone.text(),
            birth_date=self.birth.text(),
            area=self.area.text(),
            emergency_name=self.emergency_name.text(),
            emergency_phone=self.emergency_phone.text(),
            skills=_merge(self.skill_chips.selected(), self.skills_extra.text()),
            interests=_merge(self.interest_chips.selected(), self.interests_extra.text()),
            certificates=self.certificates.drafts(),
            availability=self.availability.drafts(),
            goal_hours=self.goal.text(),
        )

    # ----- checking while typing
    def _check_one(self, key: str) -> None:
        """Check one field when the person leaves it, so mistakes show early."""
        field = self.fields[key]
        field.clear_messages()
        box = field.input
        if isinstance(box, TextInput) and not box.text().strip():
            return  # an untouched field is not a mistake yet; Save reports what is missing
        issues = self.ctx.people.check_draft(self.draft(), self.person_id)
        for issue in issues:
            if issue.field == key:
                self._show(field, issue)
        if key == "email":
            self._offer_existing(issues)

    @staticmethod
    def _show(field: Field, issue: Issue) -> None:
        if issue.level is Level.ERROR:
            field.set_error(issue.message)
        else:
            field.set_warning(issue.message)

    # ----- duplicate email
    def _offer_existing(self, issues: tuple[Issue, ...] | Any) -> None:
        """When the email belongs to someone else, offer to open that record."""
        self.email_link.hide()
        self._existing_id = None
        taken = next((i for i in issues if i.code == EMAIL_TAKEN), None)
        if taken is None:
            return
        owner_id = getattr(taken, "related_id", None)
        if owner_id is None:
            return
        owner = taken.message.split(" already uses")[0]
        self._existing_id = int(owner_id)
        self.email_link.setText(f"Open {owner.split(' ')[0]}'s record")
        self.email_link.setAccessibleName(f"Open the existing record for {owner}")
        self.email_link.show()

    def _open_existing(self) -> None:
        if self._existing_id is not None:
            self.go("person", person_id=self._existing_id)

    # ----- saving
    def save(self, confirm: bool = False) -> None:
        """Ask the service to save. Errors go under their fields; warnings ask once."""
        draft = self.draft()
        if self.person_id is None:
            result = self.ctx.people.create(draft, confirm, self.as_applicant)
        else:
            result = self.ctx.people.update(self.person_id, draft, confirm)
        self.email_link.hide()
        if result.ok:
            self.clear_notices()
            for field in self.fields.values():
                field.clear_messages()
            undo_then(self, result, lambda: refresh_current(self))
            self.go("person", person_id=result.value)
            return
        self.show_result(result, self.fields, lambda: self.save(True))
        self._offer_existing(result.errors)
        if self.notice_box.count():  # the "Save anyway" notice sits at the top of the page
            self.frame.scroll.verticalScrollBar().setValue(0)

    def cancel(self) -> None:
        """Leave without saving."""
        shell = self.app.shell
        if shell.can_go_back:
            shell.back()
        else:
            self.go("people")
