"""One person's page: profile, certificates, shifts, hours, history and the actions on a record."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.models import VolunteerStatus
from turnout.services.people_views import PersonDetail, UpcomingRow
from turnout.ui import theme
from turnout.ui.pages import person_parts as parts
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import (
    PageFrame,
    actions_row,
    ask_save_path,
    clear_layout,
    copy_text,
    first_name,
    section,
    undo_then,
)
from turnout.ui.widgets import Button, EmptyState, Field, Label, Notice, TextInput


class PersonScreen(Screen):
    """Everything about one volunteer, for the coordinator only."""

    title = "Person"
    help_topic = "people"
    menu_key = "people"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.person_id = 0
        self.detail: PersonDetail | None = None
        self.frame = PageFrame(self, "Person")
        self.pin_field: Field | None = None
        self.pin_box = QVBoxLayout()
        back = Button("All people", "link", on_click=self.back_to_list)
        self.frame.body.insertWidget(0, back, 0, Qt.AlignmentFlag.AlignLeft)
        self.primary = Button("Edit profile", "primary", on_click=self._primary_clicked)

    # ----- showing
    def on_show(self, params: dict[str, Any]) -> None:
        """Load the person named in ``person_id`` and draw the page."""
        self.person_id = int(params.get("person_id", 0))
        self.clear_notices()
        self.redraw()

    def top_actions(self) -> list[QWidget]:
        """Edit is the main button (Restore when the person is archived)."""
        return [self.primary]

    def _primary_clicked(self) -> None:
        if self.detail is not None and self.detail.can_restore:
            self.restore()
        else:
            self.edit()

    def _update_primary(self) -> None:
        d = self.detail
        self.primary.setVisible(d is not None)
        if d is not None:
            self.primary.setText(
                f"Restore {first_name(d.name)}" if d.can_restore else "Edit profile"
            )

    def edit(self) -> None:
        """Open the edit form."""
        self.go("person_form", person_id=self.person_id)

    def redraw(self) -> None:
        """Draw the whole page again from the services."""
        d = self.ctx.people.detail(self.person_id)
        self.detail = d
        layout = self.frame.fresh()
        self.pin_field = None
        self._update_primary()
        if d is None:
            self.frame.set_heading("Person not found", "")
            state = EmptyState(
                "This record is not here",
                "It may have been removed by an undo. Go back to the list to find someone.",
                "Back to people",
            )
            state.action_clicked.connect(lambda: self.go("people"))
            layout.addWidget(state)
            return
        self.frame.set_heading(d.name, self._subtitle(d))
        layout.addWidget(self._actions(d))
        self._sections(layout, d)

    @staticmethod
    def _subtitle(d: PersonDetail) -> str:
        bits = [d.status_label, f"age {d.age}"]
        if d.area:
            bits.append(d.area)
        return ", ".join(bits)

    def _actions(self, d: PersonDetail) -> QWidget:
        name = first_name(d.name)
        buttons: list[QWidget] = []
        if not d.can_restore:
            buttons.append(
                Button(f"Copy message for {name}", "outline", on_click=self.copy_message)
            )
            buttons.append(Button(f"Set {name}'s PIN", "outline", on_click=self.show_pin))
        buttons.append(Button("Print service record", "outline", on_click=self.print_record))
        return actions_row(*buttons)

    def _manage(self, layout: QVBoxLayout, d: PersonDetail) -> None:
        """Quiet actions that change the record's standing, kept at the bottom."""
        name = first_name(d.name)
        buttons: list[QWidget] = []
        if d.status in (VolunteerStatus.ACTIVE, VolunteerStatus.INACTIVE):
            active = d.status is VolunteerStatus.ACTIVE
            label = f"Mark {name} inactive" if active else f"Mark {name} active"
            buttons.append(Button(label, "outline", on_click=lambda: self.set_active(not active)))
        if d.can_archive:
            buttons.append(Button(f"Archive {name}", "danger", on_click=self.archive))
        if buttons:
            inner = section(layout, "Manage this record")
            inner.addWidget(actions_row(*buttons))

    def back_to_list(self) -> None:
        """Back returns to the list as it was left; without history, open People."""
        shell = self.app.shell
        if shell.can_go_back:
            shell.back()
        else:
            self.go("people")

    def _sections(self, layout: QVBoxLayout, d: PersonDetail) -> None:
        weight = self.ctx.settings.get().weights.reliability
        self.pin_box = QVBoxLayout()
        self.pin_box.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.pin_box)
        if d.steps:
            steps = section(layout, "Applicant steps")
            for s in d.steps:
                steps.addWidget(Label(f"{s.label}: {s.done_label}", "body"))
            steps.addWidget(
                Button("Open the applicants board", "link", on_click=lambda: self.go("applicants")),
                0,
                Qt.AlignmentFlag.AlignLeft,
            )
        section(layout, "Hours and reliability").addWidget(parts.hours_block(d, weight))
        section(layout, "Contact").addWidget(parts.facts_grid(parts.contact_rows(d)))
        skills = section(layout, "Skills and interests")
        skills.addWidget(
            parts.facts_grid(
                [("Skills", ", ".join(d.skills)), ("Interests", ", ".join(d.interests))]
            )
        )
        certs = section(layout, "Certificates")
        if d.certificates:
            for widget in parts.certificate_rows(d.certificates):
                certs.addWidget(widget)
        else:
            certs.addWidget(Label("No certificates on file.", "body", "quiet"))
        free = section(layout, "When they are free")
        if d.availability:
            for line in d.availability:
                free.addWidget(Label(line, "body"))
        else:
            free.addWidget(Label("No free times listed.", "body", "quiet"))
        self._coming(layout, d)
        history = section(layout, "History")
        if d.history:
            history.addWidget(parts.history_table(d.history))
        else:
            history.addWidget(Label("No finished shifts yet.", "body", "quiet"))
        changes = section(layout, "Change history")
        if d.changes:
            changes.addWidget(parts.changes_table(d.changes))
        else:
            changes.addWidget(Label("No changes recorded.", "body", "quiet"))
        self._manage(layout, d)

    def _coming(self, layout: QVBoxLayout, d: PersonDetail) -> None:
        coming = section(layout, "Coming shifts")
        if d.upcoming:
            for widget in parts.upcoming_rows(d.name, d.upcoming, self.remove_booking):
                coming.addWidget(widget)
            return
        coming.addWidget(Label(d.upcoming_empty, "body", "quiet", wrap=True))
        if not d.can_restore:
            find = Button("Find a shift in Coverage", "link", on_click=lambda: self.go("coverage"))
            coming.addWidget(find, 0, Qt.AlignmentFlag.AlignLeft)

    # ----- actions
    def message_text(self) -> str:
        """The text to copy: the at-risk message if there is one, else a short check-in."""
        name = first_name(self.detail.name) if self.detail else ""
        for row in self.ctx.recruiting.at_risk():
            if row.volunteer_id == self.person_id:
                return row.message
        org = self.ctx.settings.get().org_name
        sender = self.session.name if self.session else org
        return (
            f"Hi {name}, this is {sender} at {org}. Thank you for volunteering with us. "
            "Do you have time for a shift soon? Reply and I will find one that suits you."
        )

    def copy_message(self) -> None:
        """Copy a ready-to-send message to the clipboard."""
        copy_text(self.message_text())
        self.frame.notice("success", "Message copied. Paste it into a text or an email.")

    def remove_booking(self, row: UpcomingRow) -> None:
        """Take the person off a coming shift, with Undo."""
        result = self.ctx.booking.remove(row.booking_id)
        if result.ok:
            undo_then(self, result, self.redraw)
            self.redraw()
        else:
            self._say_errors(result.errors)

    def archive(self, confirm: bool = False) -> None:
        """Archive the person. A warning about coming shifts asks once, inline."""
        result = self.ctx.people.archive(self.person_id, confirm_warnings=confirm)
        self.clear_notices()
        if result.ok:
            undo_then(self, result, self.redraw)
            self.redraw()
        elif result.needs_confirmation:
            text = " ".join(w.message for w in result.warnings)
            notice = Notice("warning", text, "Archive anyway")
            notice.action_clicked.connect(lambda: self.archive(True))
            self.notice_box.addWidget(notice)
        else:
            self._say_errors(result.errors)

    def restore(self) -> None:
        """Bring an archived person back, with Undo."""
        result = self.ctx.people.restore(self.person_id)
        if result.ok:
            undo_then(self, result, self.redraw)
            self.redraw()
        else:
            self._say_errors(result.errors)

    def set_active(self, active: bool) -> None:
        """Mark the person active or inactive (on a break)."""
        result = self.ctx.people.set_active(self.person_id, active)
        if result.ok:
            self.redraw()
            self.frame.notice("success", result.message or "Saved.")
        else:
            self._say_errors(result.errors)

    def print_record(self) -> None:
        """Save the service record as a PDF the volunteer can print or hand to a school."""
        d = self.detail
        if d is None:
            return
        suggested = f"{d.name} service record.pdf"
        path = ask_save_path(self, "Save service record", suggested, "PDF files (*.pdf)")
        if not path:
            return
        from turnout.ui.service_record_pdf import write_service_record  # loaded when needed

        record = self.ctx.reports.service_record(self.person_id)
        if record is None:
            self.frame.notice("error", "There is no record to print for this person.")
            return
        try:
            write_service_record(record, Path(path))
        except OSError:
            self.frame.notice("error", "The record could not be saved. Choose another folder.")
            return
        self.frame.notice("success", f"Saved the service record for {first_name(d.name)}.")

    # ----- PIN
    def show_pin(self) -> None:
        """Show the small form for a volunteer's 4-digit PIN."""
        clear_layout(self.pin_box)
        t = theme.current()
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(t.space(3))
        pin = TextInput("4 digits")
        pin.setEchoMode(TextInput.EchoMode.Password)
        pin.setMaxLength(4)
        pin.setFixedWidth(t.s(160))
        self.pin_field = Field("New PIN", pin)
        row.addWidget(self.pin_field)
        save = Button("Save PIN", "outline", on_click=self.save_pin)
        row.addWidget(save, 0, Qt.AlignmentFlag.AlignTop)
        row.addStretch(1)
        pin.returnPressed.connect(self.save_pin)
        self.pin_box.addWidget(holder)
        self.pin_box.addWidget(
            Label("The volunteer signs in with their name and this PIN.", "small", "quiet")
        )
        pin.setFocus()

    def save_pin(self) -> None:
        """Save the PIN; errors from the service appear under the field."""
        field = self.pin_field
        if field is None or not isinstance(field.input, TextInput):
            return
        result = self.ctx.accounts.set_pin(self.person_id, field.input.text())
        field.clear_messages()
        if result.ok:
            field.input.clear()
            self.frame.notice("success", "PIN saved. It is not shown again.")
            return
        field.set_error(result.errors[0].message if result.errors else "Enter 4 digits.")
        field.input.setFocus()

    def _say_errors(self, errors: Any) -> None:
        text = " ".join(e.message for e in errors) or "That did not work. Try again."
        self.frame.notice("error", text)
