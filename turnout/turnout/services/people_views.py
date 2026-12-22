"""Ready-to-show records for the people screens."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from turnout.domain.models import ApplicantStage, ApplicantStep, VolunteerStatus
from turnout.domain.validation import VolunteerDraft


@dataclass(frozen=True)
class PeopleFilter:
    """Combined filters for the people list. Empty values mean 'no filter'.

    statuses empty means active, inactive and applicant people (archived are on their own list).
    """

    text: str = ""
    skill: str = ""
    statuses: tuple[VolunteerStatus, ...] = ()
    free_day: int | None = None  # 0 is Monday.
    needs_check: bool = False  # Only people with a certificate ending soon or who went quiet.


@dataclass(frozen=True)
class PersonRow:
    """One line of a people list."""

    volunteer_id: int
    name: str
    status: VolunteerStatus
    status_label: str
    area: str
    skills: tuple[str, ...]
    next_shift: str
    hours: float
    hours_label: str
    flags: tuple[str, ...]  # "Driver certificate ends in 12 days"


@dataclass(frozen=True)
class PeopleList:
    """The people list and its empty-state hint."""

    rows: tuple[PersonRow, ...]
    count_text: str  # "61 people"
    empty_text: str  # "No one matches. Clear the Saturday filter to see 14 people."
    skills: tuple[str, ...]  # Choices for the skill filter.


@dataclass(frozen=True)
class CertificateView:
    """A certificate with its state in words."""

    type: str
    issued_label: str
    expires_label: str
    status_label: str  # "Valid to Nov 2027", "Ends in 12 days", "Expired"
    expiring: bool
    expired: bool


@dataclass(frozen=True)
class UpcomingRow:
    """A coming shift on a person's page."""

    booking_id: int
    shift_id: int
    title: str
    role_name: str
    place: str
    when: str
    can_cancel: bool


@dataclass(frozen=True)
class HistoryRow:
    """A past shift on a person's page."""

    shift_id: int
    title: str
    role_name: str
    when: str
    status_label: str
    hours_label: str


@dataclass(frozen=True)
class ChangeView:
    """A line of a record's change history."""

    when: str
    actor: str
    summary: str


@dataclass(frozen=True)
class StepView:
    """An applicant step and whether it is done."""

    step: ApplicantStep
    label: str
    done: bool
    done_label: str


@dataclass(frozen=True)
class PersonDetail:
    """Everything on one person's page. Contains private fields: coordinator screens only."""

    volunteer_id: int
    name: str
    status: VolunteerStatus
    status_label: str
    email: str
    phone: str  # Shown as (555) 555-0142.
    birth_date: str
    age: int
    area: str
    emergency_name: str
    emergency_phone: str
    skills: tuple[str, ...]
    interests: tuple[str, ...]
    certificates: tuple[CertificateView, ...]
    availability: tuple[str, ...]  # "Wednesday, 3:00 pm to 6:00 pm"
    upcoming: tuple[UpcomingRow, ...]
    upcoming_empty: str  # "No shifts yet. Find one that suits Priya."
    history: tuple[HistoryRow, ...]
    changes: tuple[ChangeView, ...]
    hours: float
    hours_label: str
    attended: int
    no_shows: int
    reliability_label: str  # "Attended 11 of 12 shifts" or "New, no shifts yet"
    goal_hours: float | None
    steps: tuple[StepView, ...]
    draft: VolunteerDraft  # Fill the edit form with this.
    can_archive: bool
    can_restore: bool


@dataclass(frozen=True)
class ApplicantCard:
    """An applicant on the board."""

    volunteer_id: int
    name: str
    stage: ApplicantStage
    steps: tuple[StepView, ...]
    next_step: str  # "Next: interview"
    can_activate: bool
    waiting: str  # "Applied 9 days ago"


@dataclass(frozen=True)
class ApplicantColumn:
    """One column of the applicants board."""

    stage: ApplicantStage
    title: str
    cards: tuple[ApplicantCard, ...]


@dataclass(frozen=True)
class ApplicantBoard:
    """The applicants board with its empty-state text."""

    columns: tuple[ApplicantColumn, ...]
    total: int
    empty_text: str


@dataclass(frozen=True)
class AtRiskRow:
    """A regular volunteer who has gone quiet."""

    volunteer_id: int
    name: str
    last_served: date
    last_served_label: str  # The date only, such as "February 4" (not a sentence).
    days_quiet: int
    usual_gap_days: int
    attended: int
    # The one full sentence to show, such as "Usually serves every 7 days. Last served February 4,
    # 67 days ago."
    reason: str
    message: str  # Text to copy.


@dataclass(frozen=True)
class ExpiringCertificate:
    """A certificate ending soon."""

    volunteer_id: int
    name: str
    cert_type: str
    expires_label: str
    days_left: int


@dataclass(frozen=True)
class GapRow:
    """A certificate or skill that open places depend on, and how few people have it."""

    kind: str  # "certificate" or "skill"
    name: str
    open_places: int
    shifts: int
    people: int
    people_per_place: float
    text: str  # "Driver certificate: 6 open places on 5 shifts, 16 people could fill them."


@dataclass(frozen=True)
class SkillsGap:
    """Skills to recruit for, fewest people per place first."""

    rows: tuple[GapRow, ...]
    headline: str
    window_days: int
    empty_text: str


@dataclass(frozen=True)
class ShiftBrief:
    """A shift named on the Programs screen."""

    shift_id: int
    title: str
    when: str
    open_places: int


@dataclass(frozen=True)
class ProgramRow:
    """A program with how often its shifts were short."""

    program_id: int
    name: str
    area: str
    causes: tuple[str, ...]
    upcoming: int
    past: int
    short: int
    short_text: str  # "Short on 3 of 12 shifts"
    next_shifts: tuple[ShiftBrief, ...] = field(default_factory=tuple)
    archived: bool = False


@dataclass(frozen=True)
class ProgramList:
    """The programs screen content."""

    rows: tuple[ProgramRow, ...]
    empty_text: str
