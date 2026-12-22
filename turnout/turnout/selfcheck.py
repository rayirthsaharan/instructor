"""`--self-check`: prove the installed or packaged app works, then exit.

It opens the sample data in a temporary folder (never the real one), signs in as the coordinator
and as a volunteer, builds every registered screen and checks the story's headline numbers.
Prints one line per problem and returns 0 when everything works, 1 otherwise. Used by the
packaging scripts, so a build that cannot start is caught before anyone hands it out.
"""

from __future__ import annotations

import importlib
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication

from turnout.services.app import AppContext, DataPaths
from turnout.services.volunteer_views import Session
from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.pages import PAGES


def run() -> int:
    """Run every check. Returns the process exit code."""
    started = time.perf_counter()
    problems: list[str] = []
    qt_app = QApplication.instance() or QApplication(sys.argv[:1])
    theme.manager().install(qt_app)  # type: ignore[arg-type]
    with tempfile.TemporaryDirectory(prefix="turnout-check-") as folder:
        paths = DataPaths(Path(folder))
        ctx = AppContext.open_sample(paths)
        app = TurnoutApp(ctx, paths)
        try:
            _check_data(app.ctx, problems)
            _check_pages(app, problems)
            _check_sign_ins(app, problems)
        finally:
            app.close()
    seconds = time.perf_counter() - started
    for line in problems:
        print("PROBLEM:", line)
    print(f"Self-check {'passed' if not problems else 'FAILED'} in {seconds:.1f} seconds.")
    return 0 if not problems else 1


def _check_data(ctx: AppContext, problems: list[str]) -> None:
    """The sample opens with the story's key facts."""
    week = ctx.shifts.week_coverage()
    if (week.places_filled, week.places_needed) != (28, 38):
        problems.append(f"Coverage shows {week.places_filled} of {week.places_needed} places.")
    if ctx.settings.get().org_name != "Riverbend Community Services":
        problems.append("The sample organization name is wrong.")


def _check_pages(app: TurnoutApp, problems: list[str]) -> None:
    """Every registered screen can be imported and built."""
    for key, (module_name, class_name) in PAGES.items():
        try:
            module = importlib.import_module(module_name)
            getattr(module, class_name)(app)
        except Exception as error:  # report every broken screen, not just the first
            problems.append(f"Screen {key!r} could not be built: {type(error).__name__}: {error}")


def _check_sign_ins(app: TurnoutApp, problems: list[str]) -> None:
    """Each role can sign in and reach its home screen."""
    for who in ("Rosa Delgado", "Maya Chen"):
        try:
            if who == "Rosa Delgado":
                found = app.ctx.accounts.sign_in_coordinator(who, "riverbend")
            else:
                found = app.ctx.accounts.sign_in_volunteer(who, "2468")
            session = found.value
            if not isinstance(session, Session):
                problems.append(f"{who} could not sign in.")
                continue
            app.sign_in(session)
            QApplication.processEvents()
        except Exception as error:
            problems.append(f"{who}: {type(error).__name__}: {error}")
