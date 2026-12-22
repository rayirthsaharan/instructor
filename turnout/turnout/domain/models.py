"""Plain typed records for the things Turnout manages, and the Enums that fix their states."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import StrEnum


class VolunteerStatus(StrEnum):
    """Where a person stands with the organization."""

    APPLICANT = "applicant"
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class ApplicantStage(StrEnum):
    """Columns of the applicants board, in order."""

    APPLIED = "applied"
    SCREENING = "screening"
    ACTIVE = "active"


class ApplicantStep(StrEnum):
    """Checks every applicant must finish before becoming active."""

    APPLICATION = "application"
    INTERVIEW = "interview"
    ORIENTATION = "orientation"
    BACKGROUND = "background"


STEP_LABELS: dict[ApplicantStep, str] = {
    ApplicantStep.APPLICATION: "Application reviewed",
    ApplicantStep.INTERVIEW: "Interview",
    ApplicantStep.ORIENTATION: "Orientation",
    ApplicantStep.BACKGROUND: "Background check",
}


class BookingStatus(StrEnum):
    """Life of one booking, from signing up to hours counted."""

    BOOKED = "booked"
    CHECKED_IN = "checked_in"
    ATTENDED = "attended"
    NO_SHOW = "no_show"
    EXCUSED = "excused"
    CANCELLED = "cancelled"


# Statuses that still hold a place and block other shifts at the same time.
LIVE_BOOKING = (BookingStatus.BOOKED, BookingStatus.CHECKED_IN)
# Statuses that count toward the places a shift has filled.
FILLING_BOOKING = (BookingStatus.BOOKED, BookingStatus.CHECKED_IN, BookingStatus.ATTENDED)


class ShiftStatus(StrEnum):
    """Whether a shift is still running, finished or called off."""

    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class AccountRole(StrEnum):
    """Kinds of sign-in."""

    COORDINATOR = "coordinator"
    VOLUNTEER = "volunteer"


def age_on(born: date, day: date) -> int:
    """Whole years old on a day (leap-day birthdays count from March 1)."""
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


@dataclass(frozen=True)
class Certificate:
    """A credential with dates, for example a driver certificate."""

    type: str
    issued_on: date
    expires_on: date

    def valid_on(self, day: date) -> bool:
        """Tell whether the certificate covers the given day (expiry day included)."""
        return self.issued_on <= day <= self.expires_on


@dataclass(frozen=True)
class Availability:
    """A weekly window when a person is free. Weekday 0 is Monday."""

    weekday: int
    start: time
    end: time

    def covers(self, start: datetime, end: datetime) -> bool:
        """Tell whether a shift that starts and ends on one day fits inside the window."""
        if start.date() != end.date() or start.weekday() != self.weekday:
            return False
        return self.start <= start.time() and end.time() <= self.end


@dataclass(frozen=True)
class Volunteer:
    """A person known to the organization, with everything matching needs."""

    id: int
    name: str
    email: str
    phone: str
    birth_date: date
    area: str
    emergency_name: str
    emergency_phone: str
    status: VolunteerStatus
    stage: ApplicantStage | None = None
    archived_at: datetime | None = None
    goal_hours: float | None = None
    created_on: date | None = None
    skills: frozenset[str] = frozenset()
    interests: frozenset[str] = frozenset()
    certificates: tuple[Certificate, ...] = ()
    availability: tuple[Availability, ...] = ()
    steps_done: frozenset[ApplicantStep] = frozenset()

    @property
    def first_name(self) -> str:
        """First word of the name, used in friendly messages."""
        return self.name.split(" ")[0] if self.name else ""

    def age_on(self, day: date) -> int:
        """Whole years old on the given day (leap-day birthdays count on March 1)."""
        return age_on(self.birth_date, day)

    def has_certificate(self, cert_type: str, day: date) -> bool:
        """Tell whether a certificate of this type is valid on the day."""
        return any(c.type == cert_type and c.valid_on(day) for c in self.certificates)


@dataclass(frozen=True)
class Program:
    """A kind of work the organization offers, for example Food pantry."""

    id: int
    name: str
    area: str
    causes: frozenset[str] = frozenset()
    archived_at: datetime | None = None


@dataclass(frozen=True)
class ShiftRole:
    """One kind of place on a shift, for example Driver, with how many are needed."""

    id: int
    shift_id: int
    name: str
    needed: int
    min_age: int = 0
    certificate_type: str = ""
    required_skills: frozenset[str] = frozenset()
    preferred_skills: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Shift:
    """A block of time at a place when volunteers are needed."""

    id: int
    program_id: int
    title: str
    place: str
    starts_at: datetime
    ends_at: datetime
    status: ShiftStatus = ShiftStatus.OPEN
    series_id: int | None = None

    @property
    def minutes(self) -> int:
        """Length of the shift in minutes."""
        return int((self.ends_at - self.starts_at).total_seconds() // 60)

    def overlaps(self, other: Shift) -> bool:
        """Two shifts overlap when each one starts before the other ends."""
        return self.starts_at < other.ends_at and other.starts_at < self.ends_at


@dataclass(frozen=True)
class Booking:
    """A volunteer's place in one role of one shift."""

    id: int
    role_id: int
    volunteer_id: int
    status: BookingStatus
    checked_in_at: datetime | None = None
    minutes: int | None = None
    note: str = ""


@dataclass(frozen=True)
class VolunteerStats:
    """What a volunteer's past shifts say about them; matching and at-risk use it."""

    attended: int = 0
    no_shows: int = 0
    last_served: date | None = None
    attended_dates: tuple[date, ...] = field(default_factory=tuple)
    minutes: int = 0
