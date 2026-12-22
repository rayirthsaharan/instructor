"""Fixes from the screen review: comparisons, labels, sample realism, at-risk text, who to ask."""

from __future__ import annotations

from datetime import date

from tests.helpers import add_person, person_draft
from turnout.domain.report_math import CompareWith, GroupBy, Measure
from turnout.services.app import AppContext
from turnout.services.report_compare import month_keys
from turnout.services.report_views import ReportSpec


def monthly(ctx: AppContext, compare: CompareWith, start: date, end: date) -> object:
    """Hours by month with a comparison."""
    return ctx.reports.run(ReportSpec(Measure.HOURS, GroupBy.MONTH, start, end, compare=compare))


def test_month_keys_cover_every_month_in_the_range() -> None:
    assert month_keys(date(2027, 1, 15), date(2027, 3, 2)) == ["2027-01", "2027-02", "2027-03"]
    assert month_keys(date(2026, 11, 1), date(2027, 2, 28))[-1] == "2027-02"


def test_previous_period_by_month_lines_up_by_position(sample: AppContext) -> None:
    result = monthly(sample, CompareWith.PREVIOUS, date(2027, 1, 1), date(2027, 3, 31))
    assert [r.label for r in result.rows] == ["January 2027", "February 2027", "March 2027"]  # type: ignore[attr-defined]
    # The 90 days before are October 3 to December 31: three months, first against first.
    assert [r.compare_period for r in result.rows] == [  # type: ignore[attr-defined]
        "October 2026",
        "November 2026",
        "December 2026",
    ]
    assert all(r.compare_value for r in result.rows)  # type: ignore[attr-defined]
    earlier = sample.reports.run(
        ReportSpec(Measure.HOURS, GroupBy.MONTH, date(2026, 10, 3), date(2026, 12, 31))
    )
    assert [r.compare_value for r in result.rows] == [r.chart_value for r in earlier.rows]  # type: ignore[attr-defined]
    # The total comparison agrees with the rows.
    assert round(sum(result.compare_values), 2) == earlier.totals.hours  # type: ignore[attr-defined]


def test_last_year_by_month_uses_the_same_calendar_month(sample: AppContext) -> None:
    result = monthly(sample, CompareWith.LAST_YEAR, date(2027, 1, 1), date(2027, 3, 31))
    assert [r.compare_period for r in result.rows] == [  # type: ignore[attr-defined]
        "January 2026",
        "February 2026",
        "March 2026",
    ]


def test_other_groups_still_match_by_name(sample: AppContext) -> None:
    result = sample.reports.run(
        ReportSpec(
            Measure.HOURS,
            GroupBy.PROGRAM,
            date(2027, 1, 1),
            date(2027, 3, 31),
            compare=CompareWith.PREVIOUS,
        )
    )
    assert all(r.compare_value for r in result.rows)
    assert all(r.compare_period == "" for r in result.rows)


def test_report_headlines_are_titles(sample: AppContext) -> None:
    for item in sample.reports.ready_made():
        assert not sample.reports.run(item.spec).headline.endswith(".")


def test_service_shift_labels_say_am_or_pm_once(sample: AppContext) -> None:
    week = sample.shifts.week_coverage()
    assert [c.time_label for c in week.shifts] == [
        "4:00 to 6:00 pm",
        "3:30 to 6:00 pm",
        "5:00 to 7:00 pm",
        "8:00 to 11:00 am",
        "1:00 to 3:00 pm",
    ]


def test_past_shifts_are_mostly_full_and_vary_by_program(sample: AppContext) -> None:
    rates = {}
    for row in sample.programs.overview().rows:
        total = row.past
        assert total > 20
        rates[row.name] = row.short / total
    assert all(0.08 <= rate <= 0.36 for rate in rates.values()), rates
    assert len({round(rate, 1) for rate in rates.values()}) >= 3  # not all the same


def test_at_risk_rows_are_varied_and_read_as_one_sentence(sample: AppContext) -> None:
    rows = sample.recruiting.at_risk()
    assert len(rows) >= 3
    assert len({r.usual_gap_days for r in rows}) >= 3
    assert len({r.last_served for r in rows}) >= 3
    for r in rows:
        assert r.reason == (
            f"Usually serves every {r.usual_gap_days} days. "
            f"Last served {r.last_served_label}, {r.days_quiet} days ago."
        )
        assert not r.last_served_label.startswith("Last served")  # the date only


def test_who_to_ask_gives_one_short_reason_sentence_per_person(sample: AppContext) -> None:
    card = next(
        c for c in sample.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    role = next(r.role_id for r in card.roles if r.name == "Driver")
    matches = sample.matching.who_to_ask(role).matches  # type: ignore[union-attr]
    assert matches[0].summary == "Attended 11 of 12 shifts. Driver certificate valid to Nov 2027."
    for m in matches:
        assert "Has every skill" not in m.summary  # the bars already say it
        assert "points" not in m.summary and "of 35" not in m.summary
    assert matches[2].summary.endswith("No lifting training.")


def test_duplicate_email_names_the_existing_person(empty: AppContext) -> None:
    first = add_person(empty, "Priya Raman", email="priya@example.org")
    refused = empty.people.create(person_draft("Someone Else", email="PRIYA@example.org"))
    assert not refused.ok and refused.issues[0].related_id == first


def test_one_hour_is_not_plural() -> None:
    from turnout.domain.formatting import hours_text

    assert (hours_text(60), hours_text(0), hours_text(90), hours_text(150)) == (
        "1 hour",
        "0 hours",
        "1.5 hours",
        "2.5 hours",
    )
