"""A big organization stays fast: 500 volunteers and 2,000 shifts."""

from __future__ import annotations

import random
import time
from collections.abc import Callable, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from turnout.domain.constants import SAMPLE_NOW
from turnout.domain.models import BookingStatus, ShiftStatus, VolunteerStatus
from turnout.domain.report_math import GroupBy, Measure
from turnout.domain.shift_rules import ParsedRole, ParsedShift
from turnout.domain.validation import (
    AvailabilityDraft,
    VolunteerContext,
    VolunteerDraft,
    validate_volunteer,
)
from turnout.services.app import AppContext
from turnout.services.clock import PinnedClock
from turnout.services.people_views import PeopleFilter
from turnout.services.report_views import ReportSpec


@pytest.fixture(scope="module")
def big(tmp_path_factory: pytest.TempPathFactory) -> Iterator[AppContext]:
    """500 volunteers, 2,000 shifts over a year, about 8,000 bookings."""
    ctx = AppContext.open_file(tmp_path_factory.mktemp("big") / "big.db", PinnedClock(SAMPLE_NOW))
    rnd = random.Random(1)
    env = ctx.env
    with env.db.transaction(), env.log.quiet():
        pid = env.programs.insert("Food pantry", "Riverbend", frozenset({"Hunger relief"}))
        vids = []
        for i in range(500):
            draft = VolunteerDraft(
                name=f"Volunteer {i:03d}", email=f"v{i}@example.org", birth_date="1990-05-05",
                area="Riverbend", skills=("Lifting",) if i % 3 == 0 else (),
                availability=(AvailabilityDraft(rnd.randint(0, 6), "8:00 am", "6:00 pm"),),
            )  # fmt: skip
            parsed, _ = validate_volunteer(draft, VolunteerContext(SAMPLE_NOW.date(), 14, {}))
            assert parsed is not None
            vids.append(env.people.insert(parsed, VolunteerStatus.ACTIVE, None, date(2026, 1, 1)))
        for n in range(2000):
            day = datetime(2026, 4, 13) + timedelta(days=n % 400, hours=8 + n % 8)
            past = day < SAMPLE_NOW
            shift = ParsedShift(pid, f"Shift {n}", "Pantry", day, day + timedelta(hours=2),
                                (ParsedRole("Helper", 6, 0, "", frozenset(), frozenset()),), None)  # fmt: skip
            sid = env.shifts.insert(shift, day, day + timedelta(hours=2), None)
            role = env.shifts.role_ids(sid)["Helper"]
            for vid in rnd.sample(vids, 4):
                if past:
                    status = BookingStatus.ATTENDED if rnd.random() < 0.9 else BookingStatus.NO_SHOW
                    env.bookings.insert_final(
                        role,
                        vid,
                        status,
                        day if status is BookingStatus.ATTENDED else None,
                        120 if status is BookingStatus.ATTENDED else 0,
                        "",
                    )
                else:
                    env.bookings.insert_final(role, vid, BookingStatus.BOOKED, None, None, "")
            if past:
                env.shifts.set_status(sid, ShiftStatus.CLOSED, "")
    yield ctx
    ctx.close()


def under_a_second(action: Callable[[], object]) -> None:
    """Run it and fail if it takes a second or more."""
    started = time.perf_counter()
    action()
    assert time.perf_counter() - started < 1.0


def test_coverage_is_fast(big: AppContext) -> None:
    under_a_second(lambda: big.shifts.week_coverage(date(2027, 4, 12)))


def test_people_list_is_fast(big: AppContext) -> None:
    under_a_second(lambda: big.people.search(PeopleFilter()))
    under_a_second(lambda: big.people.search(PeopleFilter(text="volunteer 4")))


def test_matching_is_fast(big: AppContext) -> None:
    future = next(c for c in big.shifts.cards_between(SAMPLE_NOW, SAMPLE_NOW + timedelta(days=30)))
    role_id = big.env.shifts.role_ids(future.shift_id)["Helper"]
    under_a_second(lambda: big.matching.who_to_ask(role_id))


def test_report_is_fast(big: AppContext) -> None:
    spec = ReportSpec(Measure.HOURS, GroupBy.VOLUNTEER, date(2026, 4, 1), date(2027, 4, 11))
    under_a_second(lambda: big.reports.run(spec))
    under_a_second(
        lambda: big.reports.run(
            ReportSpec(Measure.HOURS, GroupBy.PROGRAM, date(2026, 4, 1), date(2027, 4, 11))
        )
    )


def test_sample_builds_in_about_three_seconds(tmp_path: Path) -> None:
    started = time.perf_counter()
    ctx = AppContext.open_sample(
        __import__("turnout.services.app", fromlist=["x"]).DataPaths(tmp_path / "s")
    )
    elapsed = time.perf_counter() - started
    ctx.close()
    assert elapsed < 3.0
