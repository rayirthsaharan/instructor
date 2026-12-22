"""The main window: navigation API, shortcuts, history, Ask overlay, chrome and Undo."""

from __future__ import annotations

from typing import Any

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from turnout.ui import theme
from turnout.ui.shell import MIN_HEIGHT, MIN_WIDTH, MenuItem, Page, Shell
from turnout.ui.widgets import Button, Label

ITEMS = [MenuItem(k, k.title()) for k in ("coverage", "people", "programs", "reports", "help")]


class Demo(Page):
    """A page that records what the shell tells it."""

    def __init__(self, title: str, topic: str = "", chrome: bool = True) -> None:
        super().__init__()
        self.title = title
        self.help_topic = topic
        self.show_chrome = chrome
        self.shown_with: list[dict[str, Any]] = []
        self.hidden = 0
        self.selected = 0
        self.button = Button("Act")

    def on_show(self, params: dict[str, Any]) -> None:
        self.shown_with.append(params)

    def on_hide(self) -> None:
        self.hidden += 1

    def top_actions(self) -> list[QWidget]:
        return [self.button]

    def snapshot(self) -> dict[str, Any]:
        return {**super().snapshot(), "selected": self.selected}


@pytest.fixture
def shell(qtbot) -> Shell:  # type: ignore[no-untyped-def]
    window = Shell()
    qtbot.addWidget(window)
    window.set_menu(ITEMS, "Rosa Delgado", "Coordinator")
    for item in ITEMS:
        window.register(item.key, Demo(item.label, item.key))
    window.register("kiosk", Demo("Check-in", chrome=False))
    window.register("new_shift", Demo("New shift"))
    window.pages = window._pages  # type: ignore[attr-defined]
    window.show()
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow, timeout=2000)
    window.go("coverage")
    return window


def _first_action(shell: Shell) -> QWidget | None:
    item = shell._actions.itemAt(0)
    return item.widget() if item is not None else None


def page(shell: Shell, key: str) -> Demo:
    result = shell._pages[key]
    assert isinstance(result, Demo)
    return result


def test_window_minimum_size(shell: Shell) -> None:
    assert (shell.minimumWidth(), shell.minimumHeight()) == (MIN_WIDTH, MIN_HEIGHT) == (1024, 680)


def test_go_shows_page_and_passes_params(shell: Shell) -> None:
    shell.go("people", person_id=3, tab="hours")
    assert shell.current_key == "people"
    assert page(shell, "people").shown_with[-1] == {"person_id": 3, "tab": "hours"}
    assert page(shell, "coverage").hidden == 1
    assert shell.windowTitle() == "People - Turnout"
    assert page(shell, "people").accessibleName() == "People"


def test_unknown_page_is_a_plain_error(shell: Shell) -> None:
    with pytest.raises(KeyError, match="nope"):
        shell.go("nope")


def test_back_returns_to_the_same_place(shell: Shell) -> None:
    coverage = page(shell, "coverage")
    coverage.selected = 3  # the coordinator had the fourth shift open
    shell.go("people")
    assert shell.can_go_back
    shell.back()
    assert shell.current_key == "coverage"
    assert coverage.shown_with[-1]["selected"] == 3
    assert not shell.can_go_back


def test_going_to_the_same_page_twice_does_not_stack_history(shell: Shell) -> None:
    shell.go("people")
    shell.go("people")
    shell.back()
    assert shell.current_key == "coverage" and not shell.can_go_back


def test_menu_highlights_current_page_or_its_menu_key(shell: Shell) -> None:
    assert shell._buttons["coverage"].isChecked()
    page(shell, "new_shift").menu_key = "programs"
    shell.go("new_shift")
    assert shell._buttons["programs"].isChecked() and not shell._buttons["coverage"].isChecked()


def test_menu_buttons_navigate_and_have_names(shell: Shell) -> None:
    button = shell._buttons["reports"]
    assert button.accessibleName() == "Reports"
    button.click()
    assert shell.current_key == "reports"


def test_ctrl_number_shortcuts_follow_menu_order(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    qtbot.keyClick(shell, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
    assert shell.current_key == "programs"
    qtbot.keyClick(shell, Qt.Key.Key_5, Qt.KeyboardModifier.ControlModifier)
    assert shell.current_key == "help"


def test_alt_left_goes_back(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    shell.go("people")
    qtbot.keyClick(shell, Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
    assert shell.current_key == "coverage"


def test_f1_asks_for_the_help_topic_of_the_page(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    shell.go("people")
    with qtbot.waitSignal(shell.help_requested) as blocker:
        qtbot.keyClick(shell, Qt.Key.Key_F1)
    assert blocker.args == ["people"]
    assert shell.current_key == "help"  # a registered Help page opens
    assert page(shell, "help").shown_with[-1] == {"topic": "people"}


def test_how_this_works_button_opens_help(shell: Shell) -> None:
    button = page(shell, "coverage").how_this_works_button()
    button.click()
    assert shell.current_key == "help"


def test_ctrl_k_opens_ask_and_escape_closes_it(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    qtbot.keyClick(shell, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    assert shell.ask.isVisible() and shell.ask.input.hasFocus()
    qtbot.keyClicks(shell.ask.input, "Who can drive")
    seen: list[str] = []
    shell.ask.submitted.connect(seen.append)
    qtbot.keyClick(shell.ask.input, Qt.Key.Key_Return)
    assert seen == ["Who can drive"]
    qtbot.keyClick(shell.ask.input, Qt.Key.Key_Escape)
    assert not shell.ask.isVisible()
    assert shell.ask.input.text() == "Who can drive"


def test_ask_field_opens_overlay_with_typed_letter(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    shell.ask_field.setFocus()
    qtbot.keyClick(shell.ask_field, Qt.Key.Key_W)
    assert shell.ask.isVisible() and shell.ask.input.text() == "w"
    assert (
        "Ctrl" in shell.ask_field.accessibleName() or "Control" in shell.ask_field.accessibleName()
    )


def test_ask_results_slot_and_clicking_outside_closes(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    shell.open_ask()
    shell.ask.set_results(Label("3 people can drive then", "h2"))
    assert shell.ask._scroll.isVisible()
    qtbot.mouseClick(
        shell.ask,
        Qt.MouseButton.LeftButton,
        pos=shell.ask.rect().bottomRight() - shell.ask.rect().topLeft() * 0,
    )
    assert not shell.ask.isVisible()
    shell.ask.set_results(None)


def test_going_to_a_page_closes_ask(shell: Shell) -> None:
    shell.open_ask()
    shell.go("people")
    assert not shell.ask.isVisible()


def test_kiosk_page_hides_menu_and_ask_and_ignores_shortcuts(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    shell.go("kiosk")
    assert shell._nav.isHidden() and shell._top.isHidden()
    shell.open_ask()
    assert not shell.ask.isVisible()
    qtbot.keyClick(shell, Qt.Key.Key_2, Qt.KeyboardModifier.ControlModifier)
    assert shell.current_key == "kiosk"
    shell.back()
    assert shell.current_key == "kiosk"  # leaving needs the coordinator password, not Back
    shell.go("coverage")
    assert not shell._nav.isHidden()


def test_actions_slot_follows_the_page(shell: Shell) -> None:
    assert _first_action(shell) is page(shell, "coverage").button
    shell.go("people")
    assert _first_action(shell) is page(shell, "people").button


def test_identity_block_is_clickable_and_named(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    assert shell.identity.accessibleName() == "Rosa Delgado, Coordinator. Open settings"
    with qtbot.waitSignal(shell.identity_clicked):
        shell.identity.click()
    with qtbot.waitSignal(shell.identity_clicked):
        qtbot.keyClick(shell.identity, Qt.Key.Key_Return)


def test_sample_line_slot(shell: Shell) -> None:
    shell.set_sample_line("Sample data, Mon April 12")
    assert shell._sample_slot.count() == 1
    shell.set_sample_line(None)
    assert shell._sample_slot.count() == 0


def test_undo_bar_is_hosted_in_the_window(shell: Shell, qtbot) -> None:  # type: ignore[no-untyped-def]
    undone: list[int] = []
    shell.offer_undo("Booked Daniel.", lambda: undone.append(1))
    assert shell.undo_bar.isVisible()
    central = shell.centralWidget()
    assert central is not None and shell.undo_bar.geometry().bottom() <= central.height()
    qtbot.keyClick(shell, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert undone == [1]


def test_tab_order_runs_menu_then_ask_then_actions_then_page(shell: Shell) -> None:
    order: list[QWidget] = []
    widget: QWidget = shell._buttons["coverage"]
    for _ in range(len(ITEMS) + 4):
        order.append(widget)
        following = widget.nextInFocusChain()
        assert following is not None
        widget = following
    names = [w.accessibleName() for w in order]
    assert names.index("Reports") < names.index("Rosa Delgado, Coordinator. Open settings")
    assert any(w is shell.ask_field for w in order)


def test_text_size_change_relayouts_the_menu_live(shell: Shell) -> None:
    before = shell._nav.width()
    theme.manager().configure(text_scale=1.5)
    assert shell._nav.width() > before
    assert shell._buttons["coverage"].sizeHint().height() >= 63
