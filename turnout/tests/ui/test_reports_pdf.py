"""The report and service record PDFs: they open, carry the key words and break across pages."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtPdf import QPdfDocument

from turnout.domain.report_math import CompareWith, GroupBy, Measure
from turnout.services.app import AppContext
from turnout.services.report_views import ReportSpec
from turnout.ui.report_pdf import CHART_LIMIT, chart_note, chart_spec_for, write_report_pdf
from turnout.ui.service_record_pdf import write_service_record


def read(path: Path) -> tuple[int, str]:
    """Page count and all the text of a PDF."""
    doc = QPdfDocument()
    assert doc.load(str(path)) == QPdfDocument.Error.None_
    text = " ".join(doc.getAllText(i).text() for i in range(doc.pageCount()))
    return doc.pageCount(), text


@pytest.fixture
def quarter(sample: AppContext) -> tuple:  # type: ignore[type-arg]
    """First and last day of the sample's last full quarter."""
    return sample.reports.default_range()


def test_impact_report_has_org_date_headline_numbers_and_footnotes(
    sample: AppContext, tmp_path: Path
) -> None:
    result = sample.reports.run(sample.reports.ready_made()[0].spec)
    path = tmp_path / "impact.pdf"
    assert write_report_pdf(result, path) == 1
    pages, text = read(path)
    assert pages == 1
    for must in (
        "Riverbend Community Services",
        "January to March 2027",
        result.headline.split()[0],
        "hours served",
        "estimated value",
        "Hourly value: $36.14, Independent Sector, 2025",
        "Page 1 of 1",
    ):
        assert must in text, must


def test_a_long_table_breaks_across_pages_and_the_chart_is_cut_with_a_note(
    sample: AppContext,
    quarter,
    tmp_path: Path,  # type: ignore[no-untyped-def]
) -> None:
    spec = ReportSpec(Measure.HOURS, GroupBy.VOLUNTEER, *quarter)
    result = sample.reports.run(spec)
    assert len(result.rows) > CHART_LIMIT
    assert len(chart_spec_for(result).categories) == CHART_LIMIT
    assert f"first {CHART_LIMIT} of {len(result.rows)}" in chart_note(result)
    path = tmp_path / "volunteers.pdf"
    pages = write_report_pdf(result, path)
    assert pages >= 2
    _, text = read(path)
    assert text.count("Volunteers Shifts") >= 2  # the table header repeats on each page
    assert f"Page {pages} of {pages}" in text


def test_comparison_adds_a_legend_series_and_a_sentence(
    sample: AppContext,
    quarter,
    tmp_path: Path,  # type: ignore[no-untyped-def]
) -> None:
    spec = ReportSpec(Measure.HOURS, GroupBy.PROGRAM, *quarter, compare=CompareWith.PREVIOUS)
    result = sample.reports.run(spec)
    assert len(chart_spec_for(result).series) == 2
    path = tmp_path / "compare.pdf"
    write_report_pdf(result, path)
    _, text = read(path)
    assert "Previous period" in text


def test_an_empty_report_still_makes_a_readable_pdf(sample: AppContext, tmp_path: Path) -> None:
    from datetime import date

    spec = ReportSpec(Measure.HOURS, GroupBy.PROGRAM, date(2030, 1, 1), date(2030, 3, 31))
    path = tmp_path / "empty.pdf"
    write_report_pdf(sample.reports.run(spec), path)
    _, text = read(path)
    assert "No closed shifts" in text


def test_service_record_has_total_rows_and_a_signature_line(
    sample: AppContext, tmp_path: Path
) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    record = sample.volunteer.service_record(maya)
    assert record is not None
    path = tmp_path / "record.pdf"
    assert write_service_record(record, path) == 1
    _, text = read(path)
    for must in ("Service record for Maya Chen", "26.5 hours", "Coordinator signature", "Date:"):
        assert must in text, must
    assert "Homework help" in text and "Saturday distribution" in text
