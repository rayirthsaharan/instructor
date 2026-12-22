"""QA review: screen numbers recomputed independently from raw SQL on the sample database."""

from __future__ import annotations

import sqlite3
import statistics
from collections import defaultdict
from datetime import date

import pytest

from turnout.domain.report_math import GroupBy, Measure
from turnout.services.app import AppContext
from turnout.services.report_views import ReportSpec

TODAY = date(2027, 4, 12)
RATE = 36.14


@pytest.fixture
def raw(sample: AppContext) -> sqlite3.Connection:
    """A second, read-only connection: the checks below never go through the app's own queries."""
    db = sqlite3.connect(f"file:{sample.paths.sample_db}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def closed_rows(db: sqlite3.Connection, start: date, end: date) -> list[sqlite3.Row]:
    return db.execute(
        "SELECT b.volunteer_id vid, b.status st, COALESCE(b.minutes, 0) mins, s.program_id pid"
        " FROM booking b JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
        " WHERE s.status = 'closed' AND substr(s.starts_at, 1, 10) BETWEEN ? AND ?"
        " AND b.status IN ('attended', 'no_show', 'excused')",
        (start.isoformat(), end.isoformat()),
    ).fetchall()


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (date(2027, 1, 1), date(2027, 3, 31)),
        (date(2026, 4, 1), date(2027, 4, 12)),
        (date(2026, 12, 1), date(2026, 12, 31)),
    ],
)
def test_report_totals_and_rows_match_raw_sql(
    sample: AppContext, raw: sqlite3.Connection, start: date, end: date
) -> None:
    rows = closed_rows(raw, start, end)
    attended = [r for r in rows if r["st"] == "attended"]
    missed = [r for r in rows if r["st"] == "no_show"]
    hours = sum(r["mins"] for r in attended) / 60
    result = sample.reports.run(ReportSpec(Measure.HOURS, GroupBy.PROGRAM, start, end))
    totals = result.totals
    assert totals.hours == pytest.approx(hours)
    assert totals.people == len({r["vid"] for r in attended})
    assert totals.attendance_rate == pytest.approx(len(attended) / (len(attended) + len(missed)))
    assert totals.value == pytest.approx(round(hours * RATE, 2), abs=0.01)
    names = {r["id"]: r["name"] for r in raw.execute("SELECT id, name FROM program")}
    for row in result.rows:
        pid = next(k for k, v in names.items() if v == row.label)
        mine = [r for r in attended if r["pid"] == pid]
        assert float(row.cells[2]) == pytest.approx(sum(r["mins"] for r in mine) / 60)
        assert int(row.cells[0]) == len({r["vid"] for r in mine})


def test_people_hours_and_reliability_match_raw_sql(
    sample: AppContext, raw: sqlite3.Connection
) -> None:
    rows = raw.execute(
        "SELECT b.volunteer_id vid, b.status st, COALESCE(b.minutes, 0) mins FROM booking b"
        " JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id WHERE s.status = 'closed'"
    ).fetchall()
    hours: defaultdict[int, float] = defaultdict(float)
    attended: defaultdict[int, int] = defaultdict(int)
    missed: defaultdict[int, int] = defaultdict(int)
    for r in rows:
        if r["st"] == "attended":
            hours[r["vid"]] += r["mins"] / 60
            attended[r["vid"]] += 1
        elif r["st"] == "no_show":
            missed[r["vid"]] += 1
    for person in raw.execute("SELECT id FROM volunteer"):
        detail = sample.people.detail(person["id"])
        assert detail is not None
        assert detail.hours == pytest.approx(hours[person["id"]])
        if attended[person["id"]] + missed[person["id"]]:
            want = f"Attended {attended[person['id']]} of {attended[person['id']] + missed[person['id']]} shifts"
            assert detail.reliability_label.startswith(want)


def test_at_risk_list_matches_an_independent_calculation(
    sample: AppContext, raw: sqlite3.Connection
) -> None:
    days: defaultdict[int, list[date]] = defaultdict(list)
    for r in raw.execute(
        "SELECT b.volunteer_id vid, substr(s.starts_at, 1, 10) day FROM booking b JOIN shift_role r ON r.id = b.role_id"
        " JOIN shift s ON s.id = r.shift_id WHERE s.status = 'closed' AND b.status = 'attended'"
    ):
        days[r["vid"]].append(date.fromisoformat(r["day"]))
    booked = {
        r[0]
        for r in raw.execute(
            "SELECT b.volunteer_id FROM booking b JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
            " WHERE b.status IN ('booked', 'checked_in') AND s.status = 'open' AND s.starts_at >= '2027-04-12'"
        )
    }
    expected = set()
    for vid, served in days.items():
        status = raw.execute("SELECT status FROM volunteer WHERE id = ?", (vid,)).fetchone()[0]
        if status != "active" or len(served) < 4 or vid in booked:
            continue
        ordered = sorted(set(served))
        gaps = [(b - a).days for a, b in zip(ordered, ordered[1:], strict=False)]
        if (TODAY - ordered[-1]).days > max(21, 2 * statistics.median(gaps)):
            expected.add(vid)
    assert {r.volunteer_id for r in sample.recruiting.at_risk()} == expected
    assert len(expected) >= 2
