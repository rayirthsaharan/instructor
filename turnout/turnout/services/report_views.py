"""Records for reports: what the builder sends in and what comes back."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from turnout.domain.report_math import CompareWith, GroupBy, Measure


@dataclass(frozen=True)
class ReportSpec:
    """The choices on the report builder. An empty program list means all programs."""

    measure: Measure = Measure.HOURS
    group_by: GroupBy = GroupBy.PROGRAM
    start: date = date(2000, 1, 1)
    end: date = date(2000, 12, 31)
    program_ids: tuple[int, ...] = ()
    compare: CompareWith = CompareWith.NOTHING
    title: str = ""
    preset: str = ""  # Key of a ready-made report, which adds its own footnotes.
    volunteer_id: int | None = None  # Limits the report to one person.


@dataclass(frozen=True)
class ReportTotals:
    """Headline numbers; distinct people are counted once."""

    hours: float
    people: int
    shifts: int
    attendance_rate: float | None
    places_filled: int
    value: float
    hours_label: str
    people_label: str
    value_label: str
    attendance_label: str


@dataclass(frozen=True)
class ReportRow:
    """One group's row. cells line up with ReportResult.columns."""

    key: str
    label: str
    cells: tuple[str, ...]
    chart_value: float
    compare_value: float | None
    change_label: str  # "up 12%" or "" when nothing to compare
    compare_period: str = ""  # For month rows: the month compared with, such as "October 2026"


@dataclass(frozen=True)
class ReportResult:
    """Everything a report screen, PDF and CSV need."""

    title: str
    headline: str
    org_name: str
    date_label: str  # "January to March 2027"
    generated_label: str
    totals: ReportTotals
    columns: tuple[str, ...]
    rows: tuple[ReportRow, ...]
    chart_title: str
    chart_unit: str
    chart_labels: tuple[str, ...]
    chart_values: tuple[float, ...]
    compare_label: str  # "Previous period (Oct 1 to Dec 31, 2026)" or ""
    compare_values: tuple[float, ...]
    compare_totals_text: str
    footnotes: tuple[str, ...]
    empty_text: str
    spec: ReportSpec


@dataclass(frozen=True)
class ReadyMade:
    """A ready-made report: a name, the decision it supports and its starting choices."""

    key: str
    name: str
    decision: str
    spec: ReportSpec


@dataclass(frozen=True)
class SavedReport:
    """A named report the coordinator saved."""

    report_id: int
    name: str
    spec: ReportSpec


@dataclass(frozen=True)
class ServiceRow:
    """One shift on a service record."""

    day_label: str
    title: str
    place: str
    role: str
    hours_label: str
    minutes: int


@dataclass(frozen=True)
class ServiceRecord:
    """One volunteer's verified hours, ready to print with a signature line."""

    volunteer_id: int
    name: str
    org_name: str
    period_label: str
    rows: tuple[ServiceRow, ...]
    total_minutes: int
    total_label: str  # "26.5 hours"
    goal_label: str
    generated_label: str
    signature_line: str
    footnotes: tuple[str, ...] = field(default_factory=tuple)
