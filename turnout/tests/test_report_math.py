"""Report arithmetic, checked against independent hand calculations."""

from __future__ import annotations

from datetime import date

import pytest

from turnout.domain.metrics import at_risk_threshold, expiring, is_at_risk, median_gap_days
from turnout.domain.models import BookingStatus, Certificate
from turnout.domain.report_math import (
    Fact,
    GroupBy,
    PlaceFact,
    age_band,
    figures_for,
    group_rows,
    month_label,
    percent_change,
)

A, N, E = BookingStatus.ATTENDED, BookingStatus.NO_SHOW, BookingStatus.EXCUSED


def fact(
    vid: int,
    program: int,
    shift: int,
    day: date,
    status: BookingStatus,
    minutes: int,
    skills: tuple[str, ...] = (),
) -> Fact:
    """One fact with simple defaults."""
    return Fact(
        vid,
        f"Person {vid}",
        date(2000, 1, 1),
        skills,
        program,
        f"Program {program}",
        shift,
        day,
        status,
        minutes,
    )


FACTS = [
    fact(1, 1, 10, date(2027, 1, 5), A, 120, ("Spanish",)),
    fact(2, 1, 10, date(2027, 1, 5), A, 90),
    fact(3, 1, 10, date(2027, 1, 5), N, 0),
    fact(1, 2, 11, date(2027, 2, 6), A, 150, ("Spanish",)),  # person 1 serves in two programs
    fact(2, 2, 11, date(2027, 2, 6), E, 0),
]


def test_totals_count_each_person_once() -> None:
    total = figures_for(FACTS, None, 36.14)
    assert total.people == 2  # persons 1 and 2 attended; person 1 serves in two programs
    assert total.hours == (120 + 90 + 150) / 60
    assert total.shifts == 2
    assert (total.attended, total.missed) == (3, 1)
    assert total.attendance_rate == 3 / 4  # the excused absence is left out
    assert total.value == pytest.approx(6.0 * 36.14)


def test_group_rows_and_row_sums() -> None:
    rows = group_rows(FACTS, [], GroupBy.PROGRAM, 36.14)
    by = {r.label: r.figures for r in rows}
    assert by["Program 1"].hours == 3.5 and by["Program 2"].hours == 2.5
    assert sum(r.figures.hours for r in rows) == figures_for(FACTS, None, 36.14).hours
    assert sum(r.figures.people for r in rows) == 3  # person 1 appears in both groups
    assert figures_for(FACTS, None, 36.14).people == 2  # but is counted once in the total


def test_month_and_skill_and_age_groups() -> None:
    months = group_rows(FACTS, [], GroupBy.MONTH, 1.0)
    assert [r.label for r in months] == ["January 2027", "February 2027"]
    skills = {r.label: r.figures.hours for r in group_rows(FACTS, [], GroupBy.SKILL, 1.0)}
    assert skills["Spanish"] == 4.5 and skills["No skill listed"] == 1.5
    assert age_band(date(2010, 8, 20), date(2027, 4, 12)) == "Under 18"
    assert age_band(date(1991, 6, 3), date(2027, 4, 12)) == "25 to 49"
    assert age_band(date(1950, 1, 1), date(2027, 4, 12)) == "50 and over"
    bands = group_rows(FACTS, [], GroupBy.AGE_BAND, 1.0)
    assert [r.label for r in bands] == ["25 to 49"]  # born 2000: 27 years old on those days


def test_places_filled_and_needed_for_programs() -> None:
    places = [
        PlaceFact(1, "Program 1", 10, date(2027, 1, 5), 4, 3),
        PlaceFact(2, "Program 2", 11, date(2027, 2, 6), 4, 2),
    ]
    rows = {r.label: r.figures for r in group_rows(FACTS, places, GroupBy.PROGRAM, 1.0)}
    assert rows["Program 1"].fill_rate == 0.75 and rows["Program 2"].places_needed == 4
    assert rows["Program 2"].fill_rate == 0.5
    assert figures_for(FACTS, places, 1.0).fill_rate == 5 / 8


def test_percent_change_and_labels() -> None:
    assert percent_change(110, 100) == pytest.approx(0.1)
    assert percent_change(5, 0) is None
    assert month_label("2027-03") == "March 2027"


def test_median_gap_and_at_risk() -> None:
    weekly = [date(2027, 1, 7) + __import__("datetime").timedelta(days=7 * k) for k in range(6)]
    assert median_gap_days(weekly) == 7
    assert at_risk_threshold(weekly) == 21  # twice 7 is 14, but the floor is 21 days
    assert at_risk_threshold(weekly[:3]) is None  # fewer than four shifts
    last = max(weekly)
    assert not is_at_risk(weekly, last + __import__("datetime").timedelta(days=21), False)
    assert is_at_risk(weekly, last + __import__("datetime").timedelta(days=22), False)
    assert not is_at_risk(
        weekly, last + __import__("datetime").timedelta(days=60), True
    )  # has a booking


def test_threshold_uses_their_own_gap() -> None:
    monthly = [date(2026, 1, 5), date(2026, 2, 5), date(2026, 3, 8), date(2026, 4, 8)]
    assert at_risk_threshold(monthly) == 2 * 31  # median gap 31 days


def test_expiring_window() -> None:
    today = date(2027, 4, 12)
    certs = [
        Certificate("A", date(2025, 1, 1), date(2027, 4, 12)),
        Certificate("B", date(2025, 1, 1), date(2027, 5, 12)),
        Certificate("C", date(2025, 1, 1), date(2027, 5, 13)),
        Certificate("D", date(2025, 1, 1), date(2027, 4, 11)),
    ]
    assert [c.type for c in expiring(certs, today, 30)] == ["A", "B"]
