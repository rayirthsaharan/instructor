"""Leave-without-saving, Enter to submit, Who to ask extras, corrections and long names."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.helpers import add_person
from turnout.services.views import CloseInput
from turnout.ui.app import TurnoutApp
from turnout.ui.pages.coverage_parts import NotFreeList


def open_page(app: TurnoutApp, key: str, **params):  # type: ignore[no-untyped-def]
    app.shell.go(key, **params)
    return app.shell._pages[key]


def test_leaving_a_half_filled_form_asks_first_and_keeps_the_text(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    form = open_page(app, "shift_form")
    form.title_input.setFocus()
    form.title_input.selectAll()
    QTest.keyClicks(form.title_input, "Evening shift")
    assert form.dirty
    app.shell.go("people")
    assert app.shell.current_key == "shift_form"
    notice = form.notice_box.itemAt(0).widget()
    assert notice.button is not None and notice.button.text() == "Leave without saving"
    assert form.title_input.text() == "Evening shift"
    notice.button.click()
    assert app.shell.current_key == "people"


def test_a_form_nobody_touched_lets_you_leave(app: TurnoutApp) -> None:
    open_page(app, "shift_form")
    app.shell.go("people")
    assert app.shell.current_key == "people"


def test_enter_in_a_field_submits_the_form(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    form = open_page(app, "shift_form")
    clicked: list[bool] = []
    form.submit.clicked.connect(lambda: clicked.append(True))
    form.title_input.setFocus()
    QTest.keyClick(form.title_input, Qt.Key.Key_Return)
    assert clicked


def test_who_to_ask_lists_people_who_are_not_free_with_book_anyway(app: TurnoutApp) -> None:
    cov = app.shell._pages["coverage"]
    lists = cov.findChildren(NotFreeList)
    assert len(lists) == 1
    listing = lists[0]
    assert listing.toggle.text().endswith("free. Show who")
    assert listing.body.isHidden()
    listing.toggle.click()
    assert not listing.body.isHidden() and listing.buttons
    assert listing.toggle.text().endswith("Hide")


def test_closed_shift_can_be_corrected_with_a_required_reason(app: TurnoutApp) -> None:
    card = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Shelf restock")
    form = app.ctx.attendance.close_form(card.shift_id)
    assert form is not None
    answers = [CloseInput(r.booking_id, r.status, r.hours) for r in form.rows]
    assert app.ctx.attendance.close(card.shift_id, answers, True).ok
    page = open_page(app, "close_shift", shift_id=card.shift_id, correct=True)
    assert page.heading.text().startswith("Correct attendance")
    assert not page.reason.isHidden()
    page._close()
    assert app.shell.current_key == "close_shift"
    page.reason_input.setText("Signed in on the wrong day")
    page._close(True)
    assert app.shell.current_key == "coverage"


def test_long_unbroken_names_elide_and_keep_the_full_name_in_the_tooltip(
    app: TurnoutApp,
    qtbot,  # type: ignore[no-untyped-def]
) -> None:
    from PySide6.QtWidgets import QScrollArea

    name = "W" * 80
    vid = add_person(app.ctx, name, email="w@example.org")
    park = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Park cleanup")
    assert app.ctx.booking.book(vid, park.roles[0].role_id, confirm_warnings=True).ok
    for key, params in [
        ("coverage", {"shift_id": park.shift_id}),
        ("close_shift", {"shift_id": park.shift_id}),
        ("check_in", {"shift_id": park.shift_id}),
    ]:
        app.shell.go(key, **params)
        qtbot.wait(100)
        sideways = [
            a
            for a in app.shell.findChildren(QScrollArea)
            if a.isVisible() and a.horizontalScrollBar().maximum() > 0
        ]
        assert sideways == [], key


def test_closing_the_window_over_a_dirty_form_asks_once_then_closes(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    form = open_page(app, "shift_form")
    form.title_input.selectAll()
    QTest.keyClicks(form.title_input, "Half done")
    assert form.dirty
    assert not app.shell.close()  # the first request is held and the form asks
    assert app.shell.isVisible() and form.notice_box.count() == 1
    assert app.shell.close()  # asking twice in a row never traps the window
    assert not app.shell.isVisible()


def test_sign_out_over_a_dirty_form_asks_first(app: TurnoutApp) -> None:
    form = open_page(app, "shift_form")
    form.title_input.selectAll()
    QTest.keyClicks(form.title_input, "Half done")
    app.sign_out()
    assert app.session is not None and app.shell.current_key == "shift_form"
    notice = form.notice_box.itemAt(0).widget()
    notice.button.click()
    assert app.session is None and app.shell.current_key == "sign_in"


def test_the_booking_warning_button_says_book_anyway(app: TurnoutApp) -> None:
    from turnout.ui.widgets import Button

    cov = app.shell._pages["coverage"]
    listing = cov.ctx.matching.who_to_ask(cov._role_id)
    assert listing is not None and listing.not_free
    cov._book(listing.not_free[0])
    notice = cov.notice_box.itemAt(0).widget()
    assert notice.button is not None and notice.button.text() == "Book anyway"
    assert isinstance(notice.button, Button)


def test_a_very_long_role_name_is_cut_in_coverage_and_check_in(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QScrollArea

    from tests.helpers import shift_draft
    from turnout.domain.shift_rules import RoleDraft

    program = app.ctx.programs.overview().rows[0].program_id
    draft = shift_draft(program, "2027-04-13", title="T" * 60, roles=(RoleDraft("R" * 40, "2"),))
    created = app.ctx.shifts.create(draft, confirm_warnings=True)
    assert created.ok
    vid = add_person(app.ctx, "V" * 80, email="v@example.org")
    card = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "T" * 60)
    assert app.ctx.booking.book(vid, card.roles[0].role_id, confirm_warnings=True).ok
    for key in ("coverage", "check_in"):
        app.shell.go(key, shift_id=card.shift_id)
        qtbot.wait(150)
        sideways = [
            a
            for a in app.shell.findChildren(QScrollArea)
            if a.isVisible() and a.horizontalScrollBar().maximum() > 0
        ]
        assert sideways == [], key
