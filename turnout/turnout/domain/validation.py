"""Checks for people: names, emails, phones, birth dates, certificates and availability.

Every function returns a list of Issue and never raises, whatever text it is given.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, time

from turnout.domain.constants import (
    ADULT_AGE,
    DATE_TEXT_MAX,
    EMAIL_MAX,
    FIRST_YEAR,
    LIST_MAX,
    MAX_AGE,
    NAME_MAX,
    NAME_MIN,
    PHONE_DIGITS,
    PHONE_TEXT_MAX,
    SHORT_TEXT_MAX,
    YEARS_AHEAD,
)
from turnout.domain.formatting import (
    format_date,
    format_phone,
    format_short_date,
    parse_date,
    parse_time,
    phone_digits,
)
from turnout.domain.issues import Issue, Kind, Level, error, warning
from turnout.domain.models import Availability, Certificate, age_on

_EMAIL = re.compile(r"^[^@\s,;<>()]+@[^@\s,;<>()]+\.[^@\s,;<>()]{2,}$")
_FIELD_MAX = SHORT_TEXT_MAX


@dataclass(frozen=True)
class CertificateDraft:
    """A certificate as typed: dates are still text."""

    type: str = ""
    issued_on: str = ""
    expires_on: str = ""


@dataclass(frozen=True)
class AvailabilityDraft:
    """A weekly free window as typed. Weekday 0 is Monday."""

    weekday: int = 0
    start: str = ""
    end: str = ""


@dataclass(frozen=True)
class VolunteerDraft:
    """Everything a volunteer form collects, still as text."""

    name: str = ""
    email: str = ""
    phone: str = ""
    birth_date: str = ""
    area: str = ""
    emergency_name: str = ""
    emergency_phone: str = ""
    skills: tuple[str, ...] = ()
    interests: tuple[str, ...] = ()
    certificates: tuple[CertificateDraft, ...] = ()
    availability: tuple[AvailabilityDraft, ...] = ()
    goal_hours: str = ""


@dataclass(frozen=True)
class VolunteerContext:
    """What the checks compare a draft against: the clock, the rules and other records."""

    today: date
    min_age: int
    emails: Mapping[str, tuple[int, str]] = field(default_factory=dict)
    self_id: int | None = None


@dataclass(frozen=True)
class ParsedVolunteer:
    """A draft that passed every check, with real dates and clean values."""

    name: str
    email: str
    phone: str
    birth_date: date
    area: str
    emergency_name: str
    emergency_phone: str
    skills: frozenset[str]
    interests: frozenset[str]
    certificates: tuple[Certificate, ...]
    availability: tuple[Availability, ...]
    goal_hours: float | None


def clean_text(text: str) -> str:
    """Trim and collapse inner whitespace and control characters."""
    return " ".join("".join(ch if ch.isprintable() else " " for ch in text).split())


def too_long(field_name: str, text: str, limit: int, label: str) -> list[Issue]:
    """An error when the text is longer than the limit. Call it before any pattern or parse."""
    if len(text) <= limit:
        return []
    return [
        error(
            field_name,
            "text_long",
            f"The {label} can have up to {limit} characters. This one has {len(text)}.",
        )
    ]


def too_many(field_name: str, count: int, label: str) -> list[Issue]:
    """An error when a list holds more entries than any real record would."""
    if count <= LIST_MAX:
        return []
    return [error(field_name, "list_long", f"Add up to {LIST_MAX} {label}. There are {count}.")]


def check_date_range(day: date, today: date, field_name: str = "date") -> list[Issue]:
    """Shift and hours dates run from the year 2000 to two years ahead."""
    latest = _years_ahead(today)
    if day.year >= FIRST_YEAR and day <= latest:
        return []
    return [
        error(
            field_name,
            "date_range",
            f"Choose a date from January 1, {FIRST_YEAR} to {format_date(latest)}.",
            Kind.SEMANTIC,
        )
    ]


def _years_ahead(today: date) -> date:
    """The latest date allowed: two years from today."""
    try:
        return today.replace(year=today.year + YEARS_AHEAD)
    except ValueError:  # February 29
        return today.replace(year=today.year + YEARS_AHEAD, day=28)


def article(label: str) -> str:
    """'a' or 'an' for a label: an emergency contact name, a name."""
    return "an" if label[:1].lower() in "aeiou" else "a"


def check_name(
    name: str, label: str = "name", field_name: str = "name", limit: int = NAME_MAX
) -> list[Issue]:
    """A name has 1 to 80 characters once trimmed (a role name, 40)."""
    if len(name) > 4 * limit:  # clean the start only: never scan a huge text
        return [
            error(
                field_name,
                "name_long",
                f"A {label} can have up to {limit} characters. This one has {len(name)}.",
            )
        ]
    length = len(clean_text(name))
    if length < NAME_MIN:
        return [error(field_name, "name_required", f"Enter {article(label)} {label}.")]
    if length > limit:
        return [
            error(
                field_name,
                "name_long",
                f"A {label} can have up to {limit} characters. This one has {length}.",
            )
        ]
    return []


def check_email(email: str, ctx: VolunteerContext) -> list[Issue]:
    """Email needs a name, an @ and a domain, and must not belong to someone else."""
    text = email.strip()
    if not text:
        return []
    if len(text) > EMAIL_MAX or not _EMAIL.match(text):
        return [error("email", "email_shape", "Enter an email like name@example.org.")]
    owner = ctx.emails.get(text.lower())
    if owner and owner[0] != ctx.self_id:
        return [
            error(
                "email",
                "email_taken",
                f"{owner[1]} already uses this email. Open {owner[1].split(' ')[0]}'s record?",
                Kind.SEMANTIC,
                related_id=owner[0],
            )
        ]
    return []


def check_phone(phone: str, label: str = "phone") -> list[Issue]:
    """A phone number is ten digits, with any punctuation."""
    if not phone.strip():
        return []
    if len(phone) > PHONE_TEXT_MAX:
        return too_long(label, phone, PHONE_TEXT_MAX, "phone number")
    if len(phone_digits(phone)) != PHONE_DIGITS:
        return [
            error(
                label,
                "phone_shape",
                f"Enter a {PHONE_DIGITS}-digit phone number, such as {format_phone('5555550142')}.",
            )
        ]
    return []


def check_birth_date(text: str, ctx: VolunteerContext) -> list[Issue]:
    """The birth date is real, not in the future, and meets the minimum age."""
    if len(text) > DATE_TEXT_MAX:
        return too_long("birth_date", text, DATE_TEXT_MAX, "birth date")
    born = parse_date(text)
    if born is None:
        return [
            error(
                "birth_date",
                "date_shape",
                "Enter a real date, such as 2011-04-17 or 4/17/2011.",
            )
        ]
    if born > ctx.today:
        return [
            error(
                "birth_date",
                "date_future",
                "This birth date is in the future. Check the year.",
                Kind.SEMANTIC,
            )
        ]
    age = age_on(born, ctx.today)
    if age > MAX_AGE:
        return [
            error(
                "birth_date",
                "date_old",
                f"Check the year. This date is more than {MAX_AGE} years ago.",
                Kind.SEMANTIC,
            )
        ]
    if age < ctx.min_age:
        return [
            error(
                "birth_date",
                "age_minimum",
                f"Volunteers must be {ctx.min_age} or older. This date makes them {age}.",
                Kind.SEMANTIC,
            )
        ]
    return []


def check_certificate(
    draft: CertificateDraft, shift_day: date | None = None, label: str = "certificates"
) -> list[Issue]:
    """A certificate has a type, real dates, and an expiry after issue (and after the shift)."""
    issues: list[Issue] = too_long(label, draft.type, SHORT_TEXT_MAX, "certificate type")
    if not clean_text(draft.type[: SHORT_TEXT_MAX + 1]):
        issues.append(error(label, "cert_type", "Choose the certificate type."))
    if max(len(draft.issued_on), len(draft.expires_on)) > DATE_TEXT_MAX:
        return [
            *issues,
            error(label, "cert_date", "Enter real certificate dates, such as 2026-11-30."),
        ]
    issued, expires = parse_date(draft.issued_on), parse_date(draft.expires_on)
    if issued is None or expires is None:
        issues.append(
            error(label, "cert_date", "Enter real certificate dates, such as 2026-11-30.")
        )
    elif expires <= issued:
        issues.append(
            error(
                label,
                "cert_order",
                "This certificate ends before it starts. Check the issue and expiry dates.",
                Kind.SEMANTIC,
            )
        )
    elif shift_day is not None and expires < shift_day:
        issues.append(
            error(
                label,
                "cert_expired",
                f"This certificate ends {format_short_date(expires)}, before the shift.",
                Kind.SEMANTIC,
            )
        )
    return issues


def check_availability(draft: AvailabilityDraft) -> list[Issue]:
    """A free window needs a weekday and an end time after its start."""
    too_big = max(len(draft.start), len(draft.end)) > DATE_TEXT_MAX
    start = None if too_big else parse_time(draft.start)
    end = None if too_big else parse_time(draft.end)
    if not 0 <= draft.weekday <= 6 or start is None or end is None:
        return [
            error("availability", "avail_shape", "Enter a weekday and real start and end times.")
        ]
    if end <= start:
        return [
            error(
                "availability",
                "avail_order",
                "A free window must end after it starts.",
                Kind.SEMANTIC,
            )
        ]
    return []


def check_goal(text: str) -> list[Issue]:
    """The hours goal is empty or a number from 1 to 1000."""
    if not text.strip():
        return []
    if len(text) > DATE_TEXT_MAX:
        return too_long("goal_hours", text, DATE_TEXT_MAX, "goal")
    try:
        value = float(text)
    except ValueError:
        return [error("goal_hours", "goal_shape", "Enter the goal as a number of hours.")]
    if not 1 <= value <= 1000:  # NaN and infinity fall outside as well
        return [error("goal_hours", "goal_range", "The goal must be between 1 and 1000 hours.")]
    return []


def validate_volunteer(
    draft: VolunteerDraft, ctx: VolunteerContext
) -> tuple[ParsedVolunteer | None, list[Issue]]:
    """Check a whole volunteer form. Returns the parsed volunteer only when no error remains."""
    issues = check_name(draft.name)
    issues += too_long("area", draft.area, SHORT_TEXT_MAX, "area")
    issues += too_many("skills", len(draft.skills), "skills")
    issues += too_many("interests", len(draft.interests), "interests")
    issues += too_many("certificates", len(draft.certificates), "certificates")
    issues += too_many("availability", len(draft.availability), "free times")
    for word in (*draft.skills, *draft.interests):
        issues += too_long("skills", word, SHORT_TEXT_MAX, "skill or interest")
    issues += check_email(draft.email, ctx)
    issues += check_phone(draft.phone)
    issues += check_birth_date(draft.birth_date, ctx)
    issues += (
        check_name(draft.emergency_name, "emergency contact name", "emergency_name")
        if (draft.emergency_name.strip() or draft.emergency_phone.strip())
        else []
    )
    issues += check_phone(draft.emergency_phone, "emergency_phone")
    mine = phone_digits(draft.phone[:PHONE_TEXT_MAX])
    if mine and mine == phone_digits(draft.emergency_phone[:PHONE_TEXT_MAX]):
        issues.append(
            error(
                "emergency_phone",
                "phone_same",
                "The emergency contact needs a different number.",
                Kind.SEMANTIC,
            )
        )
    for cert in draft.certificates[:LIST_MAX]:
        issues += check_certificate(cert)
    for window in draft.availability[:LIST_MAX]:
        issues += check_availability(window)
    issues += check_goal(draft.goal_hours)
    born = parse_date(draft.birth_date)
    if (
        born
        and not issues
        and age_on(born, ctx.today) < ADULT_AGE
        and not draft.emergency_phone.strip()
    ):
        issues.append(
            warning(
                "emergency_phone",
                "minor_contact",
                "This volunteer is under 18. Add an emergency contact.",
                confirm="Save anyway",
            )
        )
    if any(i.level is Level.ERROR for i in issues) or born is None:
        return None, issues
    return _parse(draft, born), issues


def _parse(draft: VolunteerDraft, born: date) -> ParsedVolunteer:
    """Turn a draft that passed its checks into clean typed values."""
    certificates: list[Certificate] = []
    for cert in draft.certificates:
        issued, expires = parse_date(cert.issued_on), parse_date(cert.expires_on)
        if issued and expires:
            certificates.append(Certificate(clean_text(cert.type), issued, expires))
    windows: list[Availability] = []
    for window in draft.availability:
        start, end = parse_time(window.start), parse_time(window.end)
        if isinstance(start, time) and isinstance(end, time):
            windows.append(Availability(window.weekday, start, end))
    return ParsedVolunteer(
        name=clean_text(draft.name),
        email=draft.email.strip().lower(),
        phone=phone_digits(draft.phone),
        birth_date=born,
        area=clean_text(draft.area)[:_FIELD_MAX],
        emergency_name=clean_text(draft.emergency_name),
        emergency_phone=phone_digits(draft.emergency_phone),
        skills=frozenset(clean_text(s) for s in draft.skills if clean_text(s)),
        interests=frozenset(clean_text(s) for s in draft.interests if clean_text(s)),
        certificates=tuple(certificates),
        availability=tuple(windows),
        goal_hours=float(draft.goal_hours) if draft.goal_hours.strip() else None,
    )
