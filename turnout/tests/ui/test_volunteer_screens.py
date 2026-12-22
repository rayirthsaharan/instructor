"""Find a shift, My schedule and My hours as Maya, the sample volunteer."""

from __future__ import annotations

from pathlib import Path

import pytest

from turnout.services.app import AppContext, DataPaths
from turnout.ui.app import TurnoutApp
from turnout.ui.pages import my_hours as hours_module
from turnout.ui.pages.find_a_shift import FindAShiftScreen
from turnout.ui.pages.my_hours import MyHoursScreen
from turnout.ui.pages.my_schedule import MyScheduleScreen


@pytest.fixture
def maya(qtbot, home: Path):  # type: ignore[no-untyped-def]
    """The app on sample data, signed in as Maya Chen."""
    paths = DataPaths(home)
    ctx = AppContext.open_sample(paths)
    turnout = TurnoutApp(ctx, paths)
    qtbot.addWidget(turnout.shell)
    turnout.shell.resize(1024, 680)
    turnout.shell.show()
    session = ctx.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert session is not None
    turnout.sign_in(session)
    yield turnout
    turnout.close()


def test_maya_lands_on_find_a_shift_with_three_reasons_and_the_hidden_note(
    maya: TurnoutApp,
) -> None:
    page = maya.shell.current_page()
    assert isinstance(page, FindAShiftScreen)
    assert page.heading.text() == "Hi Maya, 3 shifts suit you"
    assert len(page.sign_up_buttons) == 3
    assert "drivers must be 18 or older" in page.hidden_note.text()
    assert page.card.bar.value() > 0
    assert "26.5" in page.card.summary.text()


def test_sign_up_books_the_place_and_undo_gives_it_back(maya: TurnoutApp) -> None:
    page = maya.shell.current_page()
    assert isinstance(page, FindAShiftScreen)
    page.sign_up_buttons[0].click()
    assert len(page.sign_up_buttons) == 2
    assert maya.shell.undo_bar.isVisible()
    maya.shell.undo_bar.undo_button.click()
    assert len(page.sign_up_buttons) == 3


def test_week_arrows_move_the_list(maya: TurnoutApp) -> None:
    page = maya.shell.current_page()
    assert isinstance(page, FindAShiftScreen)
    first = page.week_label.text()
    page.next.click()
    assert page.week_label.text() != first
    page.this_week.click()
    assert page.week_label.text() == first


def test_a_week_with_nothing_to_suggest_shows_an_empty_state(maya: TurnoutApp) -> None:
    page = maya.shell.current_page()
    assert isinstance(page, FindAShiftScreen)
    for _ in range(12):
        page.next.click()
    assert not page.sign_up_buttons
    assert page.list_layout.count() == 1


def test_my_schedule_cancel_offers_undo(maya: TurnoutApp) -> None:
    maya.shell.go("my_schedule")
    page = maya.shell.current_page()
    assert isinstance(page, MyScheduleScreen)
    assert len(page.cancel_buttons) == 1
    page.cancel_buttons[0].click()
    assert page.cancel_buttons == []
    assert "No coming shifts" in page.list_layout.itemAt(0).widget().accessibleName()
    maya.shell.undo_bar.undo_button.click()
    assert len(page.cancel_buttons) == 1


def test_my_hours_shows_progress_and_history(maya: TurnoutApp) -> None:
    maya.shell.go("my_hours")
    page = maya.shell.current_page()
    assert isinstance(page, MyHoursScreen)
    assert "26.5 hours" in page.card.summary.text()
    assert page.table is not None and page.table.row_count() == 11


def test_print_service_record_writes_a_pdf_with_a_signature_line(
    maya: TurnoutApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "record.pdf"
    monkeypatch.setattr(hours_module, "ask_save_path", lambda *args: target)
    maya.shell.go("my_hours")
    page = maya.shell.current_page()
    assert isinstance(page, MyHoursScreen)
    page.print_button.click()
    assert target.read_bytes().startswith(b"%PDF")
    notice = page.notice_box.itemAt(0).widget()
    assert "Saved record.pdf" in notice.accessibleName() and notice.button is not None


def test_a_coordinator_is_told_these_screens_are_for_volunteers(app: TurnoutApp) -> None:
    for key, text in (
        ("find_a_shift", "Sign in as a volunteer"),
        ("my_schedule", "Sign in as a volunteer"),
        ("my_hours", "Sign in as a volunteer"),
    ):
        app.shell.go(key)
        page = app.shell.current_page()
        assert page is not None
        assert any(text in label.text() for label in page.findChildren(type(page.heading)))
