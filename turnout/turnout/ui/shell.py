"""The main window: left menu, top bar with Ask, stacked pages, Undo bar and navigation.

Screens subclass ``Page`` and are registered with ``Shell.register``. They move around
with ``shell.go("people", person_id=3)``; Back returns to the same place in a list.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QPainter, QPaintEvent, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from turnout.ui import theme
from turnout.ui.shell_parts import AskField, AskOverlay, IdentityBlock, NavButton
from turnout.ui.widgets.buttons import Button
from turnout.ui.widgets.text import Label
from turnout.ui.widgets.undo import UndoBar

MIN_WIDTH, MIN_HEIGHT = 1024, 680
HISTORY_LIMIT = 50
APP_NAME = "Turnout"


@dataclass(frozen=True)
class MenuItem:
    """One entry of the left menu. ``key`` is the registered page it opens."""

    key: str
    label: str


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
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def on_show(self, params: dict[str, Any]) -> None:
        """Called every time the page is shown, with the parameters given to ``go``."""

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


class _NavPanel(QWidget):
    """The ink-colored menu column."""

    def paintEvent(self, event: QPaintEvent) -> None:
        """Fill with ink."""
        p = QPainter(self)
        p.fillRect(self.rect(), theme.current().color("ink"))
        p.end()


class _TopBar(QWidget):
    """White bar with a rule underneath; holds the Ask field and the page's actions."""

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the rule along the bottom."""
        t = theme.current()
        p = QPainter(self)
        p.fillRect(self.rect(), t.color("surface"))
        thick = 2 if t.high_contrast else 1
        p.fillRect(
            0,
            self.height() - thick,
            self.width(),
            thick,
            t.color("ink" if t.high_contrast else "line"),
        )
        p.end()


class Shell(QMainWindow):
    """Window with menu, top bar and pages. Create one, ``set_menu``, ``register`` pages, ``go``."""

    page_changed = Signal(str)
    help_requested = Signal(str)
    identity_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
        self.resize(MIN_WIDTH, MIN_HEIGHT)
        self._pages: dict[str, Page] = {}
        self._menu: list[MenuItem] = []
        self._buttons: dict[str, NavButton] = {}
        self._history: list[tuple[str, dict[str, Any]]] = []
        self._current: str | None = None
        self._action_widgets: list[QWidget] = []
        self._build()
        self._shortcuts: list[QShortcut] = []
        self._number_shortcuts: list[QShortcut] = []
        self._add_shortcut("Ctrl+K", self.open_ask)
        self._add_shortcut("F1", self._help_for_current)
        self._add_shortcut("Alt+Left", self.back)
        theme.manager().changed.connect(self._apply_metrics)
        self._apply_metrics()

    # ----- construction
    def _build(self) -> None:
        t = theme.current()
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._nav = _NavPanel()
        nav_col = QVBoxLayout(self._nav)
        nav_col.setContentsMargins(t.space(3), t.space(5), t.space(3), t.space(5))
        nav_col.setSpacing(t.space(1))
        self._brand = Label(APP_NAME, "brand", "white")
        self._brand.setContentsMargins(t.space(2.5), 0, t.space(2.5), t.space(4.5))
        self._brand.setAccessibleName(APP_NAME)
        nav_col.addWidget(self._brand)
        self._nav_items = QVBoxLayout()
        self._nav_items.setSpacing(t.space(1))
        nav_col.addLayout(self._nav_items)
        nav_col.addStretch(1)
        self._sample_slot = QVBoxLayout()
        nav_col.addLayout(self._sample_slot)
        self.identity = IdentityBlock()
        self.identity.clicked.connect(self.identity_clicked)
        nav_col.addWidget(self.identity)
        root.addWidget(self._nav)
        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        self._top = _TopBar()
        top_row = QHBoxLayout(self._top)
        top_row.setContentsMargins(t.space(6), t.space(3.5), t.space(6), t.space(3.5))
        top_row.setSpacing(t.space(3))
        self.ask_field = AskField()
        self.ask_field.activated.connect(self.open_ask)
        self.ask_field.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        top_row.addWidget(self.ask_field, 1)
        self._actions = QHBoxLayout()
        self._actions.setSpacing(t.space(3))
        top_row.addLayout(self._actions)
        main.addWidget(self._top)
        self._stack = QStackedWidget()
        main.addWidget(self._stack, 1)
        root.addLayout(main, 1)
        self.ask = AskOverlay(central)
        self.undo_bar = UndoBar(central)
        self.set_ask_placeholder("Ask about your volunteers, or how to do something")

    def _add_shortcut(self, keys: str, slot: Callable[[], None]) -> None:
        shortcut = QShortcut(QKeySequence(keys), self)
        shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        shortcut.activated.connect(slot)
        self._shortcuts.append(shortcut)

    def _apply_metrics(self) -> None:
        self._nav.setFixedWidth(theme.current().nav_w)
        self._place_undo()

    # ----- configuration
    def set_menu(
        self, items: Sequence[MenuItem], name: str, role: str, action: str = "Open settings"
    ) -> None:
        """Set the menu entries and the identity block. Ctrl+1..9 open the entries in order."""
        for button in self._buttons.values():
            button.deleteLater()
        self._buttons.clear()
        self._menu = list(items)
        for item in self._menu:
            button = NavButton(item.key, item.label)
            button.clicked.connect(lambda _=False, k=item.key: self.go(k))
            self._nav_items.addWidget(button)
            self._buttons[item.key] = button
        self.identity.set_identity(name, role, action)
        self._rebuild_number_shortcuts()
        self._sync_menu()
        self._fix_tab_order()

    def _fix_tab_order(self) -> None:
        """Tab goes menu, identity, Ask, page actions, then the page (the visual order)."""
        chain: list[QWidget] = [
            *self._buttons.values(),
            self.identity,
            self.ask_field,
            *self._action_widgets,
        ]
        for first, second in zip(chain, chain[1:], strict=False):
            QWidget.setTabOrder(first, second)
        page = self.current_page()
        if page is not None:
            QWidget.setTabOrder(chain[-1], page.focus_target())

    def _rebuild_number_shortcuts(self) -> None:
        for shortcut in self._number_shortcuts:
            shortcut.deleteLater()
        self._number_shortcuts = []
        for i, item in enumerate(self._menu[:9], start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{i}"), self)
            shortcut.activated.connect(lambda k=item.key: self._menu_shortcut(k))
            self._number_shortcuts.append(shortcut)

    def _menu_shortcut(self, key: str) -> None:
        page = self.current_page()
        if page is None or page.show_chrome:
            self.go(key)

    def set_ask_placeholder(self, text: str) -> None:
        """Change the prompt in the Ask box (volunteers see a different one)."""
        self.ask_field.set_placeholder(text)

    def set_sample_widget(self, widget: QWidget | None) -> None:
        """Put a widget above the identity block (the "Sample data" line), or remove it."""
        while self._sample_slot.count():
            item = self._sample_slot.takeAt(0)
            old = item.widget() if item is not None else None
            if old is not None:
                old.hide()
                old.setParent(None)
                old.deleteLater()
        if widget is not None:
            self._sample_slot.addWidget(widget)

    def set_sample_line(self, text: str | None, on_click: Callable[[], None] | None = None) -> None:
        """Show a quiet one-line note such as "Sample data, Mon April 12"; None removes it."""
        if text is None:
            self.set_sample_widget(None)
            return
        t = theme.current()
        label = Label(text, "caption", "nav", wrap=True)
        label.setContentsMargins(t.space(2.5), 0, t.space(2.5), t.space(2))
        self.set_sample_widget(label)
        if on_click is not None:
            label.setCursor(Qt.CursorShape.PointingHandCursor)

    # ----- pages and navigation
    def register(self, key: str, page: Page) -> None:
        """Add a page under ``key``. Keys are what ``go`` and menu items refer to."""
        page.shell = self
        page.key = key
        self._pages[key] = page
        self._stack.addWidget(page)

    def unregister(self, key: str) -> None:
        """Remove and delete a page (used when the data behind every page is replaced)."""
        page = self._pages.pop(key, None)
        if page is None:
            return
        if self._current == key:
            self._current = None
        self._history = [entry for entry in self._history if entry[0] != key]
        self._stack.removeWidget(page)
        page.deleteLater()

    def current_page(self) -> Page | None:
        """The page on screen, or None before the first ``go``."""
        return self._pages.get(self._current) if self._current else None

    @property
    def current_key(self) -> str | None:
        """Key of the page on screen."""
        return self._current

    @property
    def can_go_back(self) -> bool:
        """True when Back has somewhere to go."""
        return bool(self._history)

    def go(self, key: str, **params: Any) -> None:
        """Show page ``key`` and call its ``on_show(params)``. The old page joins Back history."""
        if key not in self._pages:
            raise KeyError(f"No page is registered as {key!r}")
        old = self.current_page()
        if old is not None and self._current is not None:
            if old.key == key and old._last_params == params:
                return
            self._history.append((self._current, old.snapshot()))
            del self._history[:-HISTORY_LIMIT]
        self._show(key, params)

    def back(self) -> None:
        """Return to the previous page, restored the way it was left."""
        page = self.current_page()
        if page is not None and not page.show_chrome:
            return  # the check-in screen has no Back; leaving needs the coordinator password
        if not self._history:
            return
        key, params = self._history.pop()
        self._show(key, params)

    def clear_history(self) -> None:
        """Forget Back history (after signing out, for example)."""
        self._history.clear()

    def _show(self, key: str, params: dict[str, Any]) -> None:
        self.ask.close_overlay()
        old = self.current_page()
        if old is not None:
            old.on_hide()
        page = self._pages[key]
        page._last_params = dict(params)
        self._current = key
        self._stack.setCurrentWidget(page)
        page.on_show(dict(params))
        self._set_chrome(page)
        self._sync_menu()
        self._set_actions(page.top_actions())
        self._fix_tab_order()
        self.refresh_title()
        page.focus_target().setFocus(Qt.FocusReason.OtherFocusReason)
        self.page_changed.emit(key)

    def _set_chrome(self, page: Page) -> None:
        self._nav.setVisible(page.show_chrome)
        self._top.setVisible(page.show_chrome)

    def _sync_menu(self) -> None:
        page = self.current_page()
        active = (page.menu_key or page.key) if page is not None else None
        for key, button in self._buttons.items():
            button.setChecked(key == active)

    def _set_actions(self, widgets: list[QWidget]) -> None:
        while self._actions.count():
            item = self._actions.takeAt(0)
            old = item.widget() if item is not None else None
            if old is not None:
                old.setParent(None)
        self._action_widgets = widgets
        for widget in widgets:
            self._actions.addWidget(widget)
            widget.show()

    def refresh_title(self) -> None:
        """Update the window title and the page's accessible name."""
        page = self.current_page()
        if page is None:
            self.setWindowTitle(APP_NAME)
            return
        self.setWindowTitle(f"{page.title} - {APP_NAME}" if page.title else APP_NAME)
        page.setAccessibleName(page.title)

    # ----- help, ask, undo
    def show_help(self, topic: str) -> None:
        """Open the help article for ``topic`` (the Help page if one is registered)."""
        self.help_requested.emit(topic)
        if "help" in self._pages and self._current != "help":
            self.go("help", topic=topic)

    def _help_for_current(self) -> None:
        page = self.current_page()
        if page is not None and page.show_chrome:
            self.show_help(page.help_topic)

    def open_ask(self, initial_text: str = "") -> None:
        """Open the Ask overlay (Ctrl+K). Not available on the check-in screen."""
        page = self.current_page()
        if page is not None and not page.show_chrome:
            return
        self.ask.open(initial_text if isinstance(initial_text, str) else "")

    def offer_undo(self, message: str, undo: Callable[[], None]) -> None:
        """Show the Undo bar: "Booked Daniel for Saturday distribution" with an Undo button."""
        self._place_undo()
        self.undo_bar.offer(message, undo)

    def _place_undo(self) -> None:
        central = self.centralWidget()
        if central is None:
            return
        t = theme.current()
        left = self._nav.width() if self._nav.isVisible() else 0
        width = min(t.s(640), central.width() - left - t.space(12))
        self.undo_bar.setFixedWidth(max(200, width))
        self.undo_bar.adjustSize()
        x = left + (central.width() - left - self.undo_bar.width()) // 2
        self.undo_bar.move(x, central.height() - self.undo_bar.height() - t.space(5))

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Keep overlays placed."""
        super().resizeEvent(event)
        central = self.centralWidget()
        if central is not None:
            self.ask.setGeometry(central.rect())
        self._place_undo()
