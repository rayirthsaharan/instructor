"""Records for the volunteer's own screens. They hold only the signed-in person's data."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from turnout.services.report_views import ServiceRecord


@dataclass(frozen=True)
class Session:
    """Who is signed in. volunteer_id is set for volunteers only."""

    role: str  # "coordinator" or "volunteer"
    name: str
    volunteer_id: int | None = None

    @property
    def is_coordinator(self) -> bool:
        """True for the coordinator."""
        return self.role == "coordinator"


@dataclass(frozen=True)
class Suggestion:
    """A shift that suits the volunteer, with why."""

    shift_id: int
    role_id: int
    date_label: str  # "Wed, April 14"
    time_label: str  # "3:30 pm to 6:00 pm"
    heading: str  # "Homework help: Tutor"
    place_line: str  # "Eastside Library. 1 place left."
    reason: str  # "You tutor math and you are free on Wednesdays."
    sign_up_label: str


@dataclass(frozen=True)
class FindAShift:
    """The volunteer's home screen."""

    greeting: str  # "Hi Maya, 3 shifts suit you"
    hours_done: float
    goal_hours: float | None
    progress_label: str  # "26.5 of 40 hours"
    progress_share: float  # 0 to 1 for a progress bar
    goal_text: str  # "toward your school goal"
    next_shift: str  # "Thu, April 15, 5:00 pm, Food sorting" or ""
    suggestions: tuple[Suggestion, ...]
    hidden_count: int
    hidden_text: str  # "1 more open shift isn't listed because drivers must be 18 or older."
    week_start: date
    previous_week: date
    next_week: date
    empty_text: str


@dataclass(frozen=True)
class MyShift:
    """One of the volunteer's own shifts."""

    booking_id: int
    shift_id: int
    title: str
    role_name: str
    place: str
    date_label: str
    time_label: str
    status_label: str
    can_cancel: bool


@dataclass(frozen=True)
class MySchedule:
    """Coming shifts."""

    upcoming: tuple[MyShift, ...]
    empty_text: str


@dataclass(frozen=True)
class MyHoursRow:
    """A past shift and the hours it counted."""

    date_label: str
    title: str
    role_name: str
    hours_label: str
    status_label: str


@dataclass(frozen=True)
class MyHours:
    """The My hours screen and its service record."""

    total_label: str
    goal_label: str
    progress_share: float
    rows: tuple[MyHoursRow, ...]
    empty_text: str
    record: ServiceRecord
