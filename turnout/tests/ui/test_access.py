"""Who may open which screen, checked in one place for every way of navigating."""

from __future__ import annotations

import pytest

from turnout.services.volunteer_views import Session
from turnout.ui.app import REFUSED, TurnoutApp, allowed_pages
from turnout.ui.pages import PAGES

ROLES = ["signed_out", "coordinator", "volunteer"]


def sign_in_as(app: TurnoutApp, role: str) -> None:
    if role == "signed_out":
        app.sign_out()
    elif role == "volunteer":
        app.sign_in(Session("volunteer", "Maya Chen", 1))
    # the fixture already signed in the coordinator


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("key", sorted(PAGES))
def test_every_page_for_every_role(app: TurnoutApp, role: str, key: str) -> None:
    sign_in_as(app, role)
    app.shell.undo_bar.clear()
    before = app.shell.current_key
    app.shell.go(key)
    allowed = key in allowed_pages(None if role == "signed_out" else role)
    if allowed:
        assert app.shell.current_key == key
    else:
        assert app.shell.current_key == before
        assert app.shell.undo_bar.isVisibleTo(app.shell)
        assert app.shell.undo_bar.message_label.text() == REFUSED
        assert not app.shell.undo_bar.undo_button.isVisibleTo(app.shell)


def test_the_kiosk_only_leaves_with_the_password(app: TurnoutApp) -> None:
    shift = next(c for c in app.ctx.shifts.week_coverage().shifts if c.title == "Shelf restock")
    app.shell.go("check_in", shift_id=shift.shift_id)
    for key in ("coverage", "people", "settings", "reports"):
        app.shell.go(key)
        assert app.shell.current_key == "check_in"
    page = app.shell.current_page()
    page.password_input.setText("wrong")  # type: ignore[union-attr]
    page._leave()  # type: ignore[union-attr]
    assert app.shell.current_key == "check_in"
    page.password_input.setText("riverbend")  # type: ignore[union-attr]
    page._leave()  # type: ignore[union-attr]
    assert app.shell.current_key == "coverage"
    app.shell.go("people")
    assert app.shell.current_key == "people"  # the permission covered one move only


def test_back_cannot_reach_a_screen_the_role_may_not_open(app: TurnoutApp) -> None:
    app.shell.go("people")
    app.sign_in(Session("volunteer", "Maya Chen", 1))
    app.shell._history.append(("people", {}))
    app.shell.back()
    assert app.shell.current_key == "find_a_shift"


def test_sign_out_clears_undo_ask_pages_and_the_clipboard(app: TurnoutApp) -> None:
    from PySide6.QtGui import QGuiApplication

    app.shell.offer_undo("Booked Daniel", lambda: None)
    app.shell.ask.input.setText("who can drive")
    QGuiApplication.clipboard().setText("Hello Daniel")
    app.note_copied()  # what the copy buttons do
    app.sign_out()
    assert not app.shell.undo_bar.isVisibleTo(app.shell)
    assert app.shell.ask.input.text() == ""
    assert QGuiApplication.clipboard().text() == ""
    assert set(app.shell._pages) <= {"sign_in"}
