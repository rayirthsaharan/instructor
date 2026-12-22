"""Builds shift cards and text pieces shared by several services."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta

from turnout.domain.formatting import (
    format_date,
    format_short_date,
    format_time,
    format_time_range,
    plural,
)
from turnout.domain.models import Program, Shift, ShiftRole, ShiftStatus, Volunteer
from turnout.services.env import Env
from turnout.services.views import RolePlaces, ShiftCard


def role_places(role: ShiftRole, filled: int) -> RolePlaces:
    """A role with its counts and the text a screen reader says."""
    taken = min(filled, role.needed)
    return RolePlaces(
        role.id,
        role.name,
        role.needed,
        taken,
        role.needed - taken,
        role.min_age,
        role.certificate_type,
        f"{role.name}, {taken} of {plural(role.needed, 'place')} filled",
    )


def status_label(shift: Shift, open_places: int) -> str:
    """The word at the end of a coverage row."""
    if shift.status is ShiftStatus.CANCELLED:
        return "Cancelled"
    if shift.status is ShiftStatus.CLOSED:
        return "Closed"
    return f"{open_places} open" if open_places else "Covered"


def make_cards(
    shifts: Iterable[Shift],
    roles: Mapping[int, Sequence[ShiftRole]],
    filled: Mapping[int, int],
    programs: Mapping[int, str],
    now: datetime,
) -> list[ShiftCard]:
    """One card per shift, with each role's counts."""
    cards = []
    for shift in shifts:
        places = tuple(role_places(r, filled.get(r.id, 0)) for r in roles.get(shift.id, ()))
        needed = sum(p.needed for p in places)
        taken = sum(p.filled for p in places)
        open_places = needed - taken
        cards.append(
            ShiftCard(
                shift_id=shift.id,
                program_id=shift.program_id,
                program=programs.get(shift.program_id, ""),
                title=shift.title,
                place=shift.place,
                starts_at=shift.starts_at,
                ends_at=shift.ends_at,
                weekday=format_date(shift.starts_at)[:3],
                day_number=shift.starts_at.day,
                date_label=format_date(shift.starts_at),
                time_label=format_time_range(shift.starts_at, shift.ends_at),
                roles=places,
                needed=needed,
                filled=taken,
                open_places=open_places,
                covered=open_places == 0,
                status=shift.status,
                status_label=status_label(shift, open_places),
                series_id=shift.series_id,
                needs_closing=shift.status is ShiftStatus.OPEN and shift.ends_at <= now,
            )
        )
    return cards


def program_names(env: Env) -> dict[int, str]:
    """Program id to name, archived ones included."""
    return {p.id: p.name for p in env.programs.all(include_archived=True)}


def monday_of(day: date) -> date:
    """The Monday of the week that holds the day."""
    return day - timedelta(days=day.weekday())


def week_range_text(start: date, end: date) -> str:
    """April 12 to 18, or April 26 to May 2 across a month end."""
    if start.month == end.month:
        return f"{format_short_date(start)} to {end.day}"
    return f"{format_short_date(start)} to {format_short_date(end)}"


def when_text(shift: Shift) -> str:
    """Sat, April 17, 8:00 am to 11:00 am."""
    return f"{format_date(shift.starts_at)}, {format_time_range(shift.starts_at, shift.ends_at)}"


def short_when(shift: Shift) -> str:
    """Thu, April 15, 5:00 pm."""
    return f"{format_date(shift.starts_at)}, {format_time(shift.starts_at)}"


def message_to_ask(volunteer: Volunteer, role: ShiftRole, shift: Shift, org: str) -> str:
    """Text a coordinator can copy to ask someone to take a place."""
    return (
        f"Hi {volunteer.first_name}, this is {org or 'your volunteer coordinator'}. "
        f"{shift.title} on {when_text(shift)} at {shift.place} still needs a {role.name}. "
        "Could you help? Please reply to let us know. Thank you."
    )


def message_reminder(volunteer: Volunteer, role: ShiftRole, shift: Shift, org: str) -> str:
    """Text a coordinator can copy to remind someone of a booking."""
    return (
        f"Hi {volunteer.first_name}, a reminder from {org or 'your volunteer coordinator'}: "
        f"you are booked as {role.name} for {shift.title} on {when_text(shift)} at {shift.place}. "
        "Reply if anything changes. Thank you."
    )


def program_area(program: Program | None) -> str:
    """A program's area, or empty text."""
    return program.area if program else ""
