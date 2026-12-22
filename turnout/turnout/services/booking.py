"""Booking people into places. Every booking is one transaction that re-checks the rules."""

from __future__ import annotations

from turnout.domain.eligibility import BookingContext, check_booking
from turnout.domain.formatting import format_date
from turnout.domain.issues import Issue, error
from turnout.domain.models import LIVE_BOOKING, Booking, BookingStatus, Shift, ShiftRole
from turnout.services.cards import message_reminder, message_to_ask
from turnout.services.env import Env
from turnout.services.results import Result, Undo, blocked, saved, stopped_by
from turnout.services.settings import SettingsService


class BookingService:
    """Checks and saves bookings, cancels them, and writes messages to send."""

    def __init__(self, env: Env, settings: SettingsService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings

    def _context(
        self, volunteer_id: int, role_id: int
    ) -> tuple[BookingContext, Shift, ShiftRole] | None:
        """Gather what check_booking needs. None when the role does not exist."""
        role = self.env.shifts.role(role_id)
        shift = self.env.shifts.get(role.shift_id) if role else None
        if role is None or shift is None:
            return None
        names = {p.id: p.name for p in self.env.programs.all(include_archived=True)}
        live = [
            (row.shift, row.shift.title)
            for row in self.env.bookings.live_for_volunteer(volunteer_id)
        ]
        taken = self.env.shifts.filled([role_id])[role_id]
        ctx = BookingContext(
            shift=shift,
            role=role,
            places_left=role.needed - taken,
            on_this_shift=volunteer_id in self.env.bookings.on_shift_ids(shift.id),
            live_elsewhere=live,
            program_name=names.get(shift.program_id, ""),
        )
        return ctx, shift, role

    def check(self, volunteer_id: int, role_id: int) -> tuple[Issue, ...]:
        """Every error and warning for this booking, without saving anything."""
        person = self.env.people.get(volunteer_id)
        found = self._context(volunteer_id, role_id)
        if person is None or found is None:
            return (error("volunteer", "not_found", "That person or place no longer exists."),)
        return tuple(check_booking(person, found[0]))

    def book(
        self,
        volunteer_id: int,
        role_id: int,
        confirm_warnings: bool = False,
        for_self: bool = False,
    ) -> Result[int]:
        """Book a person into a place. Errors block; warnings need confirm_warnings=True.

        for_self=True is a volunteer booking themselves: the message says "You're booked".

        The checks run again inside the write transaction, so two clicks cannot take the same place.
        """
        with self.env.db.transaction():
            issues = list(self.check(volunteer_id, role_id))
            if stopped_by(issues, confirm_warnings):
                return Result(False, None, tuple(issues))
            previous = self._existing(volunteer_id, role_id)
            booking_id = self.env.bookings.insert(role_id, volunteer_id)
        person = self.env.people.get(volunteer_id)
        name = person.first_name if person else "this person"

        def undo() -> None:
            self.env.bookings.restore(previous, booking_id, "Booking undone")

        if for_self:
            role = self.env.shifts.role(role_id)
            shift = self.env.shifts.get(role.shift_id) if role else None
            where = f" for {shift.title} on {format_date(shift.starts_at)}" if shift else ""
            message, label = f"You're booked{where}.", "Undo sign-up"
        else:
            message, label = f"Booked {name}.", f"Undo booking {name}"
        return saved(booking_id, message, Undo(label, undo), tuple(issues))

    def _existing(self, volunteer_id: int, role_id: int) -> Booking | None:
        """An earlier (cancelled) booking for the same person and role, if any."""
        return self.env.bookings.find(role_id, volunteer_id)

    def remove(self, booking_id: int, for_self: bool = False) -> Result[None]:
        """Take someone off a shift (the record stays, marked cancelled). Undo puts them back."""
        row = self.env.bookings.get(booking_id)
        if row is None or row.booking.status not in LIVE_BOOKING:
            return blocked(
                [
                    error(
                        "booking",
                        "not_live",
                        "Only people who are booked or checked in can be removed.",
                    )
                ]
            )
        before = row.booking
        self.env.bookings.update(
            booking_id, BookingStatus.CANCELLED, None, None, before.note, "Removed from the shift"
        )

        def undo() -> None:
            self.env.bookings.restore(before, booking_id, "Removal undone")

        name = row.volunteer_name.split(" ")[0]
        if for_self:
            return saved(
                None,
                f"You're no longer booked for {row.shift.title}.",
                Undo("Undo cancelling", undo),
            )
        return saved(None, f"Removed {name}.", Undo(f"Undo removing {name}", undo))

    def ask_message(self, volunteer_id: int, role_id: int) -> str:
        """Text to copy when asking someone to take a place. Empty when either is missing."""
        person = self.env.people.get(volunteer_id)
        found = self._context(volunteer_id, role_id)
        if person is None or found is None:
            return ""
        return message_to_ask(person, found[2], found[1], self.settings.get().org_name)

    def reminder_message(self, booking_id: int) -> str:
        """Text to copy to remind someone of a booking."""
        row = self.env.bookings.get(booking_id)
        person = self.env.people.get(row.booking.volunteer_id) if row else None
        role = self.env.shifts.role(row.booking.role_id) if row else None
        if row is None or person is None or role is None:
            return ""
        return message_reminder(person, role, row.shift, self.settings.get().org_name)
