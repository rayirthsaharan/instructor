"""Help: searchable articles, a "Show me" button on each step, and the prompt page."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from shiboken6 import isValid

from turnout.help.articles import find_article, search
from turnout.help.model import Article
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.help_parts import ArticleItem, ArticleView
from turnout.ui.pages.volunteer_common import clear_layout
from turnout.ui.widgets import EmptyState, Label, ScrollPage, SearchBox

DEFAULT_ARTICLE = {"coordinator": "getting_started", "volunteer": "find_a_shift"}


class HelpScreen(Screen):
    """Lists the articles this role may read and shows the chosen one."""

    title = "Help"
    help_topic = "using_help"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._key = ""
        self._connected = False
        self.items: dict[str, ArticleItem] = {}
        t = theme.current()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_list())
        right = ScrollPage()
        self.body_scroll = right
        right.content.addLayout(self.notice_box)
        self.view = ArticleView()
        self.view.open_screen.connect(self.open_screen)
        right.content.addWidget(self.view, 1)
        right.content.setSpacing(t.space(3))
        outer.addWidget(right, 1)

    def _build_list(self) -> QWidget:
        t = theme.current()
        pane = QWidget()
        pane.setFixedWidth(t.s(256))
        theme.manager().changed.connect(
            lambda: pane.setFixedWidth(theme.current().s(256)) if isValid(pane) else None
        )
        column = QVBoxLayout(pane)
        column.setContentsMargins(0, 0, 0, 0)
        scroll = ScrollPage()
        scroll.content.setContentsMargins(t.space(4), t.space(5), t.space(4), t.space(5))
        scroll.content.setSpacing(t.space(3))
        column.addWidget(scroll)
        scroll.content.addWidget(Label("Help", "h2"))
        self.search_box = SearchBox("Search help", "Search help")
        self.search_box.textChanged.connect(self._filter)
        self.search_box.returnPressed.connect(self._open_first)
        scroll.content.addWidget(self.search_box)
        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(0)
        scroll.content.addLayout(self.list_layout)
        scroll.content.addStretch(1)
        return pane

    # ----- page protocol
    def focus_target(self) -> QWidget:
        """The search box, so typing starts a search at once."""
        return self.search_box

    def snapshot(self) -> dict[str, Any]:
        """The open article and the search words."""
        return {"topic": self._key, "query": self.search_box.text()}

    def on_show(self, params: dict[str, Any]) -> None:
        """Show the article named by ``topic`` (or the first one for this role)."""
        if not self._connected and self.app.shell is not None:
            self.app.shell.help_requested.connect(self._on_help_requested)
            self._connected = True
        self.clear_notices()
        self.search_box.blockSignals(True)
        self.search_box.setText(str(params.get("query", "")))
        self.search_box.blockSignals(False)
        self._rebuild_list()
        topic = str(params.get("topic") or "")
        article = find_article(topic, self.role) or find_article(
            DEFAULT_ARTICLE[self.role], self.role
        )
        if article is not None:
            self.show_article(article)

    def _on_help_requested(self, topic: str) -> None:
        """F1 and How this works on this page open the article they name."""
        shell = self.app.shell
        if shell is not None and shell.current_key == self.key:
            article = find_article(topic, self.role)
            if article is not None:
                self.show_article(article)

    # ----- the list and the article
    @property
    def role(self) -> str:
        """Coordinator or volunteer. Anyone not signed in is treated as a volunteer."""
        session = self.session
        return "coordinator" if session is not None and session.is_coordinator else "volunteer"

    def _rebuild_list(self) -> None:
        clear_layout(self.list_layout)
        self.items = {}
        found = search(self.search_box.text(), self.role)
        if not found:
            self.list_layout.addWidget(
                EmptyState(
                    "No article matches",
                    f"Nothing matches \u201c{self.search_box.text().strip()}\u201d. "
                    "Try another word, or clear the search to see every article.",
                )
            )
            return
        for article in found:
            item = ArticleItem(article.key, article.title)
            item.clicked.connect(lambda _=False, a=article: self.show_article(a))
            item.setChecked(article.key == self._key)
            self.items[article.key] = item
            self.list_layout.addWidget(item)

    def _filter(self) -> None:
        self._rebuild_list()

    def _open_first(self) -> None:
        found = search(self.search_box.text(), self.role)
        if found:
            self.show_article(found[0])
            self.view.setFocus()

    def show_article(self, article: Article) -> None:
        """Show ``article`` on the right and mark it in the list."""
        self._key = article.key
        for key, item in self.items.items():
            item.setChecked(key == article.key)
        self.view.show_article(article)
        self.body_scroll.verticalScrollBar().setValue(0)

    def open_screen(self, screen: str) -> None:
        """A Show me or Open button: go to the screen. Volunteer sign-in signs out first."""
        if screen == "volunteer_sign_in":
            self.app.sign_out()
        elif screen in visible_screens(self.role):
            self.go(screen)


def visible_screens(role: str) -> set[str]:
    """Screens a role may be sent to from Help."""
    common = {"help", "settings"}
    if role == "coordinator":
        return common | {"coverage", "people", "programs", "reports", "shift_form"}
    return {"find_a_shift", "my_schedule", "my_hours", "help"}
