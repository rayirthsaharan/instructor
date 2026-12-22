"""Screen: the base class of every Turnout screen that talks to the services."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from turnout.domain.issues import Issue
from turnout.services.app import AppContext
from turnout.services.results import Result
from turnout.services.volunteer_views import Session
from turnout.ui.shell import Page
from turnout.ui.widgets import Button, Checkbox, ChipSelect, Field, Notice, focus_first_error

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

    def mark_dirty(self) -> None:
        """Record that the form holds changes that are not saved yet."""
        self.dirty = True

    def watch_edits(self) -> None:
        """Mark the screen dirty when any input in it changes (call after building the form).

        Safe to call again after adding inputs. Loading values in ``on_show`` does not count:
        the shell clears the flag after ``on_show``.
        """
        for edit in self.findChildren(QLineEdit):
            if self._watched(edit):
                edit.textEdited.connect(lambda _t="": self.mark_dirty())
        for combo in self.findChildren(QComboBox):
            if self._watched(combo):
                combo.activated.connect(lambda _i=0: self.mark_dirty())
        for spin in self.findChildren(QSpinBox):
            if self._watched(spin):
                spin.valueChanged.connect(lambda _v=0: self.mark_dirty())
        for stamp in self.findChildren(QDateTimeEdit):
            if self._watched(stamp):
                stamp.dateTimeChanged.connect(lambda _v=None: self.mark_dirty())
        for chips in self.findChildren(ChipSelect):
            if self._watched(chips):
                chips.changed.connect(self.mark_dirty)
        for box in self.findChildren(Checkbox):
            if self._watched(box):
                box.toggled.connect(lambda _c=False: self.mark_dirty())

    def _watched(self, widget: QWidget) -> bool:
        """True the first time a widget is seen (so signals are connected once)."""
        if widget.property("edits_watched"):
            return False
        widget.setProperty("edits_watched", True)
        return True

    def ask_leave(self, leave: Callable[[], None]) -> None:
        """Offer "Leave without saving?" in the notice box instead of leaving at once."""
        self.offer(
            "warning",
            "Leave without saving? What you typed here will be lost.",
            "Leave without saving",
            leave,
        )

    def bind_enter(self, button: Button) -> None:
        """Pressing Enter in a single-line field presses ``button`` (when it is enabled)."""
        self._enter_button = button
        for edit in self.findChildren(QLineEdit):
            if edit.property("enter_bound") or edit.objectName().startswith("qt_"):
                continue
            edit.setProperty("enter_bound", True)
            edit.returnPressed.connect(self._press_enter_button)

    def _press_enter_button(self) -> None:
        button = getattr(self, "_enter_button", None)
        if button is not None and button.isEnabled() and button.isVisible():
            button.click()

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
            self.dirty = False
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
