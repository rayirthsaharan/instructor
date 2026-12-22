"""Pass 1 of matching: can this person do this role at this time, and if not, why not."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from turnout.domain.formatting import (
    format_date,
    format_short_date,
    format_time_range,
    plural,
)
from turnout.domain.issues import Issue, Kind, error, warning
from turnout.domain.models import Shift, ShiftRole, ShiftStatus, Volunteer, VolunteerStatus
from turnout.domain.shift_rules import NearbyShift, travel_warnings


class Exclusion(StrEnum):
    """Reasons someone cannot be asked, in the order they are checked on the coordinator's list."""

    MISSING_CERTIFICATE = "missing_certificate"
    MISSING_SKILL = "missing_skill"
    TOO_YOUNG = "too_young"
    NOT_FREE = "not_free"
    BOOKED_ELSEWHERE = "booked_elsewhere"


COORDINATOR_ORDER = (
    Exclusion.MISSING_CERTIFICATE,
    Exclusion.MISSING_SKILL,
    Exclusion.TOO_YOUNG,
    Exclusion.NOT_FREE,
    Exclusion.BOOKED_ELSEWHERE,
)
# A volunteer is told about age first: "drivers must be 18" explains more than a missing license.
VOLUNTEER_ORDER = (
    Exclusion.TOO_YOUNG,
    Exclusion.MISSING_CERTIFICATE,
    Exclusion.MISSING_SKILL,
    Exclusion.NOT_FREE,
    Exclusion.BOOKED_ELSEWHERE,
)


def exclusion_label(reason: Exclusion, count: int, role: ShiftRole) -> str:
    """Words for a count of excluded people, such as '38 have no driver certificate'."""
    cert = (role.certificate_type or "certificate").lower()
    verb = "is" if count == 1 else "are"
    if reason is Exclusion.MISSING_CERTIFICATE:
        return f"{count} {'has' if count == 1 else 'have'} no {cert}"
    if reason is Exclusion.MISSING_SKILL:
        return f"{count} {'is' if count == 1 else 'are'} missing a required skill"
    if reason is Exclusion.TOO_YOUNG:
        return f"{count} {verb} under {role.min_age}"
    if reason is Exclusion.NOT_FREE:
        return f"{count} {verb}n't free"
    return f"{count} {verb} booked elsewhere"


def times_unknown(volunteer: Volunteer) -> bool:
    """True when no free times are recorded: that means unknown, never "not free"."""
    return not volunteer.availability


def free_then(volunteer: Volunteer, shift: Shift) -> bool:
    """True when a recorded free time covers the whole shift."""
    return any(w.covers(shift.starts_at, shift.ends_at) for w in volunteer.availability)


def first_exclusion(
    volunteer: Volunteer,
    role: ShiftRole,
    shift: Shift,
    busy: bool,
    order: Sequence[Exclusion] = COORDINATOR_ORDER,
) -> Exclusion | None:
    """Return the first reason in the given order that rules the person out, or None."""
    day = shift.starts_at.date()
    for reason in order:
        if reason is Exclusion.MISSING_CERTIFICATE:
            failed = bool(role.certificate_type) and not volunteer.has_certificate(
                role.certificate_type, day
            )
        elif reason is Exclusion.MISSING_SKILL:
            failed = not role.required_skills <= volunteer.skills
        elif reason is Exclusion.TOO_YOUNG:
            failed = volunteer.age_on(day) < role.min_age
        elif reason is Exclusion.NOT_FREE:
            failed = not times_unknown(volunteer) and not free_then(volunteer, shift)
        else:
            failed = busy
        if failed:
            return reason
    return None


@dataclass(frozen=True)
class BookingContext:
    """What a booking check needs to know besides the person and the role."""

    shift: Shift
    role: ShiftRole
    places_left: int
    on_this_shift: bool
    live_elsewhere: Sequence[tuple[Shift, str]]  # the person's other live bookings
    program_name: str = ""


def check_booking(volunteer: Volunteer, ctx: BookingContext) -> list[Issue]:
    """Return every reason this booking should be stopped (errors) or confirmed (warnings)."""
    shift, role, name = ctx.shift, ctx.role, volunteer.first_name
    day = shift.starts_at.date()
    issues: list[Issue] = []
    if volunteer.status is not VolunteerStatus.ACTIVE:
        issues.append(
            error("volunteer", "not_active", f"{name} is not an active volunteer.", Kind.SEMANTIC)
        )
    if shift.status is not ShiftStatus.OPEN:
        issues.append(
            error("shift", "shift_not_open", f"This shift is {shift.status.value}.", Kind.SEMANTIC)
        )
    if ctx.on_this_shift:
        issues.append(
            error(
                "volunteer", "already_on_shift", f"{name} is already on this shift.", Kind.SEMANTIC
            )
        )
    if ctx.places_left <= 0:
        issues.append(
            error("role", "place_full", f"No places are left for {role.name}.", Kind.SEMANTIC)
        )
    issues += _certificate_issues(volunteer, role, day)
    if missing := sorted(role.required_skills - volunteer.skills):
        issues.append(
            error(
                "role",
                "skill_missing",
                f"{name} needs {', '.join(missing)} for this role.",
                Kind.SEMANTIC,
            )
        )
    age = volunteer.age_on(day)
    if age < role.min_age:
        issues.append(
            error(
                "role",
                "too_young",
                f"{name} is {age}. {role.name}s must be {role.min_age}.",
                Kind.SEMANTIC,
            )
        )
    for other, title in ctx.live_elsewhere:
        if other.id != shift.id and other.overlaps(shift):
            issues.append(
                error(
                    "volunteer",
                    "double_booked",
                    f"{name} is already booked for {title} on {format_date(other.starts_at)}, "
                    f"{format_time_range(other.starts_at, other.ends_at)}.",
                    Kind.SEMANTIC,
                )
            )
    if times_unknown(volunteer):
        issues.append(
            warning(
                "volunteer",
                "times_unknown",
                f"{name}'s free times are not recorded. Book anyway?",
                confirm="Book anyway",
            )
        )
    elif not free_then(volunteer, shift):
        issues.append(
            warning(
                "volunteer",
                "not_free",
                f"{name} has not said they are free then. Book anyway?",
                confirm="Book anyway",
            )
        )
    nearby = [
        NearbyShift(title, other.place, other.starts_at, other.ends_at)
        for other, title in ctx.live_elsewhere
        if other.id != shift.id
    ]
    issues += travel_warnings(shift.title, shift.place, shift.starts_at, shift.ends_at, nearby)
    return issues


def _certificate_issues(volunteer: Volunteer, role: ShiftRole, day: date) -> list[Issue]:
    """Explain a missing certificate, or one that ends before the shift."""
    if not role.certificate_type:
        return []
    if volunteer.has_certificate(role.certificate_type, day):
        return []
    name = volunteer.first_name
    held = [c for c in volunteer.certificates if c.type == role.certificate_type]
    if held:
        latest = max(held, key=lambda c: c.expires_on)
        if latest.expires_on < day:
            return [
                error(
                    "role",
                    "cert_expired",
                    f"{name}'s {role.certificate_type} ends "
                    f"{format_short_date(latest.expires_on)}, before the shift.",
                    Kind.SEMANTIC,
                )
            ]
    return [
        error(
            "role",
            "cert_missing",
            f"{name} needs a valid {role.certificate_type} on {format_short_date(day)}.",
            Kind.SEMANTIC,
        )
    ]


def places_text(open_places: int) -> str:
    """Words for open places: '1 place open'."""
    return f"{plural(open_places, 'place')} open"
