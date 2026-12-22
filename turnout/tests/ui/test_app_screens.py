"""Shift form, check-in, close shift, start and look changes, on the real services."""

from __future__ import annotations

from PySide6.QtCore import QTime
from PySide6.QtWidgets import QApplication

from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.widgets import DataTable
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
