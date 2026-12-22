"""The People screen: search and filter everyone, and the At risk, Expiring and Archived lists."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.models import VolunteerStatus
from turnout.services.people_views import PeopleFilter
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import (
    PageFrame,
    PeopleListView,
    actions_row,
    clear_layout,
    copy_text,
    first_name,
    undo_then,
)
from turnout.ui.widgets import (
    Button,
    ChipSelect,
    ComboBox,
    EmptyState,
    Field,
    FlowLayout,
    Label,
    PersonRow,
    SearchBox,
)

VIEWS = (
    ("all", "Everyone"),
    ("at_risk", "At risk"),
    ("expiring", "Expiring certificates"),
    ("archived", "Archived"),
)
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
STATUS_CHOICES = (
    ("", "Any status", None),
    ("active", "Active", VolunteerStatus.ACTIVE),
    ("inactive", "Inactive", VolunteerStatus.INACTIVE),
    ("applicant", "Applicants", VolunteerStatus.APPLICANT),
)
SUBTITLES = {
    "at_risk": "Regular volunteers who have gone quiet compared with their own usual pattern.",
    "expiring": "Certificates that end in the next 30 days. Ask for a new one before the date.",
    "archived": "Archived people keep their hours. Restore someone to bring them back.",
}


class PeopleScreen(Screen):
    """Everyone, with search as you type, combined filters and three smaller lists."""

    title = "People"
    help_topic = "people"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.view = "all"
        self.frame = PageFrame(self, "People")
        t = theme.current()
        self.tabs = ChipSelect([(k, label) for k, label in VIEWS], exclusive=True)
        self.tabs.setAccessibleName("View")
        self.tabs.set_selected(["all"])
        self.tabs.changed.connect(self._tab_changed)
        self.frame.add(
            actions_row(
                Button("Applicants", "outline", on_click=lambda: self.go("applicants")),
                Button("Import people", "outline", on_click=lambda: self.go("import_people")),
            )
        )
        self.frame.add(self.tabs)
        self.filters = self._build_filters()
        self.frame.add(self.filters)
        self.count_row = QWidget()
        row = QHBoxLayout(self.count_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(t.space(3))
        self.count_label = Label("", "body_strong")
        self.clear_button = Button("Clear filters", "link", on_click=self.clear_filters)
        row.addWidget(self.count_label)
        row.addWidget(self.clear_button)
        row.addStretch(1)
        self.frame.add(self.count_row)
        self.list = PeopleListView("People")
        self.list.opened.connect(self.open_person)
        self.frame.add(self.list)
        self.empty_box = QWidget()
        QVBoxLayout(self.empty_box).setContentsMargins(0, 0, 0, 0)
        self.frame.add(self.empty_box)
        self.other = QWidget()
        QVBoxLayout(self.other).setContentsMargins(0, 0, 0, 0)
        self.frame.add(self.other)
        self._loading = False

    # ----- building
    def _build_filters(self) -> QWidget:
        t = theme.current()
        holder = QWidget()
        flow = FlowLayout(holder, t.space(4))
        self.search = SearchBox("Name, email or skill", "Search people")
        self.search.setMinimumWidth(t.s(230))
        self.skill = ComboBox(["Any skill"])
        self.status = ComboBox([label for _, label, _ in STATUS_CHOICES])
        self.day = ComboBox(["Any day", *WEEKDAYS])
        for label, widget, width in (
            ("Search", self.search, 230),
            ("Skill", self.skill, 170),
            ("Status", self.status, 170),
            ("Free on", self.day, 140),
        ):
            widget.setFixedWidth(t.s(width))
            flow.addWidget(Field(label, widget))
        self.search.textChanged.connect(self.refresh_list)
        for box in (self.skill, self.status, self.day):
            box.currentIndexChanged.connect(self.refresh_list)
        return holder

    def top_actions(self) -> list[QWidget]:
        """Add person is the one main button; at large text more buttons would not fit."""
        return [Button("Add person", "primary", on_click=lambda: self.go("person_form"))]

    def focus_target(self) -> QWidget:
        """Start in the search box on the Everyone view."""
        return self.search if self.view == "all" else self.tabs

    # ----- showing
    def on_show(self, params: dict[str, Any]) -> None:
        """Open on the requested view, restoring filters when coming back."""
        self.clear_notices()
        self.view = params.get("view", "all")
        self._loading = True
        self.tabs.set_selected([self.view])
        skills = self.ctx.people.search().skills
        self.skill.clear()
        self.skill.addItems(["Any skill", *skills])
        self.search.setText(params.get("text", ""))
        self._pick(self.skill, params.get("skill", ""))
        self._pick(self.status, params.get("status", ""), STATUS_CHOICES)
        day = params.get("free_day")
        self.day.setCurrentIndex(0 if day is None else day + 1)
        self._loading = False
        self.refresh()

    def snapshot(self) -> dict[str, Any]:
        """The view and filters, so Back reopens the list where it was left."""
        flt = self._filter()
        status = next((k for k, _, s in STATUS_CHOICES if s in flt.statuses and s), "")
        return {
            "view": self.view,
            "text": flt.text,
            "skill": flt.skill,
            "status": status,
            "free_day": flt.free_day,
        }

    @staticmethod
    def _pick(box: ComboBox, value: str, choices: Any = None) -> None:
        if choices is None:
            index = box.findText(value) if value else 0
        else:
            index = next((i for i, c in enumerate(choices) if c[0] == value), 0)
        box.setCurrentIndex(max(index, 0))

    def _filter(self) -> PeopleFilter:
        skill = self.skill.currentText() if self.skill.currentIndex() > 0 else ""
        status = STATUS_CHOICES[max(self.status.currentIndex(), 0)][2]
        day = self.day.currentIndex() - 1
        return PeopleFilter(
            self.search.text().strip(),
            skill,
            (status,) if status else (),
            day if day >= 0 else None,
        )

    def _is_filtered(self) -> bool:
        flt = self._filter()
        return bool(flt.text or flt.skill or flt.statuses or flt.free_day is not None)

    def _tab_changed(self) -> None:
        if self._loading:
            return
        chosen = self.tabs.selected()
        if not chosen:  # pressing the chosen tab again must not leave nothing chosen
            self.tabs.set_selected([self.view])
            return
        self.view = chosen[0]
        self.clear_notices()
        self.refresh()

    def clear_filters(self) -> None:
        """Reset search and every filter, and put focus back in the search box."""
        self._loading = True
        self.search.clear()
        self.skill.setCurrentIndex(0)
        self.status.setCurrentIndex(0)
        self.day.setCurrentIndex(0)
        self._loading = False
        self.refresh_list()
        self.search.setFocus()

    def refresh(self) -> None:
        """Show the current view."""
        everyone = self.view == "all"
        for widget in (self.filters, self.count_row):
            widget.setVisible(everyone)
        self.list.setVisible(everyone)
        self.empty_box.setVisible(everyone)
        self.other.setVisible(not everyone)
        if everyone:
            self.frame.set_heading("People", "")
            self.refresh_list()
        else:
            self._show_other()

    def refresh_list(self) -> None:
        """Run the search again (called for every key typed)."""
        if self._loading or self.view != "all":
            return
        result = self.ctx.people.search(self._filter())
        filtered = self._is_filtered()
        self.list.set_rows(result.rows)
        count = result.count_text
        if filtered:
            count = "1 person matches" if len(result.rows) == 1 else f"{count} match"
        self.count_label.setText(count)
        self.clear_button.setVisible(filtered)
        self.frame.set_heading("People", "" if not filtered else "Filters are on.")
        self._fill_empty(result.empty_text, filtered, not result.rows)
        self.list.setVisible(bool(result.rows))

    def _fill_empty(self, hint: str, filtered: bool, empty: bool) -> None:
        layout = self.empty_box.layout()
        assert isinstance(layout, QVBoxLayout)
        clear_layout(layout)
        if not empty:
            return
        if filtered:
            message = hint.removeprefix("No one matches. ") or "Try fewer filters."
            state = EmptyState("No one matches", message, "Clear filters")
            state.action_clicked.connect(self.clear_filters)
        else:
            state = EmptyState(
                "No volunteers yet",
                "Add your first person, or import a sign-up sheet to start.",
                "Add person",
            )
            state.action_clicked.connect(lambda: self.go("person_form"))
        layout.addWidget(state)

    def open_person(self, volunteer_id: int) -> None:
        """Open a person's page."""
        self.go("person", person_id=volunteer_id)

    # ----- the other three views
    def _show_other(self) -> None:
        layout = self.other.layout()
        assert isinstance(layout, QVBoxLayout)
        clear_layout(layout)
        self.frame.set_heading("People", SUBTITLES[self.view])
        build = {
            "at_risk": self._at_risk,
            "expiring": self._expiring,
            "archived": self._archived,
        }[self.view]
        build(layout)

    def _empty(self, layout: QVBoxLayout, title: str, message: str) -> None:
        layout.addWidget(EmptyState(title, message))

    def _record_button(self, volunteer_id: int, name: str) -> Button:
        button = Button(f"Open {first_name(name)}'s record", "link")
        button.clicked.connect(lambda: self.open_person(volunteer_id))
        return button

    def _at_risk(self, layout: QVBoxLayout) -> None:
        rows = self.ctx.recruiting.at_risk()
        if not rows:
            self._empty(
                layout,
                "No one has gone quiet",
                "Regular volunteers appear here when they stop coming for much longer "
                "than their own usual gap.",
            )
            return
        layout.addWidget(Label(f"{len(rows)} to check on", "body_strong"))
        for r in rows:
            card = PersonRow(r.name, r.reason)
            copy = Button(f"Copy message for {first_name(r.name)}", "link")
            copy.clicked.connect(lambda _=False, row=r: self._copy(row.message, row.name))
            card.add_widget(actions_row(copy, self._record_button(r.volunteer_id, r.name)), 6)
            layout.addWidget(card)

    def _copy(self, message: str, name: str) -> None:
        copy_text(message)
        self.clear_notices()
        self.frame.notice(
            "success", f"Message for {first_name(name)} copied. Paste it into a text."
        )

    def _expiring(self, layout: QVBoxLayout) -> None:
        rows = self.ctx.recruiting.expiring_certificates()
        if not rows:
            self._empty(
                layout,
                "No certificates are ending soon",
                "Nothing ends in the next 30 days. Certificates show here as their dates near.",
            )
            return
        layout.addWidget(Label(f"{len(rows)} ending in the next 30 days", "body_strong"))
        for r in rows:
            days = "today" if r.days_left == 0 else f"in {r.days_left} days"
            if r.days_left == 1:
                days = "tomorrow"
            card = PersonRow(r.name, f"{r.cert_type} ends {r.expires_label}, {days}.")
            card.add_widget(self._record_button(r.volunteer_id, r.name), 4)
            layout.addWidget(card)

    def _archived(self, layout: QVBoxLayout) -> None:
        rows = self.ctx.people.archived()
        if not rows:
            self._empty(
                layout,
                "No one is archived",
                "Archive someone from their page when they leave. Their hours stay in reports.",
            )
            return
        layout.addWidget(Label(f"{len(rows)} archived", "body_strong"))
        for r in rows:
            card = PersonRow(r.name, f"{r.hours_label} kept on record.")
            restore = Button(f"Restore {first_name(r.name)}", "link")
            restore.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            restore.clicked.connect(lambda _=False, row=r: self._restore(row.volunteer_id))
            card.add_widget(actions_row(restore, self._record_button(r.volunteer_id, r.name)), 6)
            layout.addWidget(card)

    def _restore(self, volunteer_id: int) -> None:
        result = self.ctx.people.restore(volunteer_id)
        if result.ok:
            undo_then(self, result, self.refresh)
            self.refresh()
        else:
            self.frame.notice("error", result.errors[0].message if result.errors else "Try again.")
