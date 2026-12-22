"""Page: the base class of every screen the Shell can show."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from turnout.ui.widgets.buttons import Button

if TYPE_CHECKING:
    from turnout.ui.shell import Shell


class Page(QWidget):
    """Base class for every screen.

    Override ``on_show`` to load data each time the page appears. ``title`` names the
    page in the window title and to screen readers; ``help_topic`` is the article F1 and
    "How this works" open; ``top_actions`` returns the buttons for the top bar.
    """

    title = ""
    help_topic = ""
    menu_key: str | None = None  # highlight another menu item, e.g. New shift lives under Programs
    show_chrome = True  # False hides the menu and Ask (the check-in screen)

    def __init__(self) -> None:
        super().__init__()
        self.shell: Shell | None = None
        self.key = ""
        self._last_params: dict[str, Any] = {}
        self.dirty = False  # True while a form holds changes that are not saved
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def on_show(self, params: dict[str, Any]) -> None:
        """Called every time the page is shown, with the parameters given to ``go``."""

    def ask_leave(self, leave: Callable[[], None]) -> None:
        """Called when the person tries to move away while ``dirty``. Default: just leave.

        Screens that opt in show "Leave without saving?" and call ``leave`` if they agree.
        """
        leave()

    def on_hide(self) -> None:
        """Called when another page replaces this one."""

    def top_actions(self) -> list[QWidget]:
        """Buttons for the top bar, left to right. Called each time the page is shown."""
        return []

    def snapshot(self) -> dict[str, Any]:
        """Parameters that bring this page back the way it was (selection, filters).

        Back passes them to ``on_show``. The default is the parameters it was shown with.
        """
        return dict(self._last_params)

    def focus_target(self) -> QWidget:
        """The widget that gets keyboard focus when the page opens (default: the page)."""
        return self

    def set_title(self, title: str) -> None:
        """Change the title, for example to a shift's name."""
        self.title = title
        if self.shell is not None and self.shell.current_page() is self:
            self.shell.refresh_title()

    def go(self, key: str, **params: Any) -> None:
        """Open another page."""
        if self.shell is not None:
            self.shell.go(key, **params)

    def how_this_works_button(self) -> Button:
        """A link button that opens this screen's help article."""
        button = Button("How this works", "link")
        button.clicked.connect(
            lambda: self.shell.show_help(self.help_topic) if self.shell else None
        )
        return button
