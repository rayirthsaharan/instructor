"""Lining up a report's rows with the earlier period's rows for "compare with".

Most groups (a program, a person, a skill) match by name. Months cannot: March 2027 and the
three months before January are different months, so a match by name would always find nothing.
Months are matched by position instead (first month with first month), or, for "same period
last year", by the same calendar month a year earlier.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from turnout.domain.report_math import (
    CompareWith,
    Fact,
    GroupBy,
    GroupFigures,
    PlaceFact,
    figures_for,
    group_rows,
    month_label,
)

MAX_MONTH_ROWS = 60  # a safety limit; a five-year report is still readable


def month_keys(start: date, end: date) -> list[str]:
    """Every month from the one holding start to the one holding end, as sortable keys."""
    keys: list[str] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month) and len(keys) < MAX_MONTH_ROWS:
        keys.append(f"{year}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return keys


def rows_for(
    facts: Sequence[Fact],
    places: Sequence[PlaceFact],
    group_by: GroupBy,
    hourly_value: float,
    start: date,
    end: date,
) -> list[GroupFigures]:
    """Group rows; for months, every month in the range appears, even with no service."""
    rows = group_rows(facts, places, group_by, hourly_value)
    if group_by is not GroupBy.MONTH:
        return rows
    have = {r.key: r for r in rows}
    empty = figures_for([], None, hourly_value)
    return [have.get(k) or GroupFigures(k, month_label(k), empty) for k in month_keys(start, end)]


def pair_rows(
    compare: CompareWith,
    group_by: GroupBy,
    rows: Sequence[GroupFigures],
    earlier: Sequence[GroupFigures],
) -> dict[str, tuple[GroupFigures, str]]:
    """Map each current row's key to its earlier row and a label for what it was compared with.

    The label is empty except for months, where it names the month ("October 2026").
    """
    if group_by is not GroupBy.MONTH:
        before = {r.key: r for r in earlier}
        return {r.key: (before[r.key], "") for r in rows if r.key in before}
    if compare is CompareWith.LAST_YEAR:
        before = {r.key: r for r in earlier}
        paired = {}
        for r in rows:
            year, month = r.key.split("-")
            found = before.get(f"{int(year) - 1}-{month}")
            if found is not None:
                paired[r.key] = (found, found.label)
        return paired
    return {r.key: (e, e.label) for r, e in zip(rows, earlier, strict=False)}
