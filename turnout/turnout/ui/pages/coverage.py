"""Coverage: which shifts are short this week, who to ask, and what to do about it."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from turnout.domain.formatting import format_date_long
from turnout.services.views import MatchView, NotFreeView, RosterEntry, ShiftCard
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.coverage_parts import MatchCard, NotFreeList, RosterRow, fill_view
from turnout.ui.widgets import (
    Button,
    ChipSelect,
    EmptyState,
    IconButton,
    Label,
    PanelHost,
    ShiftRow,
    SidePanel,
)

CLOSED_WORDS = ("Closed", "Cancelled")


TIMES = re.compile(r", \d{1,2}:\d{2} [ap]m to \d{1,2}:\d{2} [ap]m")


def short_subtitle(text: str) -> str:
    """Drop the clock times (the shift row already shows them) so the subtitle is one line."""
    return TIMES.sub("", text)


def week_start_of(day: date) -> date:
    """The Monday of the week that holds ``day``."""
    return day - timedelta(days=day.weekday())


class CoverageScreen(Screen):
    """The coordinator's home. Choosing a shift opens Who to ask or its roster beside the list."""

    title = "Coverage"
    help_topic = "coverage"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._week: date | None = None
        self._shift_id: int | None = None
        self._role_id: int | None = None
        self._mode = "ask"
        self._auto_open = False
        self.rows: dict[int, ShiftRow] = {}
        self.match_cards: list[MatchCard] = []
        t = theme.current()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        left = QWidget()
        column = QVBoxLayout(left)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(t.space(6), t.space(4.5), t.space(6), t.space(3.5))
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.heading = Label("", "h1", wrap=True)
        self.subheading = Label("", "body", "quiet", wrap=True)
        titles.addWidget(self.heading)
        titles.addWidget(self.subheading)
        head.addLayout(titles, 1)
        self.previous = IconButton("prev", "Show the previous week")
        self.next = IconButton("next", "Show the next week")
        self.this_week = Button("This week", "link")
        for arrow in (self.previous, self.next):
            arrow.setFixedSize(t.s(36), t.s(36))
        arrows = QHBoxLayout()
        arrows.setSpacing(t.space(1))
        arrows.addWidget(self.this_week)
        arrows.addSpacing(t.space(2))
        arrows.addWidget(self.previous)
        arrows.addWidget(self.next)
        head.addLayout(arrows)
        head.setAlignment(arrows, Qt.AlignmentFlag.AlignTop)
        column.addLayout(head)
        self.previous.clicked.connect(lambda: self._move_week(-1))
        self.next.clicked.connect(lambda: self._move_week(1))
        self.this_week.clicked.connect(lambda: self._move_week(0))
        self.empty = EmptyState("", "", "New shift")
        self.empty.action_clicked.connect(lambda: self.go("shift_form"))
        column.addWidget(self.empty)
        holder = QWidget()
        holder.setObjectName("scrollholder")
        self.list_layout = QVBoxLayout(holder)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(0)
        self.list_scroll = QScrollArea()
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_scroll.setWidget(holder)
        self.list_scroll.setAccessibleName("Shifts this week")
        column.addWidget(self.list_scroll, 1)
        self.panel = SidePanel("Who to ask")
        self.panel.body.addLayout(self.notice_box)
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(t.space(1))
        self.panel.body.addWidget(self.content)
        self.panel.body.addStretch(1)
        self.host = PanelHost(left, self.panel)
        outer.addWidget(self.host)
        self.panel.closed.connect(lambda: setattr(self, "_auto_open", False))

    # ----- page protocol
    def top_actions(self) -> list[QWidget]:
        """The New shift button."""
        button = Button("New shift", "primary")
        button.clicked.connect(lambda: self.go("shift_form"))
        return [self.how_this_works_button(), button]

    def snapshot(self) -> dict[str, Any]:
        """Week and selected shift, so Back returns to the same place."""
        week = self._week.isoformat() if self._week else None
        return {"shift_id": self._shift_id, "week": week}

    def focus_target(self) -> QWidget:
        """The selected shift, so keyboard users start in the list."""
        row = self.rows.get(self._shift_id or -1) or next(iter(self.rows.values()), None)
        return row or self

    def on_show(self, params: dict[str, Any]) -> None:
        """Load the week (the one holding ``shift_id``, or ``week``, or the current week)."""
        shift_id = params.get("shift_id")
        week = params.get("week")
        self._week = date.fromisoformat(week) if isinstance(week, str) else week
        if shift_id is not None and self._week is None:
            card = self.ctx.shifts.card(shift_id)
            if card is not None:
                self._week = week_start_of(card.starts_at.date())
        self._shift_id = shift_id
        self._role_id = None
        self._mode = "ask"
        self.clear_notices()
        self._load()

    # ----- the list
    _widest_time = ""
    _widest_role = ""

    def _load(self) -> None:
        cover = self.ctx.shifts.week_coverage(self._week)
        self._week = cover.week_start
        self.heading.setText(cover.heading)
        self.subheading.setText(cover.subheading)
        self.this_week.setVisible(not cover.is_current_week)
        self._prev_week, self._next_week = cover.previous_week, cover.next_week
        self._clear_rows()
        self.empty.setVisible(not cover.shifts)
        self.list_scroll.setVisible(bool(cover.shifts))
        if not cover.shifts:
            self.empty.set_text("No shifts this week", cover.empty_text)
            self._shift_id = None
            self.host.close_panel()
            return
        self._widest_time = max((c.time_label for c in cover.shifts), key=len)
        self._widest_role = max(
            (r.name for c in cover.shifts for r in c.roles), key=len, default=""
        )
        for card in cover.shifts:
            row = self._make_row(card)
            self.rows[card.shift_id] = row
            self.list_layout.addWidget(row)
        self.list_layout.addStretch(1)
        ids = [c.shift_id for c in cover.shifts]
        if self._shift_id not in ids:
            self._shift_id = self._hardest_to_fill(cover.shifts) or ids[0]
        self._select(self._shift_id, opened=False)
        self._auto_open = True
        self._try_auto_open()

    def _try_auto_open(self) -> None:
        """Open the panel on first show only when it fits beside the list (not over it)."""
        if self._auto_open and self._shift_id is not None and self.host.docked:
            self._auto_open = False
            self.host.open_panel()

    def resizeEvent(self, event: QResizeEvent) -> None:
        """The first real size decides whether the panel can open beside the list."""
        super().resizeEvent(event)
        self._try_auto_open()

    def _hardest_to_fill(self, cards: tuple[ShiftCard, ...]) -> int | None:
        """The shift with an open place that has the fewest people to ask per open place.

        The service's own ``urgent_shift_id`` is the shift with the most open places. A shift
        that only a few people can fill is the more urgent one, so it is chosen first.
        """
        best: tuple[float, int, int] | None = None
        for card in cards:
            if card.status_label in CLOSED_WORDS:
                continue
            for role in card.roles:
                if not role.open:
                    continue
                listing = self.ctx.matching.who_to_ask(role.role_id)
                count = len(listing.matches) if listing is not None else 0
                key = (count / role.open, card.starts_at.toordinal(), card.shift_id)
                if best is None or key < best:
                    best = key
        return best[2] if best else None

    def _make_row(self, card: ShiftCard) -> ShiftRow:
        roles = [(r.name, r.filled, r.needed) for r in card.roles]
        status = card.status_label if card.status_label in CLOSED_WORDS else ""
        row = ShiftRow(
            f"{card.weekday} {card.day_number}",
            card.time_label,
            card.title,
            card.place,
            roles,
            status,
            widest_time=self._widest_time,
            widest_role=self._widest_role,
        )
        row.selected.connect(lambda sid=card.shift_id: self._select(sid))
        return row

    def _clear_rows(self) -> None:
        self.rows.clear()
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _move_week(self, direction: int) -> None:
        if direction == 0:
            self._week = None
        else:
            self._week = self._next_week if direction > 0 else self._prev_week
        self._shift_id = None
        self.clear_notices()
        self._load()

    def _select(self, shift_id: int | None, opened: bool = True) -> None:
        if shift_id != self._shift_id:
            self._role_id = None
            self._mode = "ask"
            self.clear_notices()
        self._shift_id = shift_id
        for sid, row in self.rows.items():
            row.set_selected(sid == shift_id)
        self._render_panel()
        if opened:
            self._auto_open = False
            self.host.open_panel()

    # ----- the panel
    def _clear_content(self) -> None:
        self.match_cards = []
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _render_panel(self) -> None:
        self._clear_content()
        detail = self.ctx.shifts.detail(self._shift_id) if self._shift_id else None
        if detail is None:
            self.host.close_panel()
            return
        card = detail.card
        is_open = card.status_label not in CLOSED_WORDS
        open_roles = [r for r in card.roles if r.open] if is_open else []
        add = self.content_layout.addWidget
        if open_roles and self._mode == "fill":
            self._render_fill(card)
            return
        if open_roles:
            roles = {r.role_id: r for r in open_roles}
            if self._role_id not in roles:
                self._role_id = open_roles[0].role_id
            listing = self.ctx.matching.who_to_ask(self._role_id)
            if listing is not None:
                self.panel.set_title(listing.title, short_subtitle(listing.subtitle))
                fill: QWidget | None = self._fill_button(card)
                if len(open_roles) > 1:
                    chips = ChipSelect(
                        [(str(r.role_id), r.name) for r in open_roles], exclusive=True
                    )
                    chips.setAccessibleName("Role to fill")
                    chips.set_selected([str(self._role_id)])
                    chips.changed.connect(lambda c=chips: self._pick_role(c))
                    row = QWidget()
                    line = QHBoxLayout(row)
                    line.setContentsMargins(0, 0, 0, 0)
                    line.setSpacing(theme.current().space(2))
                    line.addWidget(chips, 1)
                    if fill is not None:
                        line.addWidget(fill, 0, Qt.AlignmentFlag.AlignTop)
                    add(row)
                    fill = None
                for index, match in enumerate(listing.matches):
                    cardw = MatchCard(match, index == 0, self._book, self._copy_ask)
                    self.match_cards.append(cardw)
                    add(cardw)
                if not listing.matches:
                    add(Label(listing.empty_text, "body", wrap=True))
                if fill is not None:
                    add(fill)
                if listing.excluded_total:
                    add(Label(listing.excluded_headline, "small_strong"))
                    add(Label(listing.excluded_text, "small", wrap=True))
                if listing.not_free:
                    add(NotFreeList(listing.not_free, self._book))
        else:
            word = "Covered" if is_open else card.status_label
            self.panel.set_title(card.title, f"{card.date_label}. {card.time_label}. {word}.")
        self._render_roster(detail, is_open)

    def _fill_button(self, card: ShiftCard) -> QWidget:
        button = Button("Fill this shift", "link")
        button.setObjectName("fill_button")
        button.setAccessibleName(f"Fill {card.title}: see a plan for every open place")
        button.clicked.connect(self._start_fill)
        return button

    def _pick_role(self, chips: ChipSelect) -> None:
        chosen = chips.selected()
        if chosen:
            self._role_id = int(chosen[0])
            self._render_panel()

    def _render_roster(self, detail: Any, is_open: bool) -> None:
        add = self.content_layout.addWidget
        card = detail.card
        add(Label("Booked", "label"))
        add(Label(detail.roster_text, "small", "quiet", wrap=True))
        for entry in detail.roster:
            add(
                RosterRow(
                    entry,
                    is_open and entry.status_label == "Booked",
                    self._remove,
                    self._copy_reminder,
                )
            )
        if detail.can_check_in:
            button = Button("Open check-in", "outline")
            button.clicked.connect(lambda: self._open_check_in(card))
            add(button)
        if detail.can_close and card.starts_at <= self.ctx.clock.now():  # not before it starts
            button = Button("Close shift", "primary" if card.needs_closing else "outline")
            button.clicked.connect(lambda: self.go("close_shift", shift_id=card.shift_id))
            add(button)
        if card.status_label == "Closed":
            fix = Button("Correct attendance", "outline")
            fix.setAccessibleName(f"Correct attendance for {card.title}")
            fix.clicked.connect(
                lambda: self.go("close_shift", shift_id=card.shift_id, correct=True)
            )
            add(fix)
        if is_open:
            edit = Button("Edit this shift", "link")
            edit.clicked.connect(lambda: self.go("shift_form", shift_id=card.shift_id))
            add(edit)
            cancel = Button("Cancel this shift", "danger")
            cancel.setAccessibleName(f"Cancel {card.title}")
            cancel.clicked.connect(lambda: self._cancel(card))
            add(cancel)

    # ----- actions
    def _book(self, match: MatchView | NotFreeView, confirm: bool = False) -> None:
        if self._role_id is None:
            return
        role_id = self._role_id
        result = self.ctx.booking.book(match.volunteer_id, role_id, confirm_warnings=confirm)
        again = lambda: self._book(match, True)  # noqa: E731
        if self.show_result(result, {}, again):
            self._after_change()

    def _remove(self, entry: RosterEntry) -> None:
        result = self.ctx.booking.remove(entry.booking_id)
        if self.show_result(result, {}, lambda: None):
            self._after_change()

    def _cancel(self, card: ShiftCard) -> None:
        result = self.ctx.shifts.cancel(card.shift_id)
        if self.show_result(result, {}, lambda: None):
            self._shift_id = None
            self._after_change()

    def _start_fill(self) -> None:
        self._mode = "fill"
        self._render_panel()

    def _render_fill(self, card: ShiftCard) -> None:
        draft = self.ctx.matching.fill_shift(card.shift_id)
        self.panel.set_title(f"Fill {card.title}", f"{card.date_label}. {card.time_label}.")
        if draft is None:
            self._mode = "ask"
            self._render_panel()
            return

        def approve() -> None:
            result = self.ctx.matching.approve_fill(draft)
            if self.show_result(result, {}, lambda: None):
                self._mode = "ask"
                self._after_change()

        def back() -> None:
            self._mode = "ask"
            self._render_panel()

        self.content_layout.addWidget(fill_view(draft, approve, back))

    def _after_change(self) -> None:
        self._load()

    def _copy(self, text: str, name: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
            self.app.note_copied()
        first = name.split(" ")[0]
        self.say("success", f"Copied the message for {first}. Paste it into an email or a text.")

    def _copy_ask(self, match: MatchView) -> None:
        if self._role_id is not None:
            self._copy(self.ctx.booking.ask_message(match.volunteer_id, self._role_id), match.name)

    def _copy_reminder(self, entry: RosterEntry) -> None:
        self._copy(self.ctx.booking.reminder_message(entry.booking_id), entry.name)

    def _open_check_in(self, card: ShiftCard) -> None:
        today = self.ctx.clock.today()
        day = card.starts_at.date()
        if day == today:
            self.go("check_in", shift_id=card.shift_id)
        elif self.ctx.is_sample and day > today:
            label = format_date_long(day).replace(f", {day.year}", "")

            def move() -> None:
                if self.ctx.move_sample_day(day).ok:
                    self.app.refresh_sample_line()
                    self.go("check_in", shift_id=card.shift_id)

            self.offer(
                "info",
                f"Check-in opens on the day of the shift, and the sample day is not {label} yet.",
                f"Go to {label} and open check-in",
                move,
            )
        elif day < today:
            self.say("info", "This shift is over. Close it to record the hours.")
        else:
            self.say("info", f"Check-in opens on the day of the shift, {format_date_long(day)}.")
