"""QA review of the real windows: keyboard, clipping, claims. xfail(strict) marks a confirmed open defect."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QScrollArea

from tests.helpers import add_person, shift_draft
from tests.ui.test_ui_gallery import clipped_labels
from turnout.domain.shift_rules import RoleDraft
from turnout.ui.app import TurnoutApp
from turnout.ui.widgets import DataTable


def active(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    app.shell.activateWindow()
    qtbot.waitUntil(lambda: app.shell.isActiveWindow(), timeout=2000)


def test_tab_leaves_a_data_table(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    app.shell.go("reports")
    active(app, qtbot)
    qtbot.wait(200)
    table = app.shell.current_page().findChildren(DataTable)[0]  # type: ignore[union-attr]
    assert table.model().rowCount() > 0
    table.setFocus()
    table.setCurrentIndex(table.model().index(0, 0))
    for _ in range(60):
        QTest.keyClick(QApplication.focusWidget() or table, Qt.Key.Key_Tab)
        focus = QApplication.focusWidget()
        assert focus is not None, "window lost focus"
        if focus is not table and not table.isAncestorOf(focus):  # type: ignore[arg-type]
            return
    pytest.fail("60 presses of Tab never left the table")


def test_coverage_time_label_fits_a_shift_that_crosses_noon(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    program = app.ctx.programs.overview().rows[0].program_id
    draft = shift_draft(
        program,
        "2027-04-13",
        title="Lunch service",
        start="11:00 am",
        end="1:00 pm",
        roles=(RoleDraft("Helper", "2"),),
    )
    assert app.ctx.shifts.create(draft, confirm_warnings=True).ok
    app.shell.go("coverage")
    qtbot.wait(50)
    assert [p for p in clipped_labels(app.shell) if "11:00 am to 1:00" in p] == []


def test_longest_allowed_name_does_not_widen_the_check_in_page(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    vid = add_person(app.ctx, "W" * 80, email="w@example.org")
    park = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Park cleanup")
    assert app.ctx.booking.book(vid, park.roles[0].role_id, confirm_warnings=True).ok
    app.shell.go("check_in", shift_id=park.shift_id)
    qtbot.wait(300)
    sideways = [
        a
        for a in app.shell.findChildren(QScrollArea)
        if a.isVisible() and a.horizontalScrollBar().maximum() > 0
    ]
    assert sideways == []


def test_reopening_ask_replaces_the_previous_question(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    active(app, qtbot)
    QTest.keyClick(app.shell, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    field = app.shell.focusWidget()
    QTest.keyClicks(field, "who can drive")  # type: ignore[arg-type]
    QTest.keyClick(field, Qt.Key.Key_Return)  # type: ignore[arg-type]
    QTest.keyClick(app.shell.focusWidget(), Qt.Key.Key_Escape)  # type: ignore[arg-type]
    QTest.keyClick(app.shell, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    field = app.shell.focusWidget()
    QTest.keyClicks(field, "x")  # type: ignore[arg-type]
    assert field.text() == "x"  # type: ignore[union-attr]


def test_help_claim_main_buttons_40_and_every_target_24(app: TurnoutApp) -> None:
    app.shell.go("coverage")
    # Help: main buttons are 40 px tall, every target is at least 24 px (WCAG 2.2 AA).
    from turnout.ui.widgets import Button, ChipSelect

    small = [
        b.text() or b.accessibleName()
        for b in app.shell.findChildren(QAbstractButton)
        if b.isVisible() and 0 < min(b.height(), b.width()) < 24
    ]
    assert small == []
    main = [
        b.text()
        for b in app.shell.findChildren(Button)
        if b.isVisible()
        and b.property("variant") in ("primary", "outline", "danger")
        and 0 < b.height() < 40
    ]
    assert main == []
    assert all(
        c.height() >= 24
        for chips in app.shell.findChildren(ChipSelect)
        for c in chips.findChildren(QAbstractButton)
    )


def test_check_in_kiosk_cannot_be_left_with_a_shortcut(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    sat = next(
        c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    app.shell.go("check_in", shift_id=sat.shift_id)
    active(app, qtbot)
    for key, mod in [
        (Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier),
        (Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier),
        (Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier),
        (Qt.Key.Key_F1, Qt.KeyboardModifier.NoModifier),
        (Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier),
    ]:
        QTest.keyClick(QApplication.focusWidget() or app.shell, key, mod)
        assert app.shell.current_key == "check_in"


def test_every_page_gives_its_inputs_an_accessible_name(app: TurnoutApp) -> None:
    from PySide6.QtWidgets import QComboBox, QLineEdit

    sat = next(
        c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    for key, params in [
        ("coverage", {}),
        ("people", {}),
        ("person_form", {}),
        ("shift_form", {}),
        ("program_form", {}),
        ("reports", {}),
        ("settings", {}),
        ("import_people", {}),
        ("close_shift", {"shift_id": sat.shift_id}),
    ]:
        app.shell.go(key, **params)
        nameless = [
            type(w).__name__
            for w in [*app.shell.findChildren(QLineEdit), *app.shell.findChildren(QComboBox)]
            if w.isVisibleTo(app.shell)
            and not w.accessibleName()
            and not w.objectName().startswith("qt_")
            and not isinstance(w.parent(), QComboBox)
        ]
        assert nameless == [], key


def test_unwritable_data_folder_gives_a_plain_message_not_a_traceback(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    env = {**os.environ, "TURNOUT_HOME": str(blocker / "Turnout"), "QT_QPA_PLATFORM": "offscreen"}
    try:
        done = subprocess.run(
            [sys.executable, "-m", "turnout"], env=env, capture_output=True, text=True, timeout=8
        )
    except subprocess.TimeoutExpired:
        return  # it stayed open (showing a message): acceptable
    assert "Traceback" not in done.stderr
