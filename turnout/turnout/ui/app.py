"""TurnoutApp: opens the data, owns the window and decides which screens a person sees."""

from __future__ import annotations

import contextlib
import importlib
import sys
from datetime import date
from pathlib import Path
from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from turnout.services.app import AppContext, DataPaths
from turnout.services.volunteer_views import Session
from turnout.ui import theme
from turnout.ui.errors import install_excepthook
from turnout.ui.pages import PAGES
from turnout.ui.pages.base import Screen
from turnout.ui.sample_controls import SampleControls
from turnout.ui.shell import MenuItem, Page, Shell
from turnout.ui.widgets import EmptyState

COORDINATOR_MENU = (
    MenuItem("coverage", "Coverage"),
    MenuItem("people", "People"),
    MenuItem("programs", "Programs"),
    MenuItem("reports", "Reports"),
    MenuItem("help", "Help"),
)
VOLUNTEER_MENU = (
    MenuItem("find_a_shift", "Find a shift"),
    MenuItem("my_schedule", "My schedule"),
    MenuItem("my_hours", "My hours"),
    MenuItem("help", "Help"),
)
HOME = {"coordinator": "coverage", "volunteer": "find_a_shift"}
LOGGED_OUT_ROLE = ("", "")


ICON = Path(__file__).resolve().parent.parent / "assets" / "icon.png"


def _look_of(t: theme.Theme) -> tuple[bool, float, bool]:
    """The parts of the theme that change widths and heights."""
    return (t.high_contrast, t.text_scale, t.reduced_motion)


class AppShell(Shell):
    """The window. Pages are built the first time they are opened."""

    def __init__(self, app: TurnoutApp) -> None:
        super().__init__()
        self._app = app

    def go(self, key: str, **params: Any) -> None:
        """Open a page, creating it first if needed."""
        self._app.ensure_page(key)
        super().go(key, **params)

    def back(self) -> None:
        """Go back, rebuilding the earlier page first if a look change dropped it."""
        if self._history:
            self._app.ensure_page(self._history[-1][0])
        super().back()


class _Placeholder(Screen):
    """Shown for a screen whose module is missing, so the rest of the app keeps working."""

    def __init__(self, app: TurnoutApp, key: str) -> None:
        super().__init__(app)
        self.title = key.replace("_", " ").capitalize()
        from PySide6.QtWidgets import QVBoxLayout

        column = QVBoxLayout(self)
        column.addWidget(EmptyState(self.title, "This screen is not available yet."))


class TurnoutApp:
    """The running application: one open database, one signed-in person, one window."""

    def __init__(self, ctx: AppContext, paths: DataPaths | None = None) -> None:
        self.ctx = ctx
        self.paths = paths or ctx.paths
        self.session: Session | None = None
        self.shell: Shell = AppShell(self)
        self._closed = False
        self._look: tuple[bool, float, bool] | None = None
        self._rebuild_timer = QTimer(self.shell)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.timeout.connect(self.rebuild_pages)
        theme.manager().changed.connect(self._rebuild_timer_start)
        self._ask: object | None = None
        self.shell.set_menu([], "", "")
        self.apply_appearance()
        self._look = _look_of(theme.current())
        self._connect_ask()

    # ----- pages
    def ensure_page(self, key: str) -> None:
        """Create and register the page for ``key`` once."""
        if key in self.shell._pages:
            return
        if key not in PAGES:
            raise KeyError(f"No page is registered as {key!r}")
        module_name, class_name = PAGES[key]
        try:
            module = importlib.import_module(module_name)
            page: Page = getattr(module, class_name)(self)
        except (ImportError, AttributeError):
            page = _Placeholder(self, key)
        self.shell.register(key, page)

    def _rebuild_timer_start(self) -> None:
        if not isValid(self.shell):  # the window is gone (tests, shutdown)
            return
        look = _look_of(theme.current())
        if look != self._look and not self._closed:  # a real change of look
            self._look = look
            self._rebuild_timer.start(0)

    def rebuild_pages(self) -> None:
        """Rebuild every built page so widths follow the new text size or theme.

        The page on screen comes back where it was; the others are built when next opened.
        The Settings page rebuilds itself, so it is left alone.
        """
        self.refresh_sample_line()
        if self._closed or not self.shell.isVisible():  # nothing on screen to fix
            return
        shell = self.shell
        history = list(shell._history)
        key, current = shell.current_key, shell.current_page()
        snapshot = current.snapshot() if current is not None else {}
        keep = current if key == "settings" else None
        for name in list(shell._pages):
            if shell._pages[name] is not keep:
                shell.unregister(name)
        shell._history = history
        if key is not None and keep is None:
            self.ensure_page(key)
            shell._show(key, snapshot)

    def _drop_pages(self) -> None:
        for key in list(self.shell._pages):
            self.shell.unregister(key)

    # ----- who is signed in
    def sign_in(self, session: Session) -> None:
        """Show the menu for this person's role and open their home screen."""
        self.session = session
        self.shell.clear_history()
        self.ctx.db.actor = session.name
        items = COORDINATOR_MENU if session.is_coordinator else VOLUNTEER_MENU
        role = "Coordinator" if session.is_coordinator else "Volunteer"
        self.shell.set_menu(list(items), session.name, role)
        self.shell.set_ask_placeholder(
            "Ask about volunteers or shifts"
            if session.is_coordinator
            else "Ask about your shifts or hours"
        )
        self.apply_appearance()
        self.refresh_sample_line()
        self.shell.go(HOME[session.role])

    def sign_out(self) -> None:
        """Forget who was signed in and show the sign-in screen."""
        self.session = None
        self.shell.clear_history()
        self.shell.set_menu([], "", "")
        self.shell.set_sample_line(None)
        self.shell.go("sign_in")

    def replace_context(self, ctx: AppContext) -> None:
        """Swap in a new context (after reset, restore or creating the organization)."""
        old = self.ctx
        self.session = None
        self.ctx = ctx
        self._drop_pages()
        self.shell.clear_history()
        self.shell.set_menu([], "", "")
        if old is not ctx:
            with contextlib.suppress(Exception):  # closing an already closed database is fine
                old.close()
        self.apply_appearance()
        self.refresh_sample_line()

    def open_sample_mode(self) -> None:
        """Switch to the sample data and show its sign-in screen."""
        self.replace_context(AppContext.open_sample(self.paths))
        self.shell.go("sign_in")

    def open_real_mode(self) -> None:
        """Switch to the organization's own data and show its sign-in (or Start) screen."""
        self.replace_context(AppContext.open_real(self.paths))
        self.shell.go("start" if self.ctx.accounts.needs_setup() else "sign_in")

    # ----- look and feel
    def apply_appearance(self) -> None:
        """Read the saved theme, text size and motion setting and restyle every window."""
        settings = self.ctx.settings.get()
        theme.manager().configure(settings.theme, settings.text_size / 100, settings.reduced_motion)

    def refresh_sample_line(self) -> None:
        """Show or hide the menu's sample-data controls (day picker and Reset)."""
        if not self.ctx.is_sample or self.session is None:
            self.shell.set_sample_line(None)
            return
        controls = SampleControls(self.ctx.clock.today(), self._move_day, self.reset_sample)
        self.shell.set_sample_widget(controls)

    def _move_day(self, day: date) -> None:
        if day == self.ctx.clock.today():
            return
        result = self.ctx.move_sample_day(day)
        if result.ok:
            self.refresh_sample_line()
            page = self.shell.current_page()
            if page is not None:
                page.on_show(page.snapshot())

    def reset_sample(self) -> None:
        """Put the sample data back as it was and show the sign-in screen."""
        name = self.session.name if self.session else ""
        self.replace_context(self.ctx.reset_sample())
        self.shell.go("sign_in", reset_from=name)

    def _connect_ask(self) -> None:
        from turnout.ui.ask_panel import AskPanel

        self._ask = AskPanel(self)

    # ----- running
    def run(self) -> int:
        """Show the window on the right first screen and run until it closes."""
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        app.aboutToQuit.connect(self.close)
        self.shell.show()
        first = "start" if self.ctx.accounts.needs_setup() and not self.ctx.is_sample else "sign_in"
        self.shell.go(first)
        return app.exec()

    def close(self) -> None:
        """Close the database. Safe to call more than once."""
        self._closed = True
        self._rebuild_timer.stop()
        with contextlib.suppress(Exception):  # already closed
            self.ctx.close()


def main(argv: list[str] | None = None) -> int:
    """Start Turnout: open the data, show the window, close the data on the way out."""
    argv = list(sys.argv if argv is None else argv)
    qt_app = QApplication(argv)
    theme.manager().install(qt_app)
    qt_app.setWindowIcon(QIcon(str(ICON)))
    paths = DataPaths.default()
    paths.home.mkdir(parents=True, exist_ok=True)
    install_excepthook(paths.logs / "turnout.log")
    ctx = AppContext.open_real(paths)
    app = TurnoutApp(ctx, paths)
    try:
        if not ctx.accounts.needs_setup():
            ctx.backups.daily_backup()
        return app.run()
    finally:
        app.close()


if __name__ == "__main__":
    sys.exit(main())
