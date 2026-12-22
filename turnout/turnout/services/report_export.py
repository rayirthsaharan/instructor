"""Report storage and export: saved-report JSON, and CSV text that is safe for spreadsheets."""

from __future__ import annotations

import csv
import io
import json
from datetime import date

from turnout.domain.constants import CSV_FORMULA_PREFIXES
from turnout.domain.report_math import CompareWith, GroupBy, Measure
from turnout.services.report_views import ReportResult, ReportSpec


def spec_to_json(spec: ReportSpec) -> str:
    """Store a spec as JSON text."""
    return json.dumps(
        {
            "measure": spec.measure.value,
            "group_by": spec.group_by.value,
            "start": spec.start.isoformat(),
            "end": spec.end.isoformat(),
            "program_ids": list(spec.program_ids),
            "compare": spec.compare.value,
            "title": spec.title,
            "preset": spec.preset,
            "volunteer_id": spec.volunteer_id,
        }
    )


def spec_from_json(text: str) -> ReportSpec:
    """Read a stored spec."""
    d = json.loads(text)
    return ReportSpec(
        Measure(d["measure"]),
        GroupBy(d["group_by"]),
        date.fromisoformat(d["start"]),
        date.fromisoformat(d["end"]),
        tuple(d["program_ids"]),
        CompareWith(d["compare"]),
        d.get("title", ""),
        d.get("preset", ""),
        d.get("volunteer_id"),
    )


def safe_cell(text: str) -> str:
    """Stop spreadsheets from running a cell as a formula (CSV injection)."""
    return "'" + text if text.startswith((*CSV_FORMULA_PREFIXES, "\t", "\r")) else text


def to_csv(result: ReportResult) -> str:
    """The report as CSV text. Cells that start with = + - @ get a leading apostrophe."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow([safe_cell(c) for c in result.columns])
    for row in result.rows:
        writer.writerow([safe_cell(c) for c in (row.label, *row.cells)])
    t = result.totals
    writer.writerow(
        [
            "Total",
            t.people_label,
            str(t.shifts),
            t.hours_label,
            t.attendance_label,
            str(t.places_filled),
            t.value_label,
        ]
    )
    return out.getvalue()
