"""Screen: the base class of every Turnout screen that talks to the services."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from PySide6.QtWidgets import QVBoxLayout

from turnout.domain.issues import Issue
from turnout.services.app import AppContext
from turnout.services.results import Result
from turnout.services.volunteer_views import Session
from turnout.ui.shell import Page
from turnout.ui.widgets import Button, Field, Notice, focus_first_error

if TYPE_CHECKING:
    from turnout.ui.app import TurnoutApp

FORM_LEVEL = ""  # the key in ``fields`` that receives issues not tied to one field


class Screen(Page):
    """A page with the app, the open services and the form-result pattern built in.

    Forms put ``self.notice_box`` (a layout) where messages that belong to the whole form
    appear, call ``show_result`` after every save and pass a function that repeats the save
    with ``confirm_warnings=True``.
    """

    def __init__(self, app: TurnoutApp) -> None:
        super().__init__()
        self.app = app
        self.notice_box = QVBoxLayout()
        self.notice_box.setContentsMargins(0, 0, 0, 0)
        self.notice_box.setSpacing(8)
        self._help_notice: Notice | None = None

    @property
    def ctx(self) -> AppContext:
        """The open services (changes after a reset, restore or sign-out)."""
        return self.app.ctx

    @property
    def session(self) -> Session | None:
        """Who is signed in, or None."""
        return self.app.session

    def inline_help_button(self, text: str) -> Button:
        """A "How this works" link that shows or hides a short explanation in the notice box.

        For screens with no menu (sign-in, check-in), where the Help page would be a detour.
        """
        button = Button("How this works", "link")
        button.clicked.connect(lambda: self._toggle_help(text))
        return button

    def _toggle_help(self, text: str) -> None:
        showing = self._help_notice is not None
        self.clear_notices()
        if not showing:
            self._help_notice = Notice("info", text)
            self.notice_box.addWidget(self._help_notice)

    def clear_notices(self) -> None:
        """Remove the form-level messages."""
        self._help_notice = None
        while self.notice_box.count():
            item = self.notice_box.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def refresh(self) -> None:
        """Reload this screen the way it is now (after a save or an undo)."""
        self.on_show(self.snapshot())

    def _undone(self, undo: Callable[[], object]) -> None:
        undo()
        page = self.app.shell.current_page()
        if isinstance(page, Screen):
            page.refresh()

    def offer(self, kind: str, text: str, action: str, callback: Callable[[], object]) -> None:
        """Show one form-level message with a button that runs ``callback`` once."""
        self.clear_notices()
        notice = Notice(kind, text, action)
        notice.action_clicked.connect(lambda: self._confirm(callback))
        self.notice_box.addWidget(notice)

    def say(self, kind: str, text: str) -> None:
        """Show one form-level message (info, success, warning or error) in the notice box."""
        self.clear_notices()
        self.notice_box.addWidget(Notice(kind, text))

    def show_result(
        self,
        result: Result[Any],
        fields: dict[str, Field],
        retry_with_confirm: Callable[[], object],
    ) -> bool:
        """Show the outcome of a save and return True when it was saved.

        Saved: clears messages and offers Undo (when the result has one). Warnings only: shows
        each under its field, adds one inline "<action>" notice, and runs
        ``retry_with_confirm`` if the person agrees. Errors: shows each under its field, moves
        focus to the first and keeps everything typed. Issues whose field is not in ``fields``
        go in a form-level notice.
        """
        self.clear_notices()
        for field in fields.values():
            field.clear_messages()
        if result.ok:
            if result.undo is not None:
                undo = result.undo
                self.app.shell.offer_undo(result.message or undo.label, lambda: self._undone(undo))
            return True
        stray = self._place_issues(result.errors or result.warnings, fields, bool(result.errors))
        if result.errors:
            self._add_notice("error", stray)
            focus_first_error(fields.values())
            return False
        if stray:
            self._add_notice("warning", stray, "Save anyway", retry_with_confirm)
        else:
            self._add_notice("warning", [], "Save anyway", retry_with_confirm)
        return False

    def _place_issues(
        self, issues: Iterable[Issue], fields: dict[str, Field], is_error: bool
    ) -> list[str]:
        stray: list[str] = []
        for issue in issues:
            field = fields.get(issue.field)
            if field is None:
                stray.append(issue.message)
            elif is_error:
                field.set_error(issue.message)
            else:
                field.set_warning(issue.message)
        return stray

    def _add_notice(
        self,
        kind: str,
        messages: list[str],
        action: str = "",
        retry: Callable[[], object] | None = None,
    ) -> None:
        text = " ".join(messages) if messages else "Check the notes above, then save again."
        if not messages and kind == "error":
            return
        notice = Notice(kind, text, action)
        if retry is not None:
            notice.action_clicked.connect(lambda: self._confirm(retry))
        self.notice_box.addWidget(notice)

    def _confirm(self, retry: Callable[[], object]) -> None:
        self.clear_notices()
        retry()
