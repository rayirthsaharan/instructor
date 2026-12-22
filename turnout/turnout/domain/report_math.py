"""Report arithmetic: group attendance facts, total them without double counting, compare periods.

Hours come only from attended minutes. Distinct people in a total are counted once, even when
they appear in several groups.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from turnout.domain.constants import AGE_BANDS
from turnout.domain.formatting import MONTHS
from turnout.domain.models import BookingStatus, age_on


class Measure(StrEnum):
    """What a report counts."""

    HOURS = "hours"
    PEOPLE = "people"
    ATTENDANCE = "attendance"
    PLACES = "places"
    VALUE = "value"


class GroupBy(StrEnum):
    """How a report splits its numbers."""

    PROGRAM = "program"
    MONTH = "month"
    VOLUNTEER = "volunteer"
    SKILL = "skill"
    AGE_BAND = "age_band"


class CompareWith(StrEnum):
    """What a report sets its numbers against."""

    NOTHING = "nothing"
    PREVIOUS = "previous"
    LAST_YEAR = "last_year"


@dataclass(frozen=True)
class Fact:
    """One booking on a closed shift, with the person and program details reports group by."""

    volunteer_id: int
    volunteer_name: str
    birth_date: date
    skills: tuple[str, ...]
    program_id: int
    program_name: str
    shift_id: int
    day: date
    status: BookingStatus
    minutes: int


@dataclass(frozen=True)
class PlaceFact:
    """Places a closed shift needed and how many were taken, for fill rates."""

    program_id: int
    program_name: str
    shift_id: int
    day: date
    needed: int
    filled: int


@dataclass(frozen=True)
class Figures:
    """All five measures for one group or for the whole report."""

    hours: float
    people: int
    shifts: int
    attended: int
    missed: int
    places_filled: int
    places_needed: int | None
    value: float

    @property
    def attendance_rate(self) -> float | None:
        """Attended shifts out of attended plus no-shows; excused absences do not count."""
        total = self.attended + self.missed
        return self.attended / total if total else None

    @property
    def fill_rate(self) -> float | None:
        """Places filled out of places needed, when needed is known."""
        if not self.places_needed:
            return None
        return min(1.0, self.places_filled / self.places_needed)

    def pick(self, measure: Measure) -> float:
        """The number a chart shows for the chosen measure."""
        if measure is Measure.HOURS:
            return self.hours
        if measure is Measure.PEOPLE:
            return float(self.people)
        if measure is Measure.ATTENDANCE:
            return (self.attendance_rate or 0.0) * 100
        if measure is Measure.PLACES:
            return float(self.places_filled)
        return self.value


@dataclass(frozen=True)
class GroupFigures:
    """One row of a report."""

    key: str
    label: str
    figures: Figures


def month_key(day: date) -> str:
    """Sortable month key such as 2027-03."""
    return f"{day.year}-{day.month:02d}"


def month_label(key: str) -> str:
    """Show 2027-03 as March 2027."""
    year, month = key.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def age_band(birth: date, day: date) -> str:
    """Name of the age band the person was in on the given day."""
    age = age_on(birth, day)
    for label, low, high in AGE_BANDS:
        if low <= age <= high:
            return label
    return AGE_BANDS[-1][0]


def figures_for(
    facts: Iterable[Fact], places: Iterable[PlaceFact] | None, hourly_value: float
) -> Figures:
    """Add up one group. Distinct people and shifts are counted once."""
    people: set[int] = set()
    shifts: set[int] = set()
    minutes = attended = missed = taken = 0
    for fact in facts:
        if fact.status is BookingStatus.ATTENDED:
            people.add(fact.volunteer_id)
            minutes += fact.minutes
            attended += 1
        elif fact.status is BookingStatus.NO_SHOW:
            missed += 1
        if fact.status is not BookingStatus.CANCELLED:
            taken += 1
            shifts.add(fact.shift_id)
    needed: int | None = None
    if places is not None:
        place_list = list(places)
        needed = sum(p.needed for p in place_list)
        taken = sum(p.filled for p in place_list)
        shifts |= {p.shift_id for p in place_list}
    hours = minutes / 60
    return Figures(
        hours, len(people), len(shifts), attended, missed, taken, needed, hours * hourly_value
    )


def _key_label(group_by: GroupBy, fact: Fact) -> list[tuple[str, str]]:
    """The group (or groups, for skills) a fact belongs to."""
    if group_by is GroupBy.PROGRAM:
        return [(str(fact.program_id), fact.program_name)]
    if group_by is GroupBy.MONTH:
        key = month_key(fact.day)
        return [(key, month_label(key))]
    if group_by is GroupBy.VOLUNTEER:
        return [(str(fact.volunteer_id), fact.volunteer_name)]
    if group_by is GroupBy.SKILL:
        return [(s.lower(), s) for s in fact.skills] or [("none", "No skill listed")]
    band = age_band(fact.birth_date, fact.day)
    return [(band, band)]


def _place_key(group_by: GroupBy, place: PlaceFact) -> tuple[str, str] | None:
    """Group of a place fact; only program and month groups know how many places were needed."""
    if group_by is GroupBy.PROGRAM:
        return str(place.program_id), place.program_name
    if group_by is GroupBy.MONTH:
        key = month_key(place.day)
        return key, month_label(key)
    return None


def group_rows(
    facts: Sequence[Fact], places: Sequence[PlaceFact], group_by: GroupBy, hourly_value: float
) -> list[GroupFigures]:
    """Split facts into groups and compute each group's figures, sorted for display."""
    buckets: dict[str, list[Fact]] = defaultdict(list)
    labels: dict[str, str] = {}
    for fact in facts:
        for key, label in _key_label(group_by, fact):
            buckets[key].append(fact)
            labels[key] = label
    place_buckets: dict[str, list[PlaceFact]] = defaultdict(list)
    for place in places:
        found = _place_key(group_by, place)
        if found:
            place_buckets[found[0]].append(place)
            labels.setdefault(found[0], found[1])
            buckets.setdefault(found[0], [])
    has_places = group_by in (GroupBy.PROGRAM, GroupBy.MONTH)
    rows = [
        GroupFigures(
            key,
            labels[key],
            figures_for(buckets[key], place_buckets[key] if has_places else None, hourly_value),
        )
        for key in buckets
    ]
    sort_key: Callable[[GroupFigures], object] = (
        (lambda r: r.key) if group_by is GroupBy.MONTH else (lambda r: (-r.figures.hours, r.label))
    )
    return sorted(rows, key=sort_key)  # type: ignore[arg-type]


def percent_change(now: float, before: float) -> float | None:
    """Relative change from before to now; None when there is nothing to compare with."""
    if before == 0:
        return None
    return (now - before) / before
