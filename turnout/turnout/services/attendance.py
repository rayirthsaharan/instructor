"""Check-in on the day, and closing a shift so hours are recorded exactly once."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta

from turnout.domain.constants import LATE_GRACE_MINUTES
from turnout.domain.formatting import format_hours
from turnout.domain.issues import Issue, Kind, error, warning
from turnout.domain.models import LIVE_BOOKING, BookingStatus, Shift, ShiftStatus
from turnout.domain.shift_rules import validate_hours
from turnout.services.env import Env
from turnout.services.results import Result, Undo, blocked, saved, stopped_by
from turnout.services.views import (
    CheckInEntry,
    CheckInRoster,
    CloseForm,
    CloseInput,
    CloseRow,
)
from turnout.storage.bookings import BookingRow

_FINAL = (BookingStatus.ATTENDED, BookingStatus.NO_SHOW, BookingStatus.EXCUSED)


class AttendanceService:
    """The check-in screen and the close-shift form."""

    def __init__(self, env: Env) -> None:
        """Use the shared toolbox."""
        self.env = env

    def check_in_roster(self, shift_id: int) -> CheckInRoster | None:
        """Everyone booked on a shift, for the big check-in cards."""
        shift = self.env.shifts.get(shift_id)
        if shift is None:
            return None
        entries = []
        for row in self.env.bookings.for_shift(shift_id):
            b = row.booking
            here = b.status in (BookingStatus.CHECKED_IN, BookingStatus.ATTENDED)
            late = bool(
                here
                and b.checked_in_at
                and b.checked_in_at > shift.starts_at + timedelta(minutes=LATE_GRACE_MINUTES)
            )
            label = "Checked in late" if late else "Checked in" if here else "Check in"
            if b.status is BookingStatus.NO_SHOW:
                label = "Marked absent"
            entries.append(
                CheckInEntry(
                    b.id,
                    b.volunteer_id,
                    row.volunteer_name,
                    row.role_name,
                    b.status,
                    here,
                    late,
                    label,
                )
            )
        present = sum(1 for e in entries if e.checked_in)
        return CheckInRoster(
            shift_id,
            shift.title,
            f"Tap your name to check in. {present} of {len(entries)} are here.",
            tuple(entries),
            present,
            len(entries),
            "No one is booked on this shift yet.",
        )

    def check_in(self, booking_id: int) -> Result[None]:
        """Mark a booked person as here now. Undo takes it back."""
        row = self.env.bookings.get(booking_id)
        if row is None:
            return blocked([error("booking", "not_found", "That booking no longer exists.")])
        if row.booking.status is BookingStatus.CHECKED_IN:
            return blocked(
                [error("booking", "already_in", f"{row.volunteer_name} is already checked in.")]
            )
        if (
            row.booking.status is not BookingStatus.BOOKED
            or row.shift.status is not ShiftStatus.OPEN
        ):
            return blocked(
                [
                    error(
                        "booking",
                        "cannot_check_in",
                        "Only people who are booked on an open shift can check in.",
                    )
                ]
            )
        before = row.booking
        self.env.bookings.update(
            booking_id,
            BookingStatus.CHECKED_IN,
            self.env.clock.now(),
            None,
            before.note,
            "Checked in",
        )
        name = row.volunteer_name.split(" ")[0]
        return saved(
            None,
            f"{name} is checked in.",
            Undo(
                f"Undo check-in for {name}",
                lambda: self.env.bookings.restore(before, booking_id, "Check-in undone"),
            ),
        )

    def mark_no_show(self, booking_id: int) -> Result[None]:
        """Mark a person who did not come. Undo takes it back."""
        row = self.env.bookings.get(booking_id)
        if row is None or row.booking.status not in LIVE_BOOKING:
            return blocked(
                [error("booking", "cannot_mark", "Only booked people can be marked absent.")]
            )
        before = row.booking
        self.env.bookings.update(
            booking_id, BookingStatus.NO_SHOW, None, 0, before.note, "Marked absent"
        )
        name = row.volunteer_name.split(" ")[0]
        return saved(
            None,
            f"{name} is marked absent.",
            Undo("Undo", lambda: self.env.bookings.restore(before, booking_id, "Absence undone")),
        )

    def close_form(self, shift_id: int) -> CloseForm | None:
        """Defaults for closing: people who checked in attended, the rest are no-shows."""
        shift = self.env.shifts.get(shift_id)
        if shift is None:
            return None
        hours = format_hours(shift.minutes)
        rows = [
            CloseRow(
                r.booking.id,
                r.volunteer_name,
                r.role_name,
                BookingStatus.ATTENDED
                if r.booking.status in (BookingStatus.CHECKED_IN, BookingStatus.ATTENDED)
                else BookingStatus.NO_SHOW
                if r.booking.status in (BookingStatus.BOOKED, BookingStatus.NO_SHOW)
                else r.booking.status,
                hours,
            )
            for r in self.env.bookings.for_shift(shift_id)
        ]
        return CloseForm(shift_id, shift.title, hours, tuple(rows))

    def _check_answers(
        self, shift: Shift, rows: dict[int, BookingRow], given: dict[int, CloseInput]
    ) -> tuple[list[Issue], dict[int, int]]:
        """Every person needs an answer; attended minutes are checked like the close form."""
        issues: list[Issue] = []
        minutes: dict[int, int] = {}
        for bid, row in rows.items():
            answer = given.get(bid)
            if answer is None or answer.status not in _FINAL:
                issues.append(
                    error(
                        "rows",
                        "unanswered",
                        f"Choose what happened for {row.volunteer_name}.",
                        Kind.SEMANTIC,
                    )
                )
            elif answer.status is BookingStatus.ATTENDED:
                value, problems = validate_hours(
                    answer.hours or format_hours(shift.minutes), shift.minutes, answer.reason
                )
                issues += [
                    Issue(
                        f"hours.{bid}",
                        i.level,
                        f"{row.volunteer_name}: {i.message}",
                        i.code,
                        i.kind,
                    )
                    for i in problems
                ]
                minutes[bid] = value or 0
        return issues, minutes

    def _write(
        self,
        shift: Shift,
        rows: dict[int, BookingRow],
        given: dict[int, CloseInput],
        minutes: dict[int, int],
        summary: str,
    ) -> None:
        """Save every answer in the open transaction."""
        for bid, row in rows.items():
            answer = given[bid]
            attended = answer.status is BookingStatus.ATTENDED
            self.env.bookings.update(
                bid,
                answer.status,
                row.booking.checked_in_at,
                minutes[bid] if attended else 0,
                answer.reason.strip() if attended else row.booking.note,
                f"{summary}: {answer.status.value}",
            )

    def close(
        self, shift_id: int, answers: Sequence[CloseInput], confirm_warnings: bool = False
    ) -> Result[int]:
        """Close a shift. Everyone booked must be attended, no-show or excused.

        Attended minutes (default: the shift length, in quarter hours) are the only source of
        hours anywhere in the app. Returns the number of people recorded; Undo reopens the shift.
        """
        shift = self.env.shifts.get(shift_id)
        if shift is None or shift.status is not ShiftStatus.OPEN:
            return blocked([error("shift", "not_open", "Only an open shift can be closed.")])
        rows = {
            r.booking.id: r
            for r in self.env.bookings.for_shift(shift_id)
            if r.booking.status in (*LIVE_BOOKING, *_FINAL)
        }
        given = {a.booking_id: a for a in answers}
        issues, minutes = self._check_answers(shift, rows, given)
        if shift.starts_at > self.env.clock.now():
            issues.append(
                warning(
                    "shift",
                    "not_started",
                    "This shift has not started yet. Close it anyway?",
                    confirm="Close anyway",
                )
            )
        if stopped_by(issues, confirm_warnings):
            return Result(False, None, tuple(issues))
        with self.env.db.transaction():
            self._write(shift, rows, given, minutes, "Closed shift")
            self.env.shifts.set_status(shift_id, ShiftStatus.CLOSED, f"Closed shift {shift.title}")
        originals = [r.booking for r in rows.values()]

        def undo() -> None:
            with self.env.db.transaction():
                for original in originals:
                    self.env.bookings.restore(original, original.id, "Closing undone")
                self.env.shifts.set_status(
                    shift_id, ShiftStatus.OPEN, f"Reopened shift {shift.title}"
                )

        count = len(rows)
        return saved(count, f"Closed {shift.title}.", Undo("Undo close", undo), tuple(issues))

    def correct_form(self, shift_id: int) -> CloseForm | None:
        """The close form for a closed shift, filled with what was recorded."""
        shift = self.env.shifts.get(shift_id)
        if shift is None or shift.status is not ShiftStatus.CLOSED:
            return None
        rows = [
            CloseRow(
                r.booking.id,
                r.volunteer_name,
                r.role_name,
                r.booking.status,
                format_hours(r.booking.minutes or 0),
            )
            for r in self.env.bookings.for_shift(shift_id)
            if r.booking.status in _FINAL
        ]
        return CloseForm(shift_id, shift.title, format_hours(shift.minutes), tuple(rows))

    def correct(
        self,
        shift_id: int,
        changes: Sequence[CloseInput],
        reason: str,
        confirm_warnings: bool = False,
    ) -> Result[int]:
        """Fix attendance or hours on a closed shift (coordinators only; the screen checks).

        A reason is required. Same checks as close, one transaction, logged with the reason,
        and Undo puts every person back as they were. Returns the number of people changed.
        """
        shift = self.env.shifts.get(shift_id)
        if shift is None or shift.status is not ShiftStatus.CLOSED:
            return blocked([error("shift", "not_closed", "Only a closed shift can be corrected.")])
        note = " ".join(reason.split())
        issues: list[Issue] = []
        if not note:
            issues.append(
                error("reason", "reason_needed", "Say why the record is being corrected.")
            )
        rows = {
            r.booking.id: r
            for r in self.env.bookings.for_shift(shift_id)
            if r.booking.status in _FINAL
        }
        given = {a.booking_id: a for a in changes}
        for bid, row in rows.items():
            given.setdefault(
                bid,
                CloseInput(
                    bid,
                    row.booking.status,
                    format_hours(row.booking.minutes or 0),
                    row.booking.note,
                ),
            )
        found, minutes = self._check_answers(shift, rows, given)
        issues += found
        issues += [
            error("rows", "unknown_booking", "That person is not on this shift.", Kind.SEMANTIC)
            for bid in given
            if bid not in rows
        ]
        if stopped_by(issues, confirm_warnings):
            return Result(False, None, tuple(issues))
        changed = {
            bid: row
            for bid, row in rows.items()
            if (given[bid].status, minutes.get(bid, 0))
            != (row.booking.status, row.booking.minutes or 0)
            or (given[bid].status is BookingStatus.ATTENDED and given[bid].reason.strip())
            != (row.booking.note if given[bid].status is BookingStatus.ATTENDED else "")
        }
        with self.env.db.transaction():
            self._write(
                shift,
                changed,
                given,
                minutes,
                f"Corrected closed shift {shift.title} ({note})",
            )
        originals = [r.booking for r in changed.values()]

        def undo() -> None:
            with self.env.db.transaction():
                for original in originals:
                    self.env.bookings.restore(original, original.id, "Correction undone")

        return saved(
            len(changed), f"Corrected {shift.title}.", Undo("Undo correction", undo), tuple(issues)
        )
