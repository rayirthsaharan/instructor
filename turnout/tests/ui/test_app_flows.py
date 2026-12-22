"""Coordinator flows on the real screens: sign-in, Coverage, booking, fill, undo, copy, Ask."""

from __future__ import annotations

from datetime import date

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from turnout.services.app import AppContext, DataPaths
from turnout.ui import theme
from turnout.ui.app import COORDINATOR_MENU, VOLUNTEER_MENU, TurnoutApp
from turnout.ui.pages import PAGES
from turnout.ui.pages.coverage import CoverageScreen
from turnout.ui.pages.sign_in import SignInScreen


def page(app: TurnoutApp, key: str):  # type: ignore[no-untyped-def]
    """The page registered under ``key`` (it must already have been opened)."""
    return app.shell._pages[key]


def week(app: TurnoutApp):  # type: ignore[no-untyped-def]
    return app.ctx.shifts.week_coverage()


def saturday(app: TurnoutApp):  # type: ignore[no-untyped-def]
    return next(c for c in week(app).shifts if c.title == "Saturday distribution")


# ----- the contract the other screens build on
def test_registry_lists_every_page_with_camel_case_class_names() -> None:
    expected = {
        "start", "sign_in", "coverage", "shift_form", "check_in", "close_shift", "people",
        "person", "person_form", "applicants", "import_people", "programs", "program_form",
        "reports", "settings", "help", "find_a_shift", "my_schedule", "my_hours",
    }  # fmt: skip
    assert set(PAGES) == expected
    for key, (module, name) in PAGES.items():
        assert module == f"turnout.ui.pages.{key}"
        assert name == "".join(part.capitalize() for part in key.split("_")) + "Screen"


def test_pages_i_own_import_and_are_screens(app: TurnoutApp) -> None:
    for key in ("start", "sign_in", "coverage", "shift_form", "check_in", "close_shift"):
        app.ensure_page(key)
        assert type(app.shell._pages[key]).__name__ == PAGES[key][1]


def test_a_missing_screen_shows_a_placeholder_not_a_crash(app: TurnoutApp, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setitem(PAGES, "reports", ("turnout.ui.pages.does_not_exist", "ReportsScreen"))
    app.shell._pages.pop("reports", None)
    app.shell.go("reports")
    assert app.shell.current_key == "reports"
    assert app.shell.current_page().title == "Reports"  # type: ignore[union-attr]


# ----- signing in and out
def test_rosa_signs_in_and_sees_the_coordinator_menu(app: TurnoutApp) -> None:
    assert app.session is not None and app.session.is_coordinator
    assert app.shell.current_key == "coverage"
    assert [b for b in app.shell._buttons] == [m.key for m in COORDINATOR_MENU]
    assert app.shell.identity.accessibleName().startswith("Rosa Delgado, Coordinator")


def test_sign_out_returns_to_sign_in_and_hides_the_menu(app: TurnoutApp) -> None:
    app.sign_out()
    assert app.session is None and app.shell.current_key == "sign_in"
    assert not app.shell._buttons
    assert app.shell._nav.isHidden()  # the sign-in screen has no menu


def test_sign_in_sample_buttons_sign_in_each_role(app: TurnoutApp) -> None:
    app.sign_out()
    screen = page(app, "sign_in")
    assert isinstance(screen, SignInScreen) and not screen.sample_box.isHidden()
    screen.maya[0].click()
    assert app.session is not None and app.session.name == "Maya Chen"
    assert [b for b in app.shell._buttons] == [m.key for m in VOLUNTEER_MENU]
    assert app.shell.current_key == "find_a_shift"


def test_sign_in_shows_the_sample_passwords(app: TurnoutApp) -> None:
    app.sign_out()
    screen = page(app, "sign_in")
    assert screen.rosa[1].text() == "Password: riverbend" and screen.maya[1].text() == "PIN: 2468"


def test_wrong_password_shows_an_error_and_stays(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    app.sign_out()
    screen = page(app, "sign_in")
    qtbot.keyClicks(screen.name.input, "Rosa Delgado")
    qtbot.keyClicks(screen.secret.input, "nope")
    screen.submit.click()
    assert app.session is None and app.shell.current_key == "sign_in"
    assert "not right" in screen.notice_box.itemAt(0).widget().accessibleName()
    assert screen.secret.text() == ""  # the secret is cleared; the name stays
    assert screen.name.text() == "Rosa Delgado"


def test_five_wrong_tries_pause_with_the_seconds(app: TurnoutApp) -> None:
    app.sign_out()
    screen = page(app, "sign_in")
    for _ in range(6):
        screen.name.input.setText("Rosa Delgado")
        screen.secret.input.setText("nope")
        screen.submit.click()
    assert "30" in screen.notice_box.itemAt(0).widget().accessibleName()


def test_volunteer_tab_asks_for_a_pin(app: TurnoutApp) -> None:
    app.sign_out()
    screen = page(app, "sign_in")
    screen.kind.set_selected(["volunteer"])
    assert screen.secret.label_text == "PIN"
    screen.name.input.setText("Maya Chen")
    screen.secret.input.setText("2468")
    screen.submit.click()
    assert app.session is not None and not app.session.is_coordinator


def test_reset_sample_returns_to_sign_in_with_a_new_context(app: TurnoutApp) -> None:
    old = app.ctx
    app.reset_sample()
    assert app.ctx is not old and app.session is None
    assert app.shell.current_key == "sign_in"
    assert app.ctx.shifts.week_coverage().places_open == 10


def test_replace_context_drops_pages_so_nothing_shows_old_data(app: TurnoutApp) -> None:
    app.ensure_page("people")
    assert "people" in app.shell._pages
    app.replace_context(app.ctx.reset_sample())
    assert "people" not in app.shell._pages and "coverage" not in app.shell._pages


def test_appearance_follows_saved_settings(app: TurnoutApp) -> None:
    app.ctx.settings.update(text_size=150, theme="high_contrast", reduced_motion=True)
    app.apply_appearance()
    t = theme.current()
    assert t.high_contrast and t.text_scale == 1.5 and t.reduced_motion


def test_sample_controls_show_day_and_reset_and_move_the_day(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    controls = app.shell._sample_slot.itemAt(0).widget()
    assert controls.line.text() == "Sample data"
    assert "Mon, April 12" in controls.picker.accessibleName()
    assert controls.reset.text() == "Reset sample data"
    index = controls.days.index(date(2027, 4, 17))
    controls.picker.setCurrentIndex(index)
    controls.picker.activated.emit(index)
    assert app.ctx.clock.today() == date(2027, 4, 17)
    assert "Sat, April 17" in app.shell._sample_slot.itemAt(0).widget().picker.accessibleName()


def test_no_sample_line_in_real_mode(tmp_path, qtbot) -> None:  # type: ignore[no-untyped-def]
    paths = DataPaths(tmp_path)
    real = TurnoutApp(AppContext.open_real(paths), paths)
    qtbot.addWidget(real.shell)
    real.ctx.create_organization("Org", "Ana Lee", "secret1")
    session = real.ctx.accounts.sign_in_coordinator("Ana Lee", "secret1").value
    assert session is not None
    real.sign_in(session)
    assert real.shell._sample_slot.count() == 0
    real.close()


def test_app_close_closes_the_database_and_is_safe_twice(app: TurnoutApp) -> None:
    app.close()
    app.close()
    with pytest.raises(Exception):  # noqa: B017 - any "closed database" error
        app.ctx.shifts.week_coverage()


# ----- Coverage
def test_coverage_first_open_matches_the_story(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    assert isinstance(cov, CoverageScreen)
    assert cov.heading.text() == "10 places to fill this week"
    assert cov.subheading.text() == "April 12 to 18. 28 of 38 places are covered."
    assert len(cov.rows) == 5
    selected = [sid for sid, row in cov.rows.items() if row.is_selected]
    assert selected == [saturday(app).shift_id]  # the hardest to fill, not the most open places
    assert cov.panel.title_label.text() == "Who to ask: Driver"
    names = [c.match.name for c in cov.match_cards]
    assert names == ["Daniel Okafor", "Priya Raman", "Luis Ortega"]
    assert [c.expanded for c in cov.match_cards] == [True, False, False]
    assert [c.match.score for c in cov.match_cards] == [91, 85, 77]


def test_coverage_row_accessible_names_and_strips(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    row = cov.rows[saturday(app).shift_id]
    assert "2 places open" in row.accessibleName()
    assert [s.accessibleName() for s in row.strips] == [
        "Driver, 1 of 2 places filled",
        "Packer, 6 of 6 places filled",
        "Greeter, 1 of 2 places filled",
    ]


def test_other_matches_expand_to_show_score_bars_and_book(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    cov = page(app, "coverage")
    card = cov.match_cards[1]
    assert card.detail.isHidden()
    qtbot.mouseClick(card, Qt.MouseButton.LeftButton)
    assert card.expanded and card.book.text() == "Book Priya"
    qtbot.mouseClick(card, Qt.MouseButton.LeftButton)
    assert not card.expanded


def test_book_daniel_fills_the_place_offers_undo_and_undo_restores(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    cov = page(app, "coverage")
    cov.match_cards[0].book.click()
    sat = saturday(app)
    driver = next(r for r in sat.roles if r.name == "Driver")
    assert driver.filled == 2
    assert app.shell.undo_bar.isVisible()
    assert "Daniel" in app.shell.undo_bar.message_label.text()
    assert cov.rows[sat.shift_id].strips[0].filled == 2  # the list shows it at once
    app.shell.undo_bar.undo_button.click()
    assert next(r for r in saturday(app).roles if r.name == "Driver").filled == 1
    assert cov.rows[sat.shift_id].strips[0].filled == 1


def test_roles_are_switchable_when_several_are_open(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    chips = cov.content.findChildren(type(cov.panel).__mro__[0])  # noqa: F841 - keeps lookup simple
    from turnout.ui.widgets import ChipSelect

    chip_select = cov.content.findChild(ChipSelect)
    assert chip_select is not None and chip_select.selected() == [str(cov._role_id)]
    greeter = next(r for r in saturday(app).roles if r.name == "Greeter")
    chip_select.set_selected([str(greeter.role_id)])
    assert cov.panel.title_label.text() == "Who to ask: Greeter"


def test_a_booking_warning_asks_once_inline_then_books(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    sat = saturday(app)
    greeter = next(r for r in sat.roles if r.name == "Greeter")
    # Someone free is fine; find a person the service warns about ("not free then").
    people = app.ctx.matching.who_to_ask(greeter.role_id)
    assert people is not None
    cov._role_id = greeter.role_id
    match = people.matches[0]
    real_book = app.ctx.booking.book
    calls: list[bool] = []

    def book(vid: int, rid: int, confirm_warnings: bool = False):  # type: ignore[no-untyped-def]
        calls.append(confirm_warnings)
        if not confirm_warnings:
            from turnout.domain.issues import warning
            from turnout.services.results import Result

            return Result(
                False, None, (warning("booking", "free", "They said they are not free then."),)
            )
        return real_book(vid, rid, confirm_warnings=True)

    app.ctx.booking.book = book  # type: ignore[method-assign]
    cov._book(match)
    notice = cov.notice_box.itemAt(0).widget()
    assert "not free" in notice.accessibleName() and notice.button is not None
    notice.button.click()
    assert calls == [False, True]
    assert next(r for r in saturday(app).roles if r.name == "Greeter").filled == 2


def test_fill_this_shift_shows_the_plan_and_one_approve_button(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    from turnout.ui.widgets import Button

    fill = next(b for b in cov.content.findChildren(Button) if b.text() == "Fill this shift")
    fill.click()
    assert cov.panel.title_label.text() == "Fill Saturday distribution"
    texts = [lbl.text() for lbl in cov.content.findChildren(type(cov.heading))]
    assert any(t == "2 of 2 open places can be filled." for t in texts)
    assert any("was moved from" in t for t in texts)  # which move made it work
    approve = cov.content.findChild(Button, "approve_fill")
    assert approve is not None and approve.text() == "Book 2 people"
    approve.click()
    sat = saturday(app)
    assert sat.open_places == 0 and sat.covered
    assert app.shell.undo_bar.isVisible()
    app.shell.undo_bar.undo_button.click()
    assert saturday(app).open_places == 2


def test_covered_shift_shows_roster_remove_with_undo_copy_and_actions(
    app: TurnoutApp, qtbot
) -> None:  # type: ignore[no-untyped-def]
    cov = page(app, "coverage")
    covered = next(c for c in week(app).shifts if c.title == "Food sorting")
    cov.rows[covered.shift_id].selected.emit()
    from turnout.ui.pages.coverage_parts import RosterRow

    rows = cov.content.findChildren(RosterRow)
    assert len(rows) == 8
    first = rows[0]
    assert first.remove_button is not None and first.remove_button.accessibleName().endswith(
        "from this shift"
    )
    first.copy_button.click()  # type: ignore[union-attr]
    clip = QApplication.clipboard().text()
    assert clip and "Food sorting" in clip
    assert "Copied the message" in cov.notice_box.itemAt(0).widget().accessibleName()
    first.remove_button.click()
    assert next(c for c in week(app).shifts if c.shift_id == covered.shift_id).open_places == 1
    app.shell.undo_bar.undo_button.click()
    assert next(c for c in week(app).shifts if c.shift_id == covered.shift_id).open_places == 0


def test_check_in_on_another_day_offers_to_go_to_that_day(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    sat = saturday(app)
    cov.rows[sat.shift_id].selected.emit()
    from turnout.ui.widgets import Button

    open_check_in = next(b for b in cov.content.findChildren(Button) if b.text() == "Open check-in")
    open_check_in.click()
    notice = cov.notice_box.itemAt(0).widget()
    assert notice.button is not None
    assert notice.button.text() == "Go to Saturday, April 17 and open check-in"
    notice.button.click()
    assert app.ctx.clock.today() == date(2027, 4, 17)
    assert app.shell.current_key == "check_in"


def test_week_arrows_change_the_week_and_empty_weeks_say_what_to_do(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    cov.next.click()
    assert cov.subheading.text().startswith("April 19 to 25")
    assert not cov.this_week.isHidden()
    for _ in range(40):
        cov.next.click()
    assert cov.heading.text().startswith("No shifts")
    assert not cov.empty.isHidden() and cov.empty.button is not None
    cov.this_week.click()
    assert cov.heading.text() == "10 places to fill this week"


def test_back_returns_to_the_same_shift(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    shift = next(c for c in week(app).shifts if c.title == "Homework help")
    cov.rows[shift.shift_id].selected.emit()
    app.shell.go("shift_form")
    app.shell.back()
    assert cov._shift_id == shift.shift_id and cov.rows[shift.shift_id].is_selected


def test_new_shift_button_opens_the_form(app: TurnoutApp) -> None:
    buttons = app.shell._actions
    button = next(
        w
        for w in (buttons.itemAt(i).widget() for i in range(buttons.count()))
        if getattr(w, "text", lambda: "")() == "New shift"
    )
    button.click()
    assert app.shell.current_key == "shift_form"


def test_cancel_a_shift_offers_undo(app: TurnoutApp) -> None:
    cov = page(app, "coverage")
    shift = next(c for c in week(app).shifts if c.title == "Park cleanup")
    cov.rows[shift.shift_id].selected.emit()
    from turnout.ui.widgets import Button

    next(b for b in cov.content.findChildren(Button) if b.text() == "Cancel this shift").click()
    assert shift.shift_id not in cov.rows
    app.shell.undo_bar.undo_button.click()
    assert shift.shift_id in cov.rows


def test_keyboard_can_select_and_book(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    cov = page(app, "coverage")
    row = cov.rows[next(c for c in week(app).shifts if c.title == "Homework help").shift_id]
    row.setFocus(Qt.FocusReason.TabFocusReason)
    qtbot.keyClick(row, Qt.Key.Key_Return)
    assert cov.panel.title_label.text() == "Who to ask: Tutor"
    qtbot.keyClick(cov.match_cards[0].book, Qt.Key.Key_Return)
    assert next(c for c in week(app).shifts if c.title == "Homework help").covered


# ----- Ask
def test_ask_shows_how_it_was_read_and_removing_a_tag_asks_again(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    app.shell.open_ask("Who can drive on Saturday morning?")
    app.shell.ask.submitted.emit("Who can drive on Saturday morning?")
    from turnout.ui.widgets import RemovableTag

    holder = app.shell.ask._scroll.widget()
    tags = holder.findChildren(RemovableTag)
    assert [t.text for t in tags][:2] == ["Volunteers", "Driver certificate"]
    first_answer = app._ask.answer  # type: ignore[attr-defined]
    removable = next(t for t in tags if t.remove_button.isVisibleTo(holder))
    removable.remove_button.click()
    assert app._ask.answer.headline != first_answer.headline  # type: ignore[attr-defined]


def test_ask_unknown_question_offers_three_suggestions_that_can_be_asked(app: TurnoutApp) -> None:
    app.shell.open_ask("purple monkey dishwasher")
    app.shell.ask.submitted.emit("purple monkey dishwasher")
    answer = app._ask.answer  # type: ignore[attr-defined]
    assert not answer.understood and len(answer.suggestions) == 3
    from turnout.ui.widgets import Button

    holder = app.shell.ask._scroll.widget()
    links = [b for b in holder.findChildren(Button) if b.text() == answer.suggestions[0]]
    assert links
    links[0].click()
    assert app.shell.ask.input.text() == answer.suggestions[0]


def test_ask_target_link_opens_the_screen_and_closes_the_overlay(app: TurnoutApp) -> None:
    app.shell.go("programs")
    app.shell.open_ask("Who can drive on Saturday morning?")
    app.shell.ask.submitted.emit("Who can drive on Saturday morning?")
    from turnout.ui.widgets import Button

    holder = app.shell.ask._scroll.widget()
    link = next(b for b in holder.findChildren(Button) if "Coverage" in b.text())
    link.click()
    assert app.shell.current_key == "coverage" and not app.shell.ask.isVisible()
    assert page(app, "coverage")._shift_id == saturday(app).shift_id


def test_ask_when_signed_out_does_nothing(app: TurnoutApp) -> None:
    app.sign_out()
    app._ask.ask("who can drive")  # type: ignore[attr-defined]


def test_a_declined_answer_says_so_and_links_the_closest_questions(app: TurnoutApp) -> None:
    app.shell.open_ask("purple monkey dishwasher")
    app.shell.ask.submitted.emit("purple monkey dishwasher")
    results = app.shell.ask._scroll.widget()
    from turnout.ui.widgets import Label

    labels = {w.text() for w in results.findChildren(Label)}
    assert "I couldn't answer that" not in labels  # the service headline is shown once
    headline = results.findChild(Label, "ask_headline")
    assert headline is not None and headline.property("tone") in (None, "")
    assert "Closest questions" in labels
