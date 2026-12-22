"""Check-in: large name cards for people to tap on the day. No menu; a password leaves it."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from turnout.services.views import CheckInEntry
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.widgets import (
    Button,
    CheckInCard,
    EmptyState,
    Field,
    Label,
    ScrollPage,
    SearchBox,
    SectionCard,
    TextInput,
)


class CheckInScreen(Screen):
    """Volunteers find their own name and tap Check in. The coordinator password leaves."""

    title = "Check-in"
    help_topic = "check-in"
    show_chrome = False

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._shift_id: int | None = None
        self._cards: list[tuple[CheckInEntry, CheckInCard]] = []
        self._columns = 2
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        page = ScrollPage()
        outer.addWidget(page)
        column = page.content
        t = theme.current()
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.heading = Label("", "kiosk_title", elide=True)
        self.subtitle = Label("", "kiosk_text", "quiet", wrap=True)
        titles.addWidget(self.heading)
        titles.addWidget(self.subtitle)
        head.addLayout(titles, 1)
        self.leave_button = Button("Coordinator sign-in", "outline")
        self.leave_button.clicked.connect(self._toggle_leave)
        side = QVBoxLayout()
        side.addWidget(self.leave_button)
        self.how_button = self.inline_help_button(
            "Find your name and tap Check in. Type a few letters of your name to find it "
            "faster. If your name is not here, ask the coordinator."
        )
        side.addWidget(self.how_button, 0, Qt.AlignmentFlag.AlignRight)
        head.addLayout(side)
        column.addLayout(head)
        self.leave_card = SectionCard("Leave check-in")
        self.password_input = TextInput()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password = Field("Coordinator password", self.password_input)
        row = QHBoxLayout()
        self.leave_now = Button("Leave check-in", "primary")
        self.stay = Button("Stay here", "outline")
        row.addWidget(self.leave_now)
        row.addWidget(self.stay)
        row.addStretch(1)
        self.leave_card.body.addWidget(self.password)
        self.leave_card.body.addLayout(row)
        self.leave_card.hide()
        self.leave_card.setMaximumWidth(t.s(480))
        column.addWidget(self.leave_card)
        self.leave_now.clicked.connect(self._leave)
        self.password_input.returnPressed.connect(self._leave)
        self.stay.clicked.connect(self._toggle_leave)
        self.search = SearchBox("Type your name", "Type your name to find your card")
        self.search.textChanged.connect(self._filter)
        column.addWidget(self.search)
        column.addLayout(self.notice_box)
        self.grid_holder = QWidget()
        self.grid = QGridLayout(self.grid_holder)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(t.space(4))
        column.addWidget(self.grid_holder)
        self.empty = EmptyState("No one is booked yet", "")
        column.addWidget(self.empty)
        column.addStretch(1)

    def focus_target(self) -> QWidget:
        """Start in the name box, so people can type to find their card."""
        return self.search

    def snapshot(self) -> dict[str, Any]:
        """Stay on the same shift."""
        return {"shift_id": self._shift_id}

    def on_show(self, params: dict[str, Any]) -> None:
        """Load the roster for the shift."""
        self._shift_id = params.get("shift_id", self._shift_id)
        self.leave_card.hide()
        self.password_input.clear()
        self.password.clear_messages()
        self.clear_notices()
        self.search.clear()
        self._load()

    def _load(self) -> None:
        roster = self.ctx.attendance.check_in_roster(self._shift_id) if self._shift_id else None
        self._cards = []
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        if roster is None:
            self.heading.setText("Check-in")
            self.subtitle.setText("This shift could not be found.")
            self.empty.setVisible(False)
            return
        self.set_title(f"Check-in: {roster.title}")
        self.heading.setText(roster.title)
        self.subtitle.setText(roster.subtitle)
        self.empty.set_text("No one is booked yet", roster.empty_text)
        self.empty.setVisible(not roster.entries)
        for entry in sorted(roster.entries, key=lambda e: e.name):
            card = CheckInCard(entry.name, entry.role_name, entry.checked_in)
            if entry.late:
                card.done_label.setText("\u2713 Checked in late")
            card.check_in_requested.connect(lambda e=entry: self._check_in(e))
            self._cards.append((entry, card))
        self._arrange()
        self._filter(self.search.text())

    def _arrange(self) -> None:
        while self.grid.count():
            self.grid.takeAt(0)
        for index, (_entry, card) in enumerate(self._cards):
            self.grid.addWidget(card, index // self._columns, index % self._columns)
        for c in range(2):
            self.grid.setColumnStretch(c, 1 if c < self._columns else 0)

    def _filter(self, text: str) -> None:
        wanted = " ".join(text.lower().split())
        for entry, card in self._cards:
            card.setVisible(wanted in entry.name.lower())

    def resizeEvent(self, event: QResizeEvent) -> None:
        """One column when large text leaves no room for two."""
        columns = 2 if event.size().width() >= theme.current().s(900) else 1
        if columns != self._columns:
            self._columns = columns
            self._arrange()
        super().resizeEvent(event)

    def _check_in(self, entry: CheckInEntry) -> None:
        result = self.ctx.attendance.check_in(entry.booking_id)
        if self.show_result(result, {}, lambda: None):
            self._load()
        else:
            self._load()

    def _toggle_leave(self) -> None:
        show = self.leave_card.isHidden()
        self.leave_card.setVisible(show)
        self.password.clear_messages()
        self.password_input.clear()
        (self.password_input if show else self.search).setFocus()

    def _leave(self) -> None:
        if self.ctx.accounts.verify_coordinator_password(self.password_input.text()):
            shift_id = self._shift_id
            self.app.leave_kiosk()
            self.go("coverage", shift_id=shift_id)
            self.app.shell.clear_history()
        else:
            self.password.set_error(
                "That password is not right. If you tried several times, wait 30 seconds."
            )
            self.password_input.clear()
            self.password_input.setFocus()
