"""My schedule: the volunteer's coming shifts, and a way to cancel one with Undo."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QWidget

from turnout.services.volunteer_views import MyShift
from turnout.ui.pages.base import Screen
from turnout.ui.pages.volunteer_common import (
    ShiftLine,
    add_heading,
    build_body,
    clear_layout,
    column_layout,
    with_refresh,
)
from turnout.ui.widgets import Button, EmptyState


class MyScheduleScreen(Screen):
    """Lists coming shifts. "Can't make it" cancels the booking and offers Undo."""

    title = "My schedule"
    help_topic = "my_schedule"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.cancel_buttons: list[Button] = []
        self.body_scroll = build_body(self)
        self.heading, self.subheading = add_heading(self, self.body_scroll, "My schedule")
        self.list_box = QWidget()
        self.list_layout = column_layout(self.list_box)
        self.body_scroll.content.addWidget(self.list_box)
        self.body_scroll.content.addStretch(1)

    def focus_target(self) -> QWidget:
        """The first Can't make it button, or the page."""
        return self.cancel_buttons[0] if self.cancel_buttons else self.body_scroll

    def on_show(self, params: dict[str, Any]) -> None:
        """Load the coming shifts."""
        self.clear_notices()
        self.refresh()

    def refresh(self) -> None:
        """Rebuild the list from the service."""
        clear_layout(self.list_layout)
        self.cancel_buttons = []
        schedule = self.ctx.volunteer.schedule(self.session) if self.session else None
        if schedule is None:
            self.list_layout.addWidget(
                EmptyState("Sign in as a volunteer", "My schedule is for volunteers.")
            )
            return
        count = len(schedule.upcoming)
        self.heading.setText("My schedule")
        self.subheading.setText(f"{count} coming {'shift' if count == 1 else 'shifts'}")
        self.subheading.setVisible(count > 0)
        if not schedule.upcoming:
            empty = EmptyState("No coming shifts", schedule.empty_text, "Find a shift")
            empty.action_clicked.connect(lambda: self.go("find_a_shift"))
            self.list_layout.addWidget(empty)
            return
        for shift in schedule.upcoming:
            self.list_layout.addWidget(self._row(shift))

    def _row(self, shift: MyShift) -> ShiftLine:
        action = None
        if shift.can_cancel:
            action = Button("Can't make it", "outline")
            action.setAccessibleName(f"Can't make it: {shift.title}, {shift.date_label}")
            action.clicked.connect(lambda _=False, b=shift.booking_id: self._cancel(b))
            self.cancel_buttons.append(action)
        return ShiftLine(
            shift.date_label,
            shift.time_label,
            f"{shift.title}: {shift.role_name}",
            [(shift.place, "quiet")],
            action,
            shift.status_label,
        )

    def _cancel(self, booking_id: int) -> None:
        if self.session is None:
            return
        result = self.ctx.volunteer.cancel(self.session, booking_id)
        if result.ok:
            self.refresh()
            self.show_result(with_refresh(result, self.refresh), {}, lambda: None)
        else:
            self.show_result(result, {}, lambda: None)
