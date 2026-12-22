"""Screenshots of the real screens on the sample data (used by shots.py, names start "app-")."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from datetime import date, time
from pathlib import Path

from PySide6.QtWidgets import QApplication

from turnout.services.app import AppContext, DataPaths
from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.pages.close_shift import CloseShiftScreen
from turnout.ui.pages.coverage import CoverageScreen
from turnout.ui.pages.shift_form import ShiftFormScreen
from turnout.ui.shell import Shell

Saver = Callable[[Shell, str], Path]
SATURDAY = date(2027, 4, 17)


def make_app(home: Path | None = None) -> TurnoutApp:
    """A TurnoutApp on a fresh sample database, signed in as Rosa, at 1024 x 680."""
    folder = home or Path(os.environ.get("TURNOUT_HOME") or tempfile.mkdtemp(prefix="turnout-"))
    paths = DataPaths(folder)
    ctx = AppContext.open_sample(paths, reset=True)
    app = TurnoutApp(ctx, paths)
    app.shell.resize(1024, 680)
    session = ctx.accounts.sign_in_coordinator("Rosa Delgado", "riverbend").value
    assert session is not None
    app.sign_in(session)
    return app


def pump() -> None:
    """Let Qt finish layout and painting."""
    for _ in range(3):
        QApplication.processEvents()


def coverage(app: TurnoutApp) -> CoverageScreen:
    """The Coverage screen, shown."""
    app.shell.go("coverage")
    page = app.shell.current_page()
    assert isinstance(page, CoverageScreen)
    return page


def shot_coverage(app: TurnoutApp, save: Saver, suffix: str) -> None:
    """Coverage as it first opens, with a second match expanded, and the fill plan."""
    page = coverage(app)
    pump()
    save(app.shell, f"app-coverage{suffix}")
    if len(page.match_cards) > 1:
        page.match_cards[1].set_expanded(True)
        pump()
        save(app.shell, f"app-coverage-expanded{suffix}")
    page._start_fill()
    pump()
    save(app.shell, f"app-fill{suffix}")
    page._mode = "ask"
    page._select(next(i for i, r in page.rows.items() if i != page._shift_id and r))
    page._select(page._shift_id)
    covered = next(
        c.shift_id for c in app.ctx.shifts.week_coverage().shifts if c.covered and c.roles
    )
    page._select(covered)
    pump()
    save(app.shell, f"app-covered{suffix}")


def shot_form(app: TurnoutApp, save: Saver, suffix: str) -> None:
    """The new-shift form with the mockup's example (end before start)."""
    app.shell.go("shift_form")
    form = app.shell.current_page()
    assert isinstance(form, ShiftFormScreen)
    program = form.program_input.findText("Tutoring")
    form.program_input.setCurrentIndex(max(0, program))
    form.title_input.setText("Homework help")
    form.place_input.setText("Eastside Library")
    form.date_input.set_value(date(2027, 4, 21))
    form.start_input.set_value(time(15, 30))
    form.end_input.set_value(time(14, 0))
    row = form.role_rows[0]
    row.role_input.setText("Tutor")
    row.needed_input.setValue(4)
    row.age_input.setValue(14)
    row.cert_input.setCurrentIndex(max(0, row.cert_input.findText("Background check")))
    form.repeat_input.setCurrentIndex(1)
    form.until_input.set_value(date(2027, 6, 9))
    form._touched.update({"end", "date", "start", "title", "place"})
    form._live()
    pump()
    save(app.shell, f"app-new-shift{suffix}")


def shot_kiosk(app: TurnoutApp, save: Saver, suffix: str) -> None:
    """Check-in on Saturday with five of eight checked in, then the close form."""
    ctx = app.ctx
    ctx.move_sample_day(SATURDAY, time(8, 5))
    app.refresh_sample_line()
    shift = next(
        c for c in ctx.shifts.week_coverage(SATURDAY).shifts if c.title.startswith("Saturday")
    )
    roster = ctx.attendance.check_in_roster(shift.shift_id)
    assert roster is not None
    for entry in roster.entries:
        if entry.name in ("Ana Flores", "Ben Whitaker", "Isaac Cole", "Jordan Reyes", "Omar Aziz"):
            ctx.attendance.check_in(entry.booking_id)
    page = app.shell.current_page()
    if page is not None:
        page.dirty = False  # the new-shift shot typed into the form
    app.shell.go("check_in", shift_id=shift.shift_id)
    pump()
    save(app.shell, f"app-check-in{suffix}")
    ctx.move_sample_day(SATURDAY, time(11, 30))
    app.leave_kiosk()  # a coordinator has entered the password
    app.shell.go("close_shift", shift_id=shift.shift_id)
    page = app.shell.current_page()
    assert isinstance(page, CloseShiftScreen), (
        app.shell.current_key,
        app.shell.undo_bar.message_label.text(),
        app.shell.undo_bar.isVisible(),
    )
    pump()
    save(app.shell, f"app-close-shift{suffix}")


def shot_start_sign_in(app: TurnoutApp, save: Saver, suffix: str) -> None:
    """Sign-in (sample) and Start (a fresh real database)."""
    app.sign_out()
    pump()
    save(app.shell, f"app-sign-in{suffix}")
    look = theme.current()
    with tempfile.TemporaryDirectory() as folder:
        fresh = TurnoutApp(AppContext.open_real(DataPaths(Path(folder))), DataPaths(Path(folder)))
        # a new database starts at 100%; give it the look this run is shooting
        fresh.ctx.settings.update(
            text_size=round(look.text_scale * 100),
            theme="high_contrast" if look.high_contrast else "standard",
        )
        fresh.apply_appearance()
        fresh.shell.resize(1024, 680)
        fresh.shell.show()
        fresh.shell.go("start")
        pump()
        save(fresh.shell, f"app-start{suffix}")
        fresh.shell.hide()
        fresh.close()


def shot_ask(app: TurnoutApp, save: Saver, suffix: str) -> None:
    """The Ask overlay with the answer to the mockup's question."""
    page = app.shell.current_page()
    if page is not None:
        page.dirty = False  # an earlier shot typed into a form
    app.shell.go("coverage")
    app.shell.open_ask("Who can drive on Saturday morning?")
    app.shell.ask.submitted.emit("Who can drive on Saturday morning?")
    pump()
    save(app.shell, f"app-ask{suffix}")
    question = "purple monkey dishwasher"
    app.shell.ask.input.setText(question)
    app.shell.ask.submitted.emit(question)
    pump()
    save(app.shell, f"app-ask-declined{suffix}")
    app.shell.ask.close_overlay()


def run_all(save: Saver, theme_name: str, scale: float, suffix: str) -> None:
    """Take every screen of the app in one theme and text size."""
    theme.manager().configure(theme_name, scale)
    app = make_app()
    app.shell.show()
    theme.manager().configure(theme_name, scale)
    pump()
    shot_coverage(app, save, suffix)
    shot_form(app, save, suffix)
    shot_ask(app, save, suffix)
    shot_kiosk(app, save, suffix)
    shot_start_sign_in(app, save, suffix)
    app.shell.hide()
    app.close()
