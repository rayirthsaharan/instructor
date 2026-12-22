"""The report builder on real data: choices, live result, ready-made, saved, exports."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from turnout.domain.report_math import CompareWith, GroupBy, Measure
from turnout.ui.app import TurnoutApp
from turnout.ui.pages import reports as reports_module
from turnout.ui.pages.reports import ReportsScreen


def open_reports(app: TurnoutApp) -> ReportsScreen:
    """Go to Reports and return the page."""
    app.shell.go("reports")
    page = app.shell.current_page()
    assert isinstance(page, ReportsScreen)
    return page


def pick(box, data: str) -> None:  # type: ignore[no-untyped-def]
    """Choose the combo item that carries ``data``."""
    box.setCurrentIndex(box.findData(data))


def test_opens_on_the_last_quarter_with_a_written_headline(app: TurnoutApp) -> None:
    page = open_reports(app)
    assert page.result is not None
    assert page.result.spec.start == date(2027, 1, 1)
    assert page.result.spec.end == date(2027, 3, 31)
    assert page.view.headline.text() == page.result.headline.rstrip(".")
    assert page.view.table is not None and page.view.table.row_count() == 4
    assert page.view.chart is not None


def test_changing_a_choice_updates_the_result_at_once(app: TurnoutApp) -> None:
    page = open_reports(app)
    pick(page.choices.measure, "people")
    assert page.result is not None and page.result.spec.measure is Measure.PEOPLE
    pick(page.choices.group, "month")
    assert page.result.spec.group_by is GroupBy.MONTH
    assert page.view.table is not None and page.view.table.row_count() == 3


def test_compare_adds_a_second_series_to_the_chart(app: TurnoutApp) -> None:
    page = open_reports(app)
    pick(page.choices.compare, "previous")
    assert page.result is not None and page.result.spec.compare is CompareWith.PREVIOUS
    assert page.view.chart is not None
    assert len(page.view.chart.spec.series) == 2


def test_quick_range_sets_the_dates_and_hand_edited_dates_switch_to_choose_dates(
    app: TurnoutApp,
) -> None:
    page = open_reports(app)
    pick(page.choices.quick, "this_year")
    assert page.choices.start.value() == date(2027, 1, 1)
    assert page.choices.end.value() == app.ctx.clock.today()
    page.choices.start.set_value(date(2027, 2, 1))
    assert page.choices.quick.currentData() == "custom"
    assert page.result is not None and page.result.spec.start == date(2027, 2, 1)


def test_end_before_start_shows_an_error_and_keeps_the_last_report(app: TurnoutApp) -> None:
    page = open_reports(app)
    before = page.result
    page.choices.end.set_value(date(2026, 12, 1))
    assert "end date is before the start date" in page.choices.end_field.error()
    assert page.result is before


def test_picking_programs_limits_the_report(app: TurnoutApp) -> None:
    page = open_reports(app)
    first = page.choices.programs.selected  # chips exist, none picked means every program
    assert first() == []
    key = next(iter(page.choices.programs._chips))
    page.choices.programs.set_selected([key])
    assert page.result is not None and page.result.spec.program_ids == (int(key),)
    assert page.view.table is not None and page.view.table.row_count() == 1


def test_a_ready_made_report_loads_its_choices_and_a_hand_change_clears_it(
    app: TurnoutApp,
) -> None:
    page = open_reports(app)
    page.ready_chips.chip("participation").click()
    assert page.result is not None and page.result.spec.preset == "participation"
    assert page.result.spec.group_by is GroupBy.VOLUNTEER
    assert page.decision.isVisibleTo(page) and "thank" in page.decision.text()
    pick(page.choices.measure, "people")
    assert page.result.spec.preset == ""
    assert page.ready_chips.selected() == []


def test_a_period_with_no_closed_shifts_says_so_instead_of_showing_an_empty_chart(
    app: TurnoutApp,
) -> None:
    page = open_reports(app)
    page.choices.start.set_value(date(2030, 1, 1))
    page.choices.end.set_value(date(2030, 3, 31))
    assert page.view.chart is None
    assert page.view.empty.isVisibleTo(page)
    assert "No closed shifts" in page.view.empty.accessibleDescription()


def test_save_open_and_delete_a_saved_report_with_undo(app: TurnoutApp) -> None:
    page = open_reports(app)
    pick(page.choices.measure, "value")
    page.open_save_card()
    page.name_input.setText("Board report")
    page.save_report()
    saved = app.ctx.reports.saved_reports()
    assert [s.name for s in saved] == ["Board report"]
    pick(page.choices.measure, "hours")
    page._open_saved(saved[0])
    assert page.choices.measure.currentData() == "value"
    page._delete_saved(saved[0])
    assert app.ctx.reports.saved_reports() == ()
    app.shell.undo_bar.undo_button.click()
    assert [s.name for s in app.ctx.reports.saved_reports()] == ["Board report"]


def test_saving_without_a_name_explains_what_to_do(app: TurnoutApp) -> None:
    page = open_reports(app)
    page.open_save_card()
    page.name_input.setText("   ")
    page.save_report()
    assert page.name_field.error()
    assert app.ctx.reports.saved_reports() == ()


@pytest.fixture
def save_to(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):  # type: ignore[no-untyped-def]
    """Stand in for the save dialog: it returns a file in the temp folder."""
    chosen: dict[str, Path | None] = {"path": None}

    def fake(parent, heading, name, kind, folder):  # type: ignore[no-untyped-def]
        chosen["path"] = tmp_path / name if chosen.get("answer", True) else None
        return chosen["path"]

    monkeypatch.setattr(reports_module, "ask_save_path", fake)
    return chosen


def test_export_pdf_writes_a_pdf_and_offers_to_open_the_folder(app: TurnoutApp, save_to) -> None:  # type: ignore[no-untyped-def]
    page = open_reports(app)
    page.export_pdf()
    path = save_to["path"]
    assert path is not None and path.suffix == ".pdf"
    assert path.read_bytes().startswith(b"%PDF")
    notice = page.notice_box.itemAt(0).widget()
    assert "Saved" in notice.accessibleName() and notice.button is not None
    assert notice.button.text() == "Open folder"


def test_export_csv_writes_utf8_with_a_byte_order_mark(app: TurnoutApp, save_to) -> None:  # type: ignore[no-untyped-def]
    page = open_reports(app)
    page.export_csv()
    path = save_to["path"]
    assert path is not None and path.suffix == ".csv"
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert b"Program,Volunteers" in raw


def test_cancelling_the_save_dialog_writes_nothing(app: TurnoutApp, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(reports_module, "ask_save_path", lambda *args: None)
    page = open_reports(app)
    page.export_pdf()
    assert page.notice_box.count() == 0


def test_an_unwritable_folder_gives_a_plain_message(app: TurnoutApp, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    missing = tmp_path / "nowhere" / "report.pdf"
    monkeypatch.setattr(reports_module, "ask_save_path", lambda *args: missing)
    page = open_reports(app)
    page.export_csv()
    notice = page.notice_box.itemAt(0).widget()
    assert "could not save" in notice.accessibleName()


def test_back_returns_to_the_same_report(app: TurnoutApp) -> None:
    page = open_reports(app)
    pick(page.choices.group, "skill")
    app.shell.go("help")
    app.shell.back()
    assert page.choices.group.currentData() == "skill"
    assert page.result is not None and page.result.spec.group_by is GroupBy.SKILL


def test_one_primary_button_and_named_controls(app: TurnoutApp) -> None:
    page = open_reports(app)
    for combo in (page.choices.measure, page.choices.group, page.choices.compare):
        assert combo.accessibleName()
    variants = [b.property("variant") for b in page.top_actions()]
    assert variants.count("primary") == 1
    assert page.view.table is not None and page.view.table.accessibleName()
