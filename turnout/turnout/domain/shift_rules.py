"""Checks for shifts and for hours: times, length, places needed, repeats and travel time."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from turnout.domain.constants import (
    DATE_TEXT_MAX,
    LIST_MAX,
    MAX_NEEDED,
    MAX_SERIES_SHIFTS,
    MAX_SHIFT_HOURS,
    MIN_NEEDED,
    NOTE_MAX,
    QUARTER_HOUR,
    ROLE_NAME_MAX,
    SHORT_GAP_MINUTES,
    SHORT_TEXT_MAX,
)
from turnout.domain.formatting import (
    format_duration,
    format_time,
    parse_date,
    parse_time,
    plural,
)
from turnout.domain.issues import Issue, Kind, Level, error, warning
from turnout.domain.validation import (
    check_date_range,
    check_name,
    clean_text,
    too_long,
    too_many,
)


@dataclass(frozen=True)
class RoleDraft:
    """One kind of place on a shift, as typed."""

    name: str = ""
    needed: str = "1"
    min_age: str = "0"
    certificate_type: str = ""
    required_skills: tuple[str, ...] = ()
    preferred_skills: tuple[str, ...] = ()


@dataclass(frozen=True)
class ShiftDraft:
    """Everything the shift form collects, still as text. Leave end_date empty for same-day."""

    program_id: int = 0
    title: str = ""
    place: str = ""
    date: str = ""
    start: str = ""
    end: str = ""
    end_date: str = ""
    roles: tuple[RoleDraft, ...] = ()
    repeat_until: str = ""


@dataclass(frozen=True)
class NearbyShift:
    """Another shift the new one is compared with for travel time."""

    title: str
    place: str
    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True)
class ParsedRole:
    """A role that passed its checks."""

    name: str
    needed: int
    min_age: int
    certificate_type: str
    required_skills: frozenset[str]
    preferred_skills: frozenset[str]


@dataclass(frozen=True)
class ParsedShift:
    """A shift draft that passed every check, with real datetimes."""

    program_id: int
    title: str
    place: str
    starts_at: datetime
    ends_at: datetime
    roles: tuple[ParsedRole, ...]
    repeat_until: date | None


def _whole_number(text: str) -> int | None:
    """Read a whole number, or None."""
    try:
        return int(text.strip())
    except ValueError:
        return None


def _check_times(
    draft: ShiftDraft, today: date
) -> tuple[datetime | None, datetime | None, list[Issue]]:
    """Check date, start and end together; return the datetimes when they make sense."""
    issues: list[Issue] = []
    if max(len(draft.date), len(draft.start), len(draft.end), len(draft.end_date)) > DATE_TEXT_MAX:
        return None, None, [error("date", "date_shape", "Enter a real date, such as 2027-04-17.")]
    day, start, end = parse_date(draft.date), parse_time(draft.start), parse_time(draft.end)
    if day is None:
        issues.append(error("date", "date_shape", "Enter a real date, such as 2027-04-17."))
    if start is None:
        issues.append(error("start", "time_shape", "Enter a real start time, such as 3:30 pm."))
    if end is None:
        issues.append(error("end", "time_shape", "Enter a real end time, such as 6:00 pm."))
    end_day = day
    if draft.end_date.strip():
        end_day = parse_date(draft.end_date)
        if end_day is None:
            issues.append(error("end_date", "date_shape", "Enter a real end date."))
        elif day and end_day < day:
            issues.append(
                error("end_date", "end_date_early", "The end date is before the start date.")
            )
        else:
            issues += check_date_range(end_day, today, "end_date")
    if day is not None:
        issues += check_date_range(day, today)
    if issues or day is None or start is None or end is None or end_day is None:
        return None, None, issues
    starts, ends = datetime.combine(day, start), datetime.combine(end_day, end)
    if ends <= starts:
        text = "This shift ends before it starts." if ends < starts else "This shift has no length."
        issues.append(
            error(
                "end",
                "end_before_start",
                f"{text} Change the end time to later than {format_time(starts)}.",
                Kind.SEMANTIC,
            )
        )
        return None, None, issues
    hours = (ends - starts).total_seconds() / 3600
    if hours > MAX_SHIFT_HOURS:
        issues.append(
            error(
                "end",
                "shift_long",
                f"Shifts can last up to {MAX_SHIFT_HOURS} hours. This one lasts "
                f"{format_duration(hours * 60)}.",
                Kind.SEMANTIC,
            )
        )
    if day < today:
        issues.append(
            warning(
                "date",
                "date_past",
                "This date has already passed. Create the shift anyway?",
                confirm="Create anyway",
            )
        )
    return starts, ends, issues


def _check_role(role: RoleDraft, index: int) -> tuple[ParsedRole | None, list[Issue]]:
    """Check one role row."""
    prefix = f"roles.{index}"
    issues = check_name(role.name, "role name", f"{prefix}.name", ROLE_NAME_MAX)
    issues += too_long(f"{prefix}.certificate_type", role.certificate_type, SHORT_TEXT_MAX, "type")
    issues += too_many(f"{prefix}.skills", len(role.required_skills), "skills")
    issues += too_many(f"{prefix}.skills", len(role.preferred_skills), "skills")
    for word in (*role.required_skills, *role.preferred_skills):
        issues += too_long(f"{prefix}.skills", word, SHORT_TEXT_MAX, "skill")
    if max(len(role.needed), len(role.min_age)) > 6:
        return None, [
            *issues,
            error(
                f"{prefix}.needed",
                "needed_range",
                f"People needed must be a whole number from {MIN_NEEDED} to {MAX_NEEDED}.",
            ),
        ]
    needed = _whole_number(role.needed)
    if needed is None or not MIN_NEEDED <= needed <= MAX_NEEDED:
        issues.append(
            error(
                f"{prefix}.needed",
                "needed_range",
                f"People needed must be a whole number from {MIN_NEEDED} to {MAX_NEEDED}.",
            )
        )
    min_age = _whole_number(role.min_age or "0")
    if min_age is None or not 0 <= min_age <= 99:
        issues.append(
            error(f"{prefix}.min_age", "age_range", "Minimum age must be a whole number up to 99.")
        )
    if issues or needed is None or min_age is None:
        return None, issues
    return (
        ParsedRole(
            clean_text(role.name),
            needed,
            min_age,
            clean_text(role.certificate_type),
            frozenset(clean_text(s) for s in role.required_skills if clean_text(s)),
            frozenset(clean_text(s) for s in role.preferred_skills if clean_text(s)),
        ),
        issues,
    )


def travel_warnings(
    title: str, place: str, starts: datetime, ends: datetime, nearby: Sequence[NearbyShift]
) -> list[Issue]:
    """Warn when another shift at a different place ends or starts within 30 minutes."""
    out: list[Issue] = []
    for other in nearby:
        if other.place.strip().lower() == place.strip().lower():
            continue
        gap = (
            (starts - other.ends_at)
            if other.ends_at <= starts
            else (other.starts_at - ends)
            if other.starts_at >= ends
            else None
        )
        if gap is not None and gap < timedelta(minutes=SHORT_GAP_MINUTES):
            minutes = int(gap.total_seconds() // 60)
            out.append(
                warning(
                    "start",
                    "travel_gap",
                    f"{other.title} at {other.place} is only {plural(minutes, 'minute')} away "
                    f"in time from {title or 'this shift'} at {place}. Allow time to travel.",
                )
            )
    return out


def validate_shift(
    draft: ShiftDraft, today: date, nearby: Sequence[NearbyShift] = ()
) -> tuple[ParsedShift | None, list[Issue]]:
    """Check a whole shift form. Returns the parsed shift only when no error remains."""
    issues = [
        *check_name(draft.title, "shift name", "title"),
        *check_name(draft.place, "place", "place"),
    ]
    starts, ends, time_issues = _check_times(draft, today)
    issues += time_issues
    roles: list[ParsedRole] = []
    if not draft.roles:
        issues.append(error("roles", "roles_required", "Add at least one role, such as Greeter."))
    issues += too_many("roles", len(draft.roles), "roles")
    for index, role_draft in enumerate(draft.roles[:LIST_MAX]):
        role, role_issues = _check_role(role_draft, index)
        issues += role_issues
        if role:
            roles.append(role)
    names = [r.name.lower() for r in roles]
    if len(set(names)) != len(names):
        issues.append(error("roles", "role_twice", "Each role can appear once on a shift."))
    repeat = _check_repeat(draft, starts, issues)
    if starts and ends:
        issues += travel_warnings(
            clean_text(draft.title), clean_text(draft.place), starts, ends, nearby
        )
    if any(i.level is Level.ERROR for i in issues) or starts is None or ends is None:
        return None, issues
    parsed = ParsedShift(
        draft.program_id,
        clean_text(draft.title),
        clean_text(draft.place),
        starts,
        ends,
        tuple(roles),
        repeat,
    )
    return parsed, issues


def _check_repeat(draft: ShiftDraft, starts: datetime | None, issues: list[Issue]) -> date | None:
    """Check the 'repeat weekly until' date and add any issue to the list."""
    if not draft.repeat_until.strip():
        return None
    until = parse_date(draft.repeat_until) if len(draft.repeat_until) <= DATE_TEXT_MAX else None
    if until is None:
        issues.append(error("repeat_until", "date_shape", "Enter a real date to repeat until."))
        return None
    if starts is None:
        return until
    if until <= starts.date():
        issues.append(
            error(
                "repeat_until",
                "repeat_order",
                "Repeat until a date after the first shift, or turn repeating off.",
                Kind.SEMANTIC,
            )
        )
    elif len(repeat_dates(starts.date(), until)) > MAX_SERIES_SHIFTS:
        issues.append(
            error(
                "repeat_until",
                "repeat_many",
                f"A series can have up to {MAX_SERIES_SHIFTS} shifts. Choose an earlier date.",
                Kind.SEMANTIC,
            )
        )
    return until


def repeat_dates(first: date, until: date | None) -> list[date]:
    """Dates of a weekly series from the first day up to and including the last day."""
    days = [first]
    if until is None:
        return days
    while days[-1] + timedelta(days=7) <= until and len(days) <= MAX_SERIES_SHIFTS:
        days.append(days[-1] + timedelta(days=7))
    return days


def validate_hours(
    text: str, shift_minutes: int, reason: str = ""
) -> tuple[int | None, list[Issue]]:
    """Check hours typed for one person: 0 to 24, quarter hours, reason above shift length."""
    if len(reason) > NOTE_MAX or len(text) > DATE_TEXT_MAX:
        return None, [
            error("hours", "text_long", f"The reason can have up to {NOTE_MAX} characters.")
            if len(reason) > NOTE_MAX
            else error("hours", "hours_shape", "Enter hours as a number from 0 to 24.")
        ]
    try:
        hours = float(text.strip().replace(",", "."))
    except ValueError:
        hours = float("nan")
    if hours != hours or not 0 <= hours <= 24:  # NaN fails every comparison.
        return None, [error("hours", "hours_shape", "Enter hours as a number from 0 to 24.")]
    minutes = round(hours * 60)
    if minutes % QUARTER_HOUR != 0:
        return None, [error("hours", "hours_quarter", "Round hours to the nearest quarter hour.")]
    if minutes > shift_minutes and not reason.strip():
        return None, [
            error(
                "hours",
                "hours_over",
                f"The shift was {format_duration(shift_minutes)}. Add a reason to record "
                f"{format_duration(minutes)}.",
                Kind.SEMANTIC,
            )
        ]
    return minutes, []
