"""The sample organization's year of shifts: templates, who attended, and who is booked ahead."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from turnout.demo.roster import (
    DRIVER,
    EDUCATION,
    ENVIRONMENT,
    HUNGER,
    LIFTING,
    MATH,
    SENIORS,
    SPANISH,
    VAN,
)
from turnout.domain.constants import SAMPLE_NOW
from turnout.domain.shift_rules import ParsedRole, ParsedShift

FIRST_DAY = date(2026, 4, 13)  # A Monday: the sample keeps 12 months of history.
LAST_DAY = date(2027, 5, 23)  # Six weeks ahead of the sample day.
SENIOR_ANCHOR = date(2027, 4, 9)  # Senior visits happen every second Friday from here.


@dataclass(frozen=True)
class Template:
    """A repeating shift: when it happens, where, and which places it needs."""

    key: str
    program: str
    title: str
    place: str
    weekday: int
    start: time
    end: time
    roles: tuple[ParsedRole, ...]
    happens: Callable[[date], bool]
    fill: (
        float  # Share of past shifts that were completely full; the rest were a place or two short.
    )
    attend: float  # Share of those who came.


def _role(
    name: str,
    needed: int,
    min_age: int = 0,
    cert: str = "",
    required: tuple[str, ...] = (),
    preferred: tuple[str, ...] = (),
) -> ParsedRole:
    """Shorthand for a role."""
    return ParsedRole(name, needed, min_age, cert, frozenset(required), frozenset(preferred))


def _park_saturday(day: date) -> bool:
    """The first and third Saturday of each month."""
    return (day.day - 1) // 7 in (0, 2)


TEMPLATES: tuple[Template, ...] = (
    Template("restock", "Food pantry", "Shelf restock", "Riverbend Pantry", 0, time(16), time(18),
             (_role("Stocker", 4),), lambda d: True, 0.78, 0.91),
    Template("homework", "Tutoring", "Homework help", "Eastside Library", 2, time(15, 30), time(18),
             (_role("Tutor", 4, 0, "", (MATH,)),), lambda d: True, 0.90, 0.90),
    Template("sorting", "Food pantry", "Food sorting", "Riverbend Pantry", 3, time(17), time(19),
             (_role("Packer", 8),), lambda d: True, 0.82, 0.88),
    Template("distribution", "Food pantry", "Saturday distribution", "Riverbend Pantry", 5,
             time(8), time(11),
             (_role("Driver", 2, 18, DRIVER, (), (LIFTING, VAN)), _role("Packer", 6),
              _role("Greeter", 2, 0, "", (SPANISH,))), lambda d: True, 0.68, 0.91),
    Template("park", "Park care", "Park cleanup", "Mill Creek Park", 5, time(13), time(15),
             (_role("Crew", 12),), _park_saturday, 0.64, 0.81),
    Template("seniors", "Senior visits", "Companion visits", "Maple Court", 4, time(10), time(12),
             (_role("Visitor", 6, 16),),
             lambda d: (d - SENIOR_ANCHOR).days % 14 == 0, 0.86, 0.96),
)  # fmt: skip

PROGRAMS = {
    "Food pantry": ("Riverbend", (HUNGER,)),
    "Tutoring": ("Eastside", (EDUCATION,)),
    "Park care": ("Mill Creek", (ENVIRONMENT,)),
    "Senior visits": ("Northgate", (SENIORS,)),
    "Winter coat drive": ("Riverbend", (HUNGER,)),
}
NEIGHBORS = (("Riverbend", "Eastside"), ("Riverbend", "Mill Creek"), ("Eastside", "Northgate"),
             ("Harbor", "Mill Creek"))  # fmt: skip


@dataclass(frozen=True)
class Occurrence:
    """One dated shift made from a template."""

    template: Template
    day: date

    @property
    def starts(self) -> datetime:
        """Start moment."""
        return datetime.combine(self.day, self.template.start)

    @property
    def ends(self) -> datetime:
        """End moment."""
        return datetime.combine(self.day, self.template.end)

    @property
    def is_past(self) -> bool:
        """True when the shift ended before the sample moment."""
        return self.ends <= SAMPLE_NOW

    def parsed(self, program_id: int) -> ParsedShift:
        """The shift as storage wants it."""
        t = self.template
        return ParsedShift(program_id, t.title, t.place, self.starts, self.ends, t.roles, None)

    @property
    def minutes(self) -> int:
        """Length in minutes."""
        return int((self.ends - self.starts).total_seconds() // 60)


def occurrences() -> list[Occurrence]:
    """Every shift of the sample year, earliest first."""
    found = []
    day = FIRST_DAY
    while day <= LAST_DAY:
        for t in TEMPLATES:
            if t.weekday == day.weekday() and t.happens(day):
                found.append(Occurrence(t, day))
        day += timedelta(days=1)
    return sorted(found, key=lambda o: (o.starts, o.template.key))


def pick(rnd: random.Random, pool: list[int], count: int, weights: dict[int, float]) -> list[int]:
    """Choose people at random, favoring the more active ones (weighted sampling without repeats)."""
    keyed = sorted(pool, key=lambda p: -(rnd.random() ** (1 / weights.get(p, 1.0))))
    return keyed[: max(0, count)]
