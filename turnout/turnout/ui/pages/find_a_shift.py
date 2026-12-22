"""Find a shift: the volunteer's home, with open shifts that suit them and why."""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QWidget

from turnout.services.volunteer_views import FindAShift, Suggestion
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.volunteer_common import (
    ProgressCard,
    ShiftLine,
    add_heading,
    build_body,
    clear_layout,
    column_layout,
    with_refresh,
)
from turnout.ui.widgets import Button, EmptyState, Label


def first_sentence(text: str) -> str:
    """The first sentence of a reason, so each row stays short."""
    end = text.find(". ")
    return text if end < 0 else text[: end + 1]


class FindAShiftScreen(Screen):
    """Shows suggestions with reasons, signs the volunteer up and offers Undo."""

    title = "Find a shift"
    help_topic = "find_a_shift"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._week: date | None = None
        self.sign_up_buttons: list[Button] = []
        self.body_scroll = build_body(self)
        self.heading, self.subheading = add_heading(self, self.body_scroll, "Find a shift")
        t = theme.current()
        self.card = ProgressCard("Hours toward your goal")
        self.body_scroll.content.addWidget(self.card)
        arrows = QHBoxLayout()
        arrows.setSpacing(t.space(2))
        self.week_label = Label("", "body_strong")
        self.previous = Button("Earlier week", "outline")
        self.this_week = Button("This week", "outline")
        self.next = Button("Later week", "outline")
        arrows.addWidget(self.week_label, 1)
        for button in (self.previous, self.this_week, self.next):
            arrows.addWidget(button)
        self.body_scroll.content.addLayout(arrows)
        self.previous.clicked.connect(lambda: self._move(-1))
        self.next.clicked.connect(lambda: self._move(1))
        self.this_week.clicked.connect(lambda: self._move(0))
        self.list_box = QWidget()
        self.list_layout = column_layout(self.list_box)
        self.body_scroll.content.addWidget(self.list_box)
        self.hidden_note = Label("", "body", "quiet", wrap=True)
        self.body_scroll.content.addWidget(self.hidden_note)
        self.body_scroll.content.addStretch(1)

    def focus_target(self) -> QWidget:
        """The first Sign up button, so a keyboard user can act at once."""
        return self.sign_up_buttons[0] if self.sign_up_buttons else self.body_scroll

    def snapshot(self) -> dict[str, Any]:
        """The week on screen, so Back returns to it."""
        return {"week": self._week}

    def on_show(self, params: dict[str, Any]) -> None:
        """Load the week named in ``params`` or the current week."""
        week = params.get("week")
        self._week = week if isinstance(week, date) else None
        self.clear_notices()
        self.refresh()

    def _move(self, step: int) -> None:
        home = self._home()
        if home is None:
            return
        self._week = None if step == 0 else (home.previous_week if step < 0 else home.next_week)
        self.refresh()

    def _home(self) -> FindAShift | None:
        return self.ctx.volunteer.home(self.session, self._week) if self.session else None

    def refresh(self) -> None:
        """Rebuild the greeting, the progress card and the list of suggestions."""
        home = self._home()
        clear_layout(self.list_layout)
        self.sign_up_buttons = []
        if home is None:
            self.heading.setText("Find a shift")
            self.card.hide()
            self.list_layout.addWidget(
                EmptyState("Sign in as a volunteer", "Find a shift is for volunteers.")
            )
            return
        self._week = home.week_start
        self.heading.setText(home.greeting)
        self.card.show()
        self.card.show_progress(
            home.hours_done,
            home.goal_hours,
            home.progress_label,
            home.goal_text,
            f"{home.progress_label} {home.goal_text}".strip(),
        )
        self.card.show_side("Your next shift" if home.next_shift else "", home.next_shift)
        self.week_label.setText(f"Week of {home.week_start:%B} {home.week_start.day}")
        self.previous.setAccessibleName("Show the earlier week")
        self.next.setAccessibleName("Show the later week")
        if not home.suggestions:
            empty = EmptyState(
                "Nothing to suggest this week", home.empty_text, "Look at the later week"
            )
            empty.action_clicked.connect(lambda: self._move(1))
            self.list_layout.addWidget(empty)
        for suggestion in home.suggestions:
            self.list_layout.addWidget(self._row(suggestion))
        self.hidden_note.setText(home.hidden_text)
        self.hidden_note.setVisible(bool(home.hidden_text))

    def _row(self, s: Suggestion) -> ShiftLine:
        button = Button(s.sign_up_label or "Sign up", "primary")
        button.setAccessibleName(f"Sign up for {s.heading}, {s.date_label}")
        button.clicked.connect(lambda _=False, role=s.role_id: self._sign_up(role))
        self.sign_up_buttons.append(button)
        return ShiftLine(
            s.date_label,
            s.time_label,
            s.heading,
            [(s.place_line, "quiet"), (first_sentence(s.reason), None)],
            button,
        )

    def _sign_up(self, role_id: int, confirm: bool = False) -> None:
        if self.session is None:
            return
        result = self.ctx.volunteer.sign_up(self.session, role_id, confirm)
        retry = lambda: self._sign_up(role_id, True)  # noqa: E731 - one short callback
        if result.ok:
            self.refresh()
            self.show_result(with_refresh(result, self.refresh), {}, retry)
        else:
            self.show_result(result, {}, retry)
