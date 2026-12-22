"""Shift form, check-in, close shift, start and look changes, on the real services."""

from __future__ import annotations

from datetime import time

from PySide6.QtCore import QTime
from PySide6.QtWidgets import QApplication

from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.widgets import Button, DataTable
from turnout.ui.widgets.layouts import FlowLayout


def open_page(app: TurnoutApp, key: str, **params):  # type: ignore[no-untyped-def]
    app.shell.go(key, **params)
    return app.shell._pages[key]


def test_text_size_change_rebuilds_the_open_page_and_keeps_its_place(
    app: TurnoutApp, qtbot
) -> None:  # type: ignore[no-untyped-def]
    before = open_page(app, "coverage")
    shift_id = before.snapshot()["shift_id"]
    theme.manager().configure("standard", 1.5, False)
    qtbot.waitUntil(lambda: app.shell.current_page() is not before, timeout=2000)
    after = app.shell.current_page()
    assert after.snapshot()["shift_id"] == shift_id
    assert app.shell.current_key == "coverage"


def test_text_size_change_leaves_settings_to_rebuild_itself(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    page = open_page(app, "settings")
    theme.manager().configure("standard", 1.25, False)
    qt_app = QApplication.instance()
    assert qt_app is not None
    qt_app.processEvents()
    qtbot.wait(50)
    assert app.shell.current_page() is page


def test_shift_form_validates_live_after_a_field_is_touched(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    form = open_page(app, "shift_form")
    assert form.when_message.text() == ""
    form.start_input.setTime(QTime(10, 0))
    form.end_input.setTime(QTime(9, 0))
    qtbot.wait(50)
    assert form.when_message.text() != ""
    form.end_input.setTime(QTime(11, 0))
    qtbot.wait(50)
    assert form.when_message.text() == ""


def test_shift_form_can_add_and_remove_roles(app: TurnoutApp) -> None:
    form = open_page(app, "shift_form")
    first = len(form.role_rows)
    form.add_role_button.click()
    assert len(form.role_rows) == first + 1
    form.role_rows[-1].remove_button.click()
    assert len(form.role_rows) == first


def test_check_in_has_no_menu_and_lists_the_people_booked(app: TurnoutApp) -> None:
    shift = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Shelf restock")
    page = open_page(app, "check_in", shift_id=shift.shift_id)
    assert not app.shell._nav.isVisibleTo(app.shell)
    names = [entry.name for entry, _card in page._cards]
    assert names == sorted(names)
    assert page.how_button.text() == "How this works"


def test_close_shift_and_start_have_a_how_this_works_link(app: TurnoutApp) -> None:
    shift = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Shelf restock")
    open_page(app, "close_shift", shift_id=shift.shift_id)
    actions = app.shell._actions
    texts = [actions.itemAt(i).widget().text() for i in range(actions.count())]
    assert "How this works" in texts
    app.sign_out()
    start = open_page(app, "start")
    assert start.inline_help_button("x").text() == "How this works"


def test_sign_in_page_shows_the_brand_panel_with_one_place_filling(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    app.sign_out()
    page = app.shell._pages["sign_in"]
    from turnout.ui.pages.brand_panel import PLACES, BrandPanel

    panel = page.findChild(BrandPanel)
    assert panel is not None and panel.strip.total == PLACES
    qtbot.waitUntil(lambda: panel.strip.filled == PLACES, timeout=3000)


def test_flow_layout_centers_a_short_item_beside_a_tall_one(qtbot) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QLabel, QWidget

    holder = QWidget()
    qtbot.addWidget(holder)
    flow = FlowLayout(holder, 8)
    tall, short = QLabel("a\nb\nc"), QLabel("x")
    flow.addWidget(tall)
    flow.addWidget(short)
    holder.resize(400, 200)
    holder.show()
    qtbot.wait(20)
    assert abs(short.geometry().center().y() - tall.geometry().center().y()) <= 1


def test_table_header_fits_bold_titles(qtbot) -> None:  # type: ignore[no-untyped-def]
    from turnout.ui.widgets import Column

    table = DataTable([Column("A long bold heading")], "t")
    qtbot.addWidget(table)
    table.show()
    header = table._header
    assert header.sectionSizeFromContents(0).width() >= header.fontMetrics().horizontalAdvance(
        "A long bold heading"
    )


def test_reset_sample_button_keeps_its_two_lines_at_150_percent(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    app.ctx.settings.update(text_size=150)
    app.apply_appearance()
    app.refresh_sample_line()
    qtbot.wait(50)
    controls = app.shell._sample_slot.itemAt(0).widget()
    reset = controls.reset
    assert reset.height() >= reset.sizeHint().height() > 40
    assert (
        reset.height() >= reset.heightForWidth(reset.width()) if reset.hasHeightForWidth() else True
    )
    assert controls.picker.height() >= controls.picker.sizeHint().height()


def test_close_shift_is_offered_only_once_the_shift_has_started(app: TurnoutApp) -> None:
    cov = app.shell._pages["coverage"]
    shelf = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Shelf restock")
    cov._select(shelf.shift_id)
    labels = [b.text() for b in cov.panel.findChildren(Button)]
    assert "Close shift" not in labels  # it starts at 4:00 pm and it is 9:00 am
    app.ctx.move_sample_day(app.ctx.clock.today(), time(17, 0))
    cov.refresh()
    cov._select(shelf.shift_id)
    assert "Close shift" in [b.text() for b in cov.panel.findChildren(Button)]


def test_check_in_how_this_works_stays_in_the_kiosk(app: TurnoutApp) -> None:
    shift = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Shelf restock")
    app.shell.go("check_in", shift_id=shift.shift_id)
    page = app.shell.current_page()
    page.how_button.click()  # type: ignore[union-attr]
    assert app.shell.current_key == "check_in"
    assert page.notice_box.count() == 1  # type: ignore[union-attr]


def test_who_to_ask_chips_and_fill_share_a_row_and_the_excluded_line_is_visible(
    app: TurnoutApp,
    qtbot,  # type: ignore[no-untyped-def]
) -> None:
    from PySide6.QtWidgets import QAbstractButton

    from turnout.ui.widgets import Label

    qtbot.wait(100)
    cov = app.shell._pages["coverage"]
    fill = cov.panel.findChild(Button, "fill_button")
    chips = [
        b for b in cov.panel.findChildren(QAbstractButton) if b.text() in ("Driver", "Greeter")
    ]
    assert fill is not None and len(chips) == 2
    tops = {b.mapTo(cov.panel, b.rect().center()).y() // 20 for b in (fill, *chips)}
    assert len(tops) == 1  # one row
    line = next(
        w
        for w in cov.panel.findChildren(Label)
        if "aren't free." in w.text() and "certificate" in w.text()
    )
    bottom = line.mapTo(cov, line.rect().bottomLeft()).y()
    assert bottom <= cov.height()
