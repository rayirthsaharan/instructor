"""Quick date ranges for the report builder, worked out from the app's clock."""

from __future__ import annotations

from datetime import date, timedelta

QUICK_RANGES: tuple[tuple[str, str], ...] = (
    ("last_quarter", "Last quarter"),
    ("this_month", "This month so far"),
    ("last_month", "Last month"),
    ("this_year", "This year so far"),
    ("last_12", "Last 12 months"),
    ("custom", "Choose dates"),
)


def _years_ago(day: date, years: int) -> date:
    """The same day some years earlier (February 29 becomes February 28)."""
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def range_for(key: str, today: date, last_quarter: tuple[date, date]) -> tuple[date, date]:
    """Start and end dates for a quick range key. ``custom`` gives the last quarter."""
    if key == "this_month":
        return today.replace(day=1), today
    if key == "last_month":
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    if key == "this_year":
        return date(today.year, 1, 1), today
    if key == "last_12":
        return _years_ago(today, 1) + timedelta(days=1), today
    return last_quarter
