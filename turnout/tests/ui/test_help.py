"""Help: articles by role, search, Show me, the prompt page and F1 topics."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from turnout.help.articles import ALL_ARTICLES, find_article, search, visible_to
from turnout.help.prompt import PROMPT_ROWS
from turnout.help.reference_articles import SHORTCUTS
from turnout.services.app import AppContext, DataPaths
from turnout.services.help_topics import TOPICS
from turnout.ui.app import TurnoutApp
from turnout.ui.pages import PAGES
from turnout.ui.pages.help import HelpScreen
from turnout.ui.widgets import Button, DataTable

PROMPT_PHRASES = (
    "recruit", "organize", "manage volunteers", "coordinate volunteers",
    "manage service opportunities", "maintain records", "monitor participation",
    "needs of volunteers", "needs of organization leaders",
)  # fmt: skip


def open_help(app: TurnoutApp, topic: str = "") -> HelpScreen:
    """Open Help on a topic and return the page."""
    app.shell.go("help", topic=topic)
    page = app.shell.current_page()
    assert isinstance(page, HelpScreen)
    return page


def test_article_keys_are_unique_and_every_step_screen_exists() -> None:
    keys = [a.key for a in ALL_ARTICLES]
    assert len(keys) == len(set(keys))
    for article in ALL_ARTICLES:
        assert article.summary and article.title
        for step in article.steps:
            assert not step.screen or step.screen in PAGES


def test_every_ask_help_topic_screen_has_an_article() -> None:
    for topic in TOPICS:
        assert any(a.screen == topic.screen for a in visible_to("coordinator")) or (
            any(a.screen == topic.screen for a in visible_to("volunteer"))
        ), topic.screen


def test_every_screen_help_topic_finds_an_article() -> None:
    topics = [
        "coverage", "people", "programs", "reports", "settings", "new-shift", "check-in",
        "close-shift", "signing-in", "getting-started", "using_help",
    ]  # fmt: skip
    for topic in topics:
        assert find_article(topic, "coordinator") is not None, topic
    for topic in ("find_a_shift", "my_schedule", "my_hours", "using_help", "keyboard"):
        assert find_article(topic, "volunteer") is not None, topic


def test_a_volunteer_sees_only_volunteer_and_shared_articles() -> None:
    volunteer = {a.key for a in visible_to("volunteer")}
    assert {"find_a_shift", "my_schedule", "my_hours", "keyboard", "credits"} <= volunteer
    assert not volunteer & {"reports", "settings", "prompt", "people", "coverage"}
    assert find_article("reports", "volunteer") is None


def test_search_matches_every_word_and_ranks_titles_first() -> None:
    assert [a.key for a in search("backup", "coordinator")][0] == "settings"
    assert search("zzzz", "coordinator") == ()
    assert search("", "coordinator") == visible_to("coordinator")
    assert search("backup", "volunteer") == ()


def test_every_task_has_an_article_with_short_numbered_steps() -> None:
    for article in ALL_ARTICLES:
        if article.key in {"prompt", "keyboard", "credits"}:
            continue
        assert 1 <= len(article.steps) <= 6, article.key


def test_the_prompt_page_quotes_each_phrase_and_each_button_opens_its_screen(
    app: TurnoutApp,
) -> None:
    covered = " ".join(row.phrase.lower() for row in PROMPT_ROWS)
    for phrase in PROMPT_PHRASES:
        words = phrase.split()
        assert all(w in covered for w in words), phrase
    page = open_help(app, "prompt")
    buttons = [b for b in page.view.findChildren(Button) if b.text().startswith("Open ")]
    assert len(buttons) == sum(1 for r in PROMPT_ROWS if r.screen != "volunteer_sign_in")
    reports = next(b for b in buttons if b.text() == "Open Reports")
    reports.click()
    assert app.shell.current_key == "reports"


def test_the_volunteer_sign_in_button_signs_out(app: TurnoutApp) -> None:
    page = open_help(app, "prompt")
    button = next(b for b in page.view.findChildren(Button) if "volunteer sign-in" in b.text())
    button.click()
    assert app.session is None and app.shell.current_key == "sign_in"


def test_show_me_opens_the_screen_for_that_step(app: TurnoutApp) -> None:
    page = open_help(app, "reports")
    show_me = [b for b in page.view.findChildren(Button) if b.text() == "Show me"]
    assert show_me
    show_me[0].click()
    assert app.shell.current_key == "reports"


def test_typing_in_search_filters_the_list_and_enter_opens_the_first(app: TurnoutApp) -> None:
    page = open_help(app)
    page.search_box.setText("export")
    assert "reports" in page.items and "settings" not in page.items
    QTest.keyClick(page.search_box, Qt.Key.Key_Return)
    assert page.view.accessibleName() == find_article("reports", "coordinator").title  # type: ignore[union-attr]


def test_a_search_with_no_match_says_so(app: TurnoutApp) -> None:
    page = open_help(app)
    page.search_box.setText("zzzz")
    assert not page.items
    assert page.list_layout.count() == 1


def test_f1_on_a_screen_opens_its_article(app: TurnoutApp) -> None:
    app.ensure_page("help")  # the app builds screens on first use; F1 needs Help to exist
    app.shell.go("settings")
    app.shell.show_help(app.shell.current_page().help_topic)  # type: ignore[union-attr]
    page = app.shell.current_page()
    assert isinstance(page, HelpScreen)
    assert page.view.accessibleName() == find_article("settings", "coordinator").title  # type: ignore[union-attr]


def test_the_help_page_has_no_how_this_works_link(app: TurnoutApp) -> None:
    page = open_help(app)
    assert not [b for b in page.findChildren(Button) if b.text() == "How this works"]


def test_a_volunteer_cannot_open_a_coordinator_article_by_topic(
    qtbot,
    home: Path,  # type: ignore[no-untyped-def]
) -> None:
    ctx = AppContext.open_sample(DataPaths(home))
    app = TurnoutApp(ctx, DataPaths(home))
    qtbot.addWidget(app.shell)
    session = ctx.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert session is not None
    app.sign_in(session)
    page = open_help(app, "reports")
    assert page.view.accessibleName() == "Find and sign up for a shift"
    assert "reports" not in page.items
    app.close()


def test_keyboard_and_credits_articles_show_a_table(app: TurnoutApp) -> None:
    page = open_help(app, "keyboard")
    (table,) = page.view.findChildren(DataTable)
    assert table.row_count() == len(SHORTCUTS)
    page = open_help(app, "credits")
    (table,) = page.view.findChildren(DataTable)
    assert any("Atkinson" in table.cell_text(row, 0) for row in range(table.row_count()))
