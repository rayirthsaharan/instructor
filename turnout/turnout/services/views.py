"""Ready-to-show records for the schedule screens: coverage, shift detail, who to ask, check-in.

Every field is text or a number a screen can show as it is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from turnout.domain.models import BookingStatus, ShiftStatus


@dataclass(frozen=True)
class RolePlaces:
    """One role on a shift and how many of its places are filled."""

    role_id: int
    name: str
    needed: int
    filled: int
    open: int
    min_age: int
    certificate: str
    accessible: str  # For example "Driver, 1 of 2 places filled".


@dataclass(frozen=True)
class ShiftCard:
    """A shift as one row of the Coverage board."""

    shift_id: int
    program_id: int
    program: str
    title: str
    place: str
    starts_at: datetime
    ends_at: datetime
    weekday: str  # Wed
    day_number: int  # 14
    date_label: str  # Wed, April 14
    time_label: str  # 3:30 pm to 6:00 pm
    roles: tuple[RolePlaces, ...]
    needed: int
    filled: int
    open_places: int
    covered: bool
    status: ShiftStatus
    status_label: str  # "1 open", "Covered", "Closed", "Cancelled"
    series_id: int | None
    needs_closing: bool  # The shift has ended but hours are not recorded yet.


@dataclass(frozen=True)
class CoverageWeek:
    """The Coverage board for one week."""

    week_start: date
    week_end: date
    heading: str  # "10 places to fill this week"
    subheading: str  # "April 12 to 18. 28 of 38 places are covered."
    shifts: tuple[ShiftCard, ...]
    places_needed: int
    places_filled: int
    places_open: int
    urgent_shift_id: int | None  # The shift with the most open places.
    previous_week: date
    next_week: date
    is_current_week: bool
    empty_text: str


@dataclass(frozen=True)
class RosterEntry:
    """One booked person on a shift."""

    booking_id: int
    volunteer_id: int
    name: str
    role_id: int
    role_name: str
    status: BookingStatus
    status_label: str
    minutes: int | None


@dataclass(frozen=True)
class ShiftDetail:
    """A shift with everyone booked on it."""

    card: ShiftCard
    roster: tuple[RosterEntry, ...]
    can_check_in: bool
    can_close: bool
    roster_text: str  # "8 people are booked." or the empty-state text.


@dataclass(frozen=True)
class FactorView:
    """One line of a score breakdown."""

    label: str
    points: int
    maximum: int
    detail: str


@dataclass(frozen=True)
class MatchView:
    """One person on the Who to ask list."""

    volunteer_id: int
    name: str
    score: int
    factors: tuple[FactorView, ...]
    reasons: tuple[str, ...]
    summary: str
    book_label: str  # "Book Daniel"
    times_known: bool = True  # False: "Free times not recorded." (listed after known-free people)


@dataclass(frozen=True)
class NotFreeView:
    """A qualified person whose recorded free times do not fit this shift.

    The screen can offer "Book anyway": book(volunteer_id, role_id, confirm_warnings=True).
    """

    volunteer_id: int
    name: str
    reason: str  # "Free Tuesday 1:00 to 5:00 pm, not 8:00 to 11:00 am."


@dataclass(frozen=True)
class ExcludedGroup:
    """People left off the list for one reason."""

    code: str
    count: int
    text: str  # "38 have no driver certificate"


@dataclass(frozen=True)
class MatchList:
    """Who to ask for one open place, with the people who were left out counted by reason."""

    shift_id: int
    role: RolePlaces
    title: str  # "Who to ask: Driver"
    subtitle: str  # "Sat, April 17, 8:00 am to 11:00 am. 1 place open."
    matches: tuple[MatchView, ...]
    excluded: tuple[ExcludedGroup, ...]
    excluded_total: int
    excluded_headline: str  # "50 people not shown"
    excluded_text: str  # "38 have no driver certificate, 12 aren't free."
    empty_text: str
    not_free: tuple[NotFreeView, ...] = ()  # the "12 aren't free", by name, for Book anyway


@dataclass(frozen=True)
class FillAssignment:
    """One proposed booking in a Fill this shift draft."""

    role_id: int
    role_name: str
    volunteer_id: int
    name: str
    score: int
    note: str  # For example "Moved from Greeter so Driver could be filled."


@dataclass(frozen=True)
class FillDraft:
    """A plan to fill every open place that can be filled, for the coordinator to approve."""

    shift_id: int
    assignments: tuple[FillAssignment, ...]
    unfilled: tuple[str, ...]  # "Greeter: nobody is eligible."
    moves: tuple[str, ...]  # Plain sentences describing who was moved.
    headline: str  # "2 of 2 open places can be filled."
    open_before: int


@dataclass(frozen=True)
class CheckInEntry:
    """One person on the check-in screen."""

    booking_id: int
    volunteer_id: int
    name: str
    role_name: str
    status: BookingStatus
    checked_in: bool
    late: bool
    label: str  # "Checked in", "Check in", "Checked in late"


@dataclass(frozen=True)
class CheckInRoster:
    """Everything the check-in screen shows."""

    shift_id: int
    title: str
    subtitle: str  # "Tap your name to check in. 5 of 8 are here."
    entries: tuple[CheckInEntry, ...]
    present: int
    total: int
    empty_text: str


@dataclass(frozen=True)
class CloseRow:
    """One person on the close-shift form, with defaults filled in."""

    booking_id: int
    name: str
    role_name: str
    status: BookingStatus
    hours: str  # Default is the shift length, as text such as "3" or "2.5".


@dataclass(frozen=True)
class CloseForm:
    """The close-shift form: everyone booked must become attended, no-show or excused."""

    shift_id: int
    title: str
    shift_hours: str
    rows: tuple[CloseRow, ...]


@dataclass(frozen=True)
class CloseInput:
    """What the coordinator chose for one person.

    hours is typed text; reason explains extra " "time.
    """

    booking_id: int
    status: BookingStatus
    hours: str = ""
    reason: str = ""


@dataclass(frozen=True)
class FeasibilityLine:
    """One sentence in the 'Before you create it' panel."""

    text: str
    emphasis: bool = False
    people_ids: tuple[int, ...] = ()
    action_label: str = ""  # "See who needs a check"


@dataclass(frozen=True)
class Feasibility:
    """The warning (or reassurance) shown beside an unsaved shift."""

    level: str  # "none" (not enough typed yet), "good" or "warn"
    lines: tuple[FeasibilityLine, ...]


@dataclass(frozen=True)
class SeriesPreview:
    """What a repeating shift would create."""

    count: int
    dates: tuple[date, ...]
    repeats_text: str  # "Every Wednesday until June 9"
    creates_text: str  # "Creates 8 shifts, April 21 to June 9."
