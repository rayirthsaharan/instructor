"""Turns a ReportResult into the chart the screen shows and the PDF a board can print.

The screen and the PDF both call ``chart_spec_for``, so the numbers on paper are the numbers
on screen. Services never touch Qt; this module is where a result meets the PDF writer.
"""

from __future__ import annotations

from pathlib import Path

from turnout.domain.report_math import GroupBy, Measure
from turnout.services.report_views import ReportResult, ReportRow
from turnout.ui.pdf import PdfColumn, PdfDocument
from turnout.ui.widgets.chart import ChartSeries, ChartSpec

_BLANK_NOTE = "No closed shifts fall in this period, so there is nothing to total."


def _format_for(measure: Measure):  # type: ignore[no-untyped-def]
    """How a chart value is printed for this measure."""
    if measure is Measure.ATTENDANCE:
        return lambda v: f"{v:,.0f}%"
    if measure is Measure.VALUE:
        return lambda v: f"${v:,.0f}"
    if measure is Measure.HOURS:
        return trimmed
    return lambda v: f"{v:,.0f}"


CHART_LIMIT = 12  # more bars than this stop being readable; the table still lists everyone


def _shown_count(result: ReportResult) -> int:
    """How many groups the chart draws. Months always show in full, in time order."""
    if result.spec.group_by is GroupBy.MONTH:
        return len(result.chart_labels)
    return min(len(result.chart_labels), CHART_LIMIT)


def chart_note(result: ReportResult) -> str:
    """A sentence telling the reader the chart is cut short, or an empty string."""
    shown = _shown_count(result)
    if shown >= len(result.chart_labels):
        return ""
    return f"The chart shows the first {shown} of {len(result.chart_labels)}. The table lists all."


def chart_spec_for(result: ReportResult) -> ChartSpec:
    """The bar chart for a result, with the comparison series when one was asked for."""
    count = _shown_count(result)
    unit = result.chart_unit.capitalize()
    series = [ChartSeries(unit, result.chart_values[:count])]
    if result.compare_values:
        series.append(ChartSeries(result.compare_label, result.compare_values[:count]))
    return ChartSpec(
        result.chart_labels[:count],
        series,
        title=result.chart_title,
        value_format=_format_for(result.spec.measure),
    )


def key_numbers(result: ReportResult) -> list[tuple[str, str]]:
    """The three big numbers at the top: hours, people and estimated value."""
    t = result.totals
    return [
        (t.hours_label, "hours served"),
        (t.people_label, "volunteers"),
        (t.value_label, "estimated value"),
    ]


def trimmed(value: float) -> str:
    """A number with up to two decimals and no trailing zeros, as the tables print hours."""
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def earlier_value(row: ReportRow) -> str:
    """The compared figure of a row, printed like the table prints it."""
    return "" if row.compare_value is None else trimmed(row.compare_value)


def _label(row: ReportRow, comparing: bool) -> str:
    """The group name, with the month it was compared with when the service names one."""
    if comparing and row.compare_period:
        return f"{row.label} (against {row.compare_period})"
    return row.label


def table_rows(result: ReportResult) -> list[list[str]]:
    """Table body: each group, then a Total line that counts people once."""
    t = result.totals
    comparing = bool(result.compare_values)
    rows = [
        [
            _label(row, comparing),
            *row.cells,
            *([earlier_value(row), row.change_label or "no change"] if comparing else []),
        ]
        for row in result.rows
    ]
    if rows:
        rows.append(
            ["Total", t.people_label, str(t.shifts), t.hours_label, t.attendance_label,
             str(t.places_filled), t.value_label, *(["", ""] if comparing else [])]
        )  # fmt: skip
    return rows


def write_report_pdf(result: ReportResult, path: Path) -> int:
    """Write the report as a PDF with the organization name and date. Returns the page count."""
    doc = PdfDocument(
        result.title, f"{result.org_name}. {result.generated_label}. Made with Turnout."
    )
    doc.add_title(result.headline, f"{result.org_name}, {result.date_label}")
    if not result.rows:
        doc.add_paragraph(result.empty_text or _BLANK_NOTE)
        return doc.write(path)
    doc.add_key_numbers(key_numbers(result))
    doc.add_chart(chart_spec_for(result))
    if chart_note(result):
        doc.add_note(chart_note(result))
    if result.compare_totals_text:
        doc.add_paragraph(result.compare_totals_text)
    doc.add_heading(result.chart_title)
    titles = [*result.columns, *(["Earlier", "Change"] if result.compare_values else [])]
    columns = [PdfColumn(c, numeric=i > 0) for i, c in enumerate(titles)]
    doc.add_table(columns, table_rows(result))
    for note in result.footnotes:
        doc.add_note(note)
    return doc.write(path)
