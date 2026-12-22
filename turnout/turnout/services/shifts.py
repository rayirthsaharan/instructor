"""Shifts: the coverage board, shift detail, creating and editing shifts, and what a draft needs."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from turnout.domain.constants import DATE_TEXT_MAX, MAX_SERIES_SHIFTS
from turnout.domain.formatting import (
    WEEKDAYS,
    format_short_date,
    format_time,
    parse_date,
    plural,
)
from turnout.domain.issues import Issue, error
from turnout.domain.models import (
    LIVE_BOOKING,
    BookingStatus,
    Shift,
    ShiftStatus,
    VolunteerStatus,
)
from turnout.domain.shift_rules import (
    NearbyShift,
    ParsedShift,
    RoleDraft,
    ShiftDraft,
    repeat_dates,
    validate_shift,
)
from turnout.domain.validation import check_date_range
from turnout.services.cards import make_cards, monday_of, program_names, week_range_text
from turnout.services.env import Env
from turnout.services.results import Result, Undo, blocked, saved, stopped_by
from turnout.services.settings import SettingsService
from turnout.services.views import (
    CoverageWeek,
    Feasibility,
    FeasibilityLine,
    RosterEntry,
    SeriesPreview,
    ShiftCard,
    ShiftDetail,
)

_STATUS_WORDS = {
    BookingStatus.BOOKED: "Booked",
    BookingStatus.CHECKED_IN: "Checked in",
    BookingStatus.ATTENDED: "Attended",
    BookingStatus.NO_SHOW: "No-show",
    BookingStatus.EXCUSED: "Excused",
    BookingStatus.CANCELLED: "Cancelled",
}


def booking_status_label(status: BookingStatus) -> str:
    """Plain word for a booking status."""
    return _STATUS_WORDS[status]


class ShiftService:
    """Everything about shifts that a coordinator screen needs."""

    def __init__(self, env: Env, settings: SettingsService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings

    # ----- reading
    def cards_between(self, start: datetime, end: datetime) -> list[ShiftCard]:
        """Cards for shifts that start in [start, end)."""
        shifts = self.env.shifts.between(start, end)
        roles = self.env.shifts.roles({s.id for s in shifts})
        return make_cards(
            shifts, roles, self.env.shifts.filled(), program_names(self.env), self.env.clock.now()
        )

    def week_coverage(self, week_start: date | None = None) -> CoverageWeek:
        """The Coverage board for the week that holds week_start (this week when None)."""
        today = self.env.clock.today()
        monday = monday_of(week_start or today)
        sunday = monday + timedelta(days=6)
        cards = self.cards_between(
            datetime.combine(monday, datetime.min.time()),
            datetime.combine(sunday + timedelta(days=1), datetime.min.time()),
        )
        needed = sum(c.needed for c in cards)
        filled = sum(c.filled for c in cards)
        open_places = needed - filled
        current = monday == monday_of(today)
        when = "this week" if current else "that week"
        if not cards:
            heading = "No shifts this week" if current else "No shifts that week"
        elif open_places == 0:
            heading = f"Every place is covered {when}"
        else:
            verb = "to fill" if monday >= monday_of(today) else "were left open"
            heading = (
                f"{plural(open_places, 'place')} {verb} {when}"
                if verb == "to fill"
                else (f"{plural(open_places, 'place')} {verb}")
            )
        now = self.env.clock.now()
        urgent = min(
            (
                c
                for c in cards
                if c.status is ShiftStatus.OPEN and c.open_places and c.ends_at > now
            ),
            # A shift with an open place that needs a certificate comes first (those are the
            # hardest to fill), then the soonest start, then the most open places, then the
            # lower id so the answer never wobbles.
            key=lambda c: (
                not any(r.open and r.certificate for r in c.roles),
                c.starts_at,
                -c.open_places,
                c.shift_id,
            ),
            default=None,
        )
        return CoverageWeek(
            week_start=monday,
            week_end=sunday,
            heading=heading,
            subheading=(
                f"{week_range_text(monday, sunday)}. {filled} of {needed} places are covered."
            )
            if cards
            else week_range_text(monday, sunday) + ".",
            shifts=tuple(cards),
            places_needed=needed,
            places_filled=filled,
            places_open=open_places,
            urgent_shift_id=urgent.shift_id if urgent else None,
            previous_week=monday - timedelta(days=7),
            next_week=monday + timedelta(days=7),
            is_current_week=current,
            empty_text="Nothing is scheduled this week. Create a shift in Programs to start.",
        )

    def card(self, shift_id: int) -> ShiftCard | None:
        """One shift as a card, or None."""
        shift = self.env.shifts.get(shift_id)
        if shift is None:
            return None
        roles = self.env.shifts.roles([shift_id])
        return make_cards(
            [shift], roles, self.env.shifts.filled(), program_names(self.env), self.env.clock.now()
        )[0]

    def detail(self, shift_id: int) -> ShiftDetail | None:
        """A shift with its roster (who is booked), or None if it does not exist."""
        card = self.card(shift_id)
        if card is None:
            return None
        rows = self.env.bookings.for_shift(shift_id)
        roster = tuple(
            RosterEntry(
                r.booking.id,
                r.booking.volunteer_id,
                r.volunteer_name,
                r.booking.role_id,
                r.role_name,
                r.booking.status,
                booking_status_label(r.booking.status),
                r.booking.minutes,
            )
            for r in rows
        )
        live = any(r.booking.status in LIVE_BOOKING for r in rows)
        is_open = card.status is ShiftStatus.OPEN
        return ShiftDetail(
            card=card,
            roster=roster,
            can_check_in=is_open and bool(live),
            can_close=is_open,
            roster_text=plural(len(roster), "person", "people") + " booked."
            if roster
            else "No one is booked yet. Use Who to ask to find someone.",
        )

    def draft_for(self, shift_id: int) -> ShiftDraft | None:
        """Fill the edit form for an existing shift."""
        shift = self.env.shifts.get(shift_id)
        if shift is None:
            return None
        roles = self.env.shifts.roles([shift_id]).get(shift_id, [])
        return ShiftDraft(
            program_id=shift.program_id,
            title=shift.title,
            place=shift.place,
            date=shift.starts_at.date().isoformat(),
            start=format_time(shift.starts_at),
            end=format_time(shift.ends_at),
            end_date=shift.ends_at.date().isoformat()
            if shift.ends_at.date() != shift.starts_at.date()
            else "",
            roles=tuple(
                RoleDraft(
                    r.name,
                    str(r.needed),
                    str(r.min_age),
                    r.certificate_type,
                    tuple(sorted(r.required_skills)),
                    tuple(sorted(r.preferred_skills)),
                )
                for r in roles
            ),
        )

    def role_names(self) -> tuple[str, ...]:
        """Role names already used on shifts, most used first, for the shift form to offer."""
        counts: dict[str, int] = {}
        for row in self.env.shifts.all_role_names():
            counts[row] = counts.get(row, 0) + 1
        return tuple(sorted(counts, key=lambda n: (-counts[n], n.lower())))

    # ----- checking drafts (no writes)
    def _nearby(self, draft: ShiftDraft) -> list[NearbyShift]:
        """Shifts near the draft's time, for the travel-time warning."""
        day = parse_date(draft.date) if len(draft.date) <= DATE_TEXT_MAX else None
        if day is None or check_date_range(day, self.env.clock.today()):
            return []  # not a usable date: the form check reports it, nothing is looked up
        lo = datetime.combine(day, datetime.min.time()) - timedelta(hours=1)
        hi = lo + timedelta(days=2)
        return [
            NearbyShift(s.title, s.place, s.starts_at, s.ends_at)
            for s in self.env.shifts.between(lo, hi)
        ]

    def check_draft(self, draft: ShiftDraft, editing: int | None = None) -> tuple[Issue, ...]:
        """Live validation for the shift form: every issue, errors and warnings."""
        nearby = [n for n in self._nearby(draft) if editing is None or n.title != draft.title]
        _, issues = validate_shift(draft, self.env.clock.today(), nearby)
        return tuple(issues)

    def preview_series(self, draft: ShiftDraft) -> SeriesPreview:
        """How many shifts a weekly repeat would create, and on which dates."""
        first = parse_date(draft.date) if len(draft.date) <= DATE_TEXT_MAX else None
        until = parse_date(draft.repeat_until) if len(draft.repeat_until) <= DATE_TEXT_MAX else None
        if first is None or check_date_range(first, self.env.clock.today()):
            return SeriesPreview(0, (), "", "")
        dates = repeat_dates(first, until if until and until > first else None)[
            : MAX_SERIES_SHIFTS + 1
        ]
        if len(dates) == 1:
            return SeriesPreview(1, tuple(dates), "Does not repeat", "Creates 1 shift.")
        return SeriesPreview(
            len(dates),
            tuple(dates),
            f"Every {WEEKDAYS[first.weekday()]} until {format_short_date(dates[-1])}",
            f"Creates {len(dates)} shifts, {format_short_date(dates[0])} to "
            f"{format_short_date(dates[-1])}.",
        )

    def feasibility(self, draft: ShiftDraft) -> Feasibility:
        """'Before you create it': will this shift be hard to fill? Never writes."""
        parsed, _ = validate_shift(draft, self.env.clock.today())
        if parsed is None:
            return Feasibility("none", ())
        shift = Shift(
            0, parsed.program_id, parsed.title, parsed.place, parsed.starts_at, parsed.ends_at
        )
        people = [p for p in self.env.people.all() if p.status is VolunteerStatus.ACTIVE]
        busy = self.env.bookings.busy_ids(parsed.starts_at, parsed.ends_at)
        lines: list[FeasibilityLine] = []
        level = "good"
        for role in parsed.roles:
            free = [
                p
                for p in people
                if p.id not in busy
                and role.required_skills <= p.skills
                and p.age_on(shift.starts_at.date()) >= role.min_age
                and any(w.covers(shift.starts_at, shift.ends_at) for w in p.availability)
            ]
            when = f"{WEEKDAYS[shift.starts_at.weekday()]}s at {format_time(shift.starts_at)}"
            lines.append(
                FeasibilityLine(
                    f"{plural(len(free), 'volunteer')} {'is' if len(free) == 1 else 'are'} "
                    f"free on {when} and meet the needs of {role.name}.",
                    emphasis=False,
                )
            )
            qualified = free
            if role.certificate_type:
                qualified = [
                    p
                    for p in free
                    if p.has_certificate(role.certificate_type, shift.starts_at.date())
                ]
                lacking = tuple(p.id for p in free if p not in qualified)
                hard = len(qualified) < 2 * role.needed
                lines.append(
                    FeasibilityLine(
                        f"Only {len(qualified)} of them have a {role.certificate_type}."
                        + (
                            f" {plural(role.needed, 'place')} will be hard to fill." if hard else ""
                        ),
                        emphasis=True,
                        people_ids=lacking,
                        action_label="See who needs a check" if lacking else "",
                    )
                )
            elif len(qualified) < 2 * role.needed:
                hard = True
                lines.append(
                    FeasibilityLine(
                        f"{plural(role.needed, 'place')} for {role.name} will be hard to fill.",
                        True,
                    )
                )
            else:
                hard = False
            if hard:
                level = "warn"
        return Feasibility(level, tuple(lines))

    # ----- writing
    def create(self, draft: ShiftDraft, confirm_warnings: bool = False) -> Result[tuple[int, ...]]:
        """Create a shift, or a weekly series when 'repeat until' is set. Undo removes them."""
        parsed, issues = validate_shift(draft, self.env.clock.today(), self._nearby(draft))
        if parsed is None or stopped_by(issues, confirm_warnings):
            return Result(False, None, tuple(issues))
        days = repeat_dates(parsed.starts_at.date(), parsed.repeat_until)
        ids: list[int] = []
        with self.env.db.transaction():
            series = self.env.shifts.next_series_id() if len(days) > 1 else None
            for day in days:
                offset = day - parsed.starts_at.date()
                ids.append(
                    self.env.shifts.insert(
                        parsed, parsed.starts_at + offset, parsed.ends_at + offset, series
                    )
                )

        def undo() -> None:
            with self.env.db.transaction():
                for sid in ids:
                    self.env.shifts.delete_unbooked(sid)

        word = plural(len(ids), "shift")
        return saved(
            tuple(ids), f"Created {word}.", Undo(f"Undo create {word}", undo), tuple(issues)
        )

    def update(
        self, shift_id: int, draft: ShiftDraft, confirm_warnings: bool = False
    ) -> Result[int]:
        """Save changes to one shift.

        Roles that have bookings cannot be removed or cut below " "them.
        """
        parsed, issues = validate_shift(draft, self.env.clock.today(), self._nearby(draft))
        if parsed is None or self.env.shifts.get(shift_id) is None:
            return Result(False, None, tuple(issues))
        issues = list(issues) + self._role_conflicts(shift_id, parsed)
        if stopped_by(issues, confirm_warnings):
            return Result(False, None, tuple(issues))
        before = self.draft_for(shift_id)
        self.env.shifts.update(shift_id, parsed)

        def undo() -> None:
            if before is not None:
                again, _ = validate_shift(before, self.env.clock.today())
                if again is not None:
                    self.env.shifts.update(shift_id, again)

        return saved(shift_id, "Shift saved.", Undo("Undo changes", undo), tuple(issues))

    def _role_conflicts(self, shift_id: int, parsed: ParsedShift) -> list[Issue]:
        """Errors for a role that would lose its bookings."""
        kept = {r.name.lower(): r for r in parsed.roles}
        filled = self.env.shifts.filled()
        found: list[Issue] = []
        for role in self.env.shifts.roles([shift_id]).get(shift_id, []):
            taken = filled.get(role.id, 0)
            new = kept.get(role.name.lower())
            if new is None and taken:
                found.append(
                    error(
                        "roles",
                        "role_has_bookings",
                        f"{role.name} has {plural(taken, 'person', 'people')} booked. Remove them "
                        f"before deleting the role.",
                    )
                )
            elif new is not None and new.needed < taken:
                found.append(
                    error(
                        "roles",
                        "needed_below_booked",
                        f"{role.name} already has {taken} booked. People needed cannot be lower.",
                    )
                )
        return found

    def cancel(self, shift_id: int) -> Result[None]:
        """Call a shift off: its places are cancelled. Undo brings everything back."""
        shift = self.env.shifts.get(shift_id)
        if shift is None or shift.status is not ShiftStatus.OPEN:
            return blocked(
                [error("shift", "shift_not_open", "Only an open shift can be cancelled.")]
            )
        rows = [
            r for r in self.env.bookings.for_shift(shift_id) if r.booking.status in LIVE_BOOKING
        ]
        with self.env.db.transaction():
            for r in rows:
                self.env.bookings.update(
                    r.booking.id,
                    BookingStatus.CANCELLED,
                    None,
                    None,
                    "Shift cancelled",
                    "Cancelled with the shift",
                )
            self.env.shifts.set_status(
                shift_id, ShiftStatus.CANCELLED, f"Cancelled shift {shift.title}"
            )

        def undo() -> None:
            with self.env.db.transaction():
                self.env.shifts.set_status(
                    shift_id, ShiftStatus.OPEN, f"Restored shift {shift.title}"
                )
                for r in rows:
                    self.env.bookings.restore(r.booking, r.booking.id, "Restored with the shift")

        return saved(None, "Shift cancelled.", Undo("Undo cancel", undo))
