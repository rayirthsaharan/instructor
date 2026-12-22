"""Pass 2 of matching: score each eligible person out of 100 and say why.

Score = skills + reliability + interests + rest + area, each worked out as a share of its weight.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import date

from turnout.domain.constants import (
    DEFAULT_WEIGHTS,
    NEIGHBOR_AREA_SHARE,
    RELIABILITY_PRIOR_ATTENDED,
    RELIABILITY_PRIOR_TOTAL,
    REST_CAP_DAYS,
    WEIGHT_TOTAL,
)
from turnout.domain.eligibility import Exclusion, first_exclusion, times_unknown
from turnout.domain.formatting import (
    format_clock_range,
    format_short_month_year,
    format_time_range,
    join_words,
    plural,
)
from turnout.domain.models import Shift, ShiftRole, Volunteer, VolunteerStats


@dataclass(frozen=True)
class Weights:
    """Points each factor can earn. They must total 100."""

    skills: int = DEFAULT_WEIGHTS["skills"]
    reliability: int = DEFAULT_WEIGHTS["reliability"]
    interests: int = DEFAULT_WEIGHTS["interests"]
    rest: int = DEFAULT_WEIGHTS["rest"]
    area: int = DEFAULT_WEIGHTS["area"]

    @property
    def total(self) -> int:
        """Sum of all five weights."""
        return self.skills + self.reliability + self.interests + self.rest + self.area

    @property
    def is_valid(self) -> bool:
        """True when no weight is negative and the total is exactly 100."""
        values = (self.skills, self.reliability, self.interests, self.rest, self.area)
        return min(values) >= 0 and self.total == WEIGHT_TOTAL


@dataclass(frozen=True)
class RoleContext:
    """Everything about a place on a shift that the score looks at."""

    shift: Shift
    role: ShiftRole
    program_area: str
    program_causes: frozenset[str]
    today: date


@dataclass(frozen=True)
class FactorPoints:
    """Points earned for one factor, with the plain-words detail behind them."""

    name: str
    label: str
    points: float
    maximum: int
    detail: str

    @property
    def shown(self) -> int:
        """Points rounded for display."""
        return round_half_up(self.points)


@dataclass(frozen=True)
class Match:
    """One ranked person with the working shown."""

    volunteer_id: int
    name: str
    score: int
    exact_score: float
    factors: tuple[FactorPoints, ...]
    reasons: tuple[str, ...]
    summary: str
    attended: int
    no_shows: int
    times_known: bool = True  # False when no free times are recorded (listed after the rest)


@dataclass(frozen=True)
class NotFree:
    """A qualified person whose recorded free times do not fit the shift."""

    volunteer_id: int
    name: str
    reason: str  # "Free Saturday 1:00 to 5:00 pm, not 8:00 to 11:00 am."


@dataclass(frozen=True)
class MatchResult:
    """Ranked people plus a count of everyone who could not be asked, by reason."""

    matches: tuple[Match, ...]
    excluded: tuple[tuple[Exclusion, int], ...]
    not_free: tuple[NotFree, ...] = ()

    @property
    def excluded_total(self) -> int:
        """How many people were removed in pass 1."""
        return sum(count for _, count in self.excluded)


def round_half_up(value: float) -> int:
    """Round .5 upward (Python's round() goes to the even number, which surprises people)."""
    return math.floor(value + 0.5)


def reliability(attended: int, missed: int) -> float:
    """Return the share of shifts a volunteer is likely to attend.

    Four attended shifts out of five are added to every record so that
    one missed first shift does not mark a new volunteer as unreliable.
    """
    return (attended + RELIABILITY_PRIOR_ATTENDED) / (attended + missed + RELIABILITY_PRIOR_TOTAL)


def share_of(wanted: Collection[str], have: Collection[str]) -> float:
    """Share of wanted items that the person has; nothing wanted counts as a full share."""
    if not wanted:
        return 1.0
    return len(set(wanted) & set(have)) / len(set(wanted))


def rest_days(last_served: date | None, today: date) -> int:
    """Days since their last attended shift, capped at 28; never served counts as the cap."""
    if last_served is None:
        return REST_CAP_DAYS
    return max(0, min((today - last_served).days, REST_CAP_DAYS))


def area_share(volunteer_area: str, program_area: str, neighbors: set[frozenset[str]]) -> float:
    """1 for the same area, 0.5 for a neighboring area, otherwise 0."""
    mine, theirs = volunteer_area.strip().lower(), program_area.strip().lower()
    if not mine or not theirs:
        return 0.0
    if mine == theirs:
        return 1.0
    return NEIGHBOR_AREA_SHARE if frozenset((mine, theirs)) in neighbors else 0.0


def score_person(
    volunteer: Volunteer,
    stats: VolunteerStats,
    ctx: RoleContext,
    weights: Weights,
    neighbors: set[frozenset[str]],
) -> Match:
    """Score one eligible person and build the reasons the coordinator reads."""
    wanted = ctx.role.required_skills | ctx.role.preferred_skills
    skill_part = share_of(wanted, volunteer.skills)
    rel = reliability(stats.attended, stats.no_shows)
    interest_part = share_of(ctx.program_causes, volunteer.interests)
    days = rest_days(stats.last_served, ctx.today)
    area_part = area_share(volunteer.area, ctx.program_area, neighbors)
    have = len(wanted & volunteer.skills)
    factors = (
        FactorPoints(
            "skills",
            "Skills",
            weights.skills * skill_part,
            weights.skills,
            f"Has {have} of {plural(len(wanted), 'skill')} asked for"
            if wanted
            else "No skills asked for",
        ),
        FactorPoints(
            "reliability",
            "Reliability",
            weights.reliability * rel,
            weights.reliability,
            _history(stats),
        ),
        FactorPoints(
            "interests",
            "Interests",
            weights.interests * interest_part,
            weights.interests,
            "Shares the program's causes"
            if interest_part == 1
            else f"Shares {round_half_up(interest_part * 100)}% of its causes",
        ),
        FactorPoints(
            "rest",
            "Rest",
            weights.rest * days / REST_CAP_DAYS,
            weights.rest,
            "No shifts yet"
            if stats.last_served is None
            else f"Last served {plural(days, 'day')} ago",
        ),
        FactorPoints(
            "area",
            "Area",
            weights.area * area_part,
            weights.area,
            "Same area"
            if area_part == 1
            else "Neighboring area"
            if area_part
            else "Different area",
        ),
    )
    exact = sum(f.points for f in factors)
    return Match(
        volunteer_id=volunteer.id,
        name=volunteer.name,
        score=round_half_up(exact),
        exact_score=exact,
        factors=factors,
        reasons=tuple(f.detail for f in factors),
        summary=_summary(volunteer, stats, ctx),
        attended=stats.attended,
        no_shows=stats.no_shows,
        times_known=not times_unknown(volunteer),
    )


def _history(stats: VolunteerStats) -> str:
    """Attendance in words: 'Attended 11 of 12 shifts' or 'New, no shifts yet'."""
    total = stats.attended + stats.no_shows
    if total == 0:
        return "New, no shifts yet"
    return f"Attended {stats.attended} of {plural(total, 'shift')}"


def _summary(volunteer: Volunteer, stats: VolunteerStats, ctx: RoleContext) -> str:
    """One short line of reasons for the Who to ask list.

    It says what the score bars do not: attendance history, the certificate and its end date,
    and any preferred skill the person lacks. It never repeats the five bars.
    """
    parts = [_history(stats) + "."]
    role = ctx.role
    if role.certificate_type:
        valid = [
            c
            for c in volunteer.certificates
            if c.type == role.certificate_type and c.valid_on(ctx.shift.starts_at.date())
        ]
        if valid:
            parts.append(
                f"{role.certificate_type} valid to {format_short_month_year(valid[0].expires_on)}."
            )
    missing = sorted(role.preferred_skills - volunteer.skills)
    if missing:
        parts.append(f"No {join_words([m.lower() for m in missing])}.")
    if times_unknown(volunteer):
        parts.append("Free times not recorded.")
    return " ".join(parts)


def rank_people(
    people: Iterable[Volunteer],
    stats: Mapping[int, VolunteerStats],
    busy_ids: set[int],
    skip_ids: set[int],
    ctx: RoleContext,
    weights: Weights,
    neighbors: set[frozenset[str]],
) -> MatchResult:
    """Pass 1 then pass 2: drop people who cannot do it (counting why), score and sort the rest.

    Ties are broken by name so the same data always gives the same order.
    """
    matches: list[Match] = []
    not_free: list[NotFree] = []
    removed: Counter[Exclusion] = Counter()
    for person in people:
        if person.id in skip_ids:
            continue
        reason = first_exclusion(person, ctx.role, ctx.shift, person.id in busy_ids)
        if reason:
            removed[reason] += 1
            if reason is Exclusion.NOT_FREE and person.id not in busy_ids:
                not_free.append(NotFree(person.id, person.name, _free_reason(person, ctx)))
            continue
        matches.append(
            score_person(person, stats.get(person.id, VolunteerStats()), ctx, weights, neighbors)
        )
    matches.sort(key=lambda m: (not m.times_known, -m.exact_score, m.name, m.volunteer_id))
    not_free.sort(key=lambda n: (n.name, n.volunteer_id))
    excluded = tuple((r, removed[r]) for r in Exclusion if removed[r])
    return MatchResult(tuple(matches), excluded, tuple(not_free))


def _free_reason(person: Volunteer, ctx: RoleContext) -> str:
    """Why a qualified person is not free: what they said, against what the shift needs."""
    wanted = ctx.shift.starts_at
    same_day = [w for w in person.availability if w.weekday == wanted.weekday()]
    day = wanted.strftime("%A")
    if not same_day:
        return f"Not free on {day}s."
    spans = join_words([format_clock_range(w.start, w.end) for w in same_day])
    return f"Free {day} {spans}, not {format_time_range(wanted, ctx.shift.ends_at)}."
