"""Settings: save, weights total, accessibility applies live, password, backups, sample data."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from turnout.domain.matching import Weights
from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.pages.settings import SettingsScreen


def open_settings(app: TurnoutApp) -> SettingsScreen:
    """Go to Settings and return the page."""
    app.shell.go("settings")
    page = app.shell.current_page()
    assert isinstance(page, SettingsScreen)
    return page


def test_shows_the_saved_values(app: TurnoutApp) -> None:
    page = open_settings(app)
    assert page.org_input.text() == "Riverbend Community Services"
    assert page.value_input.text() == "36.14"
    assert page.weights_panel.total_value() == 100


def test_save_changes_organization_value_and_source(app: TurnoutApp) -> None:
    page = open_settings(app)
    page.org_input.setText("River Pantry")
    page.value_input.setText("40")
    page.source_input.setText("Our own estimate")
    page.save_button.click()
    saved = app.ctx.settings.get()
    assert (saved.org_name, saved.hourly_value, saved.value_source) == (
        "River Pantry",
        40.0,
        "Our own estimate",
    )
    assert "Settings saved" in page.notice_box.itemAt(0).widget().accessibleName()


def test_a_bad_value_shows_the_error_under_its_field_and_saves_nothing(app: TurnoutApp) -> None:
    page = open_settings(app)
    page.org_input.setText("Changed name")
    page.value_input.setText("free")
    page.save_button.click()
    assert page.value_field.error()
    assert app.ctx.settings.get().org_name == "Riverbend Community Services"


def test_weights_show_a_live_total_and_must_reach_100_to_save(app: TurnoutApp) -> None:
    page = open_settings(app)
    panel = page.weights_panel
    panel.inputs["skills"].setValue(45)
    assert "Total: 110 of 100" in panel.total.text() and "10 too many" in panel.total.text()
    page.save_button.click()
    assert app.ctx.settings.get().weights == Weights()
    assert page.notice_box.count() == 1  # the service's plain message, not a crash
    panel.inputs["rest"].setValue(5)
    assert "Total: 100 of 100" in panel.total.text()
    page.save_button.click()
    assert app.ctx.settings.get().weights.skills == 45


def test_reset_puts_the_default_weights_back(app: TurnoutApp) -> None:
    page = open_settings(app)
    page.weights_panel.inputs["area"].setValue(0)
    page.weights_panel.reset.click()
    assert page.weights_panel.weights() == Weights()


def test_accessibility_changes_apply_at_once_and_are_saved(app: TurnoutApp, qtbot) -> None:  # type: ignore[no-untyped-def]
    page = open_settings(app)
    page.access.sizes.chip("150").click()
    assert theme.current().text_scale == 1.5
    assert app.ctx.settings.get().text_size == 150
    qtbot.waitUntil(lambda: page.access.sizes.selected() == ["150"])
    page.access.contrast.click()
    assert theme.current().high_contrast
    assert app.ctx.settings.get().theme == "high_contrast"
    qtbot.waitUntil(lambda: page.access.contrast.isChecked())
    page.access.motion.click()
    assert app.ctx.settings.get().reduced_motion is True
    assert theme.current().reduced_motion


def test_a_text_size_cannot_be_switched_off(app: TurnoutApp) -> None:
    page = open_settings(app)
    page.access.sizes.chip("100").click()  # clicking the chosen size again must keep it chosen
    assert page.access.sizes.selected() == ["100"]


def test_change_password_checks_both_boxes_and_the_old_password(app: TurnoutApp) -> None:
    page = open_settings(app)
    panel = page.password_panel
    panel.old.setText("riverbend")
    panel.new.setText("newpass1")
    panel.again.setText("different")
    panel.button.click()
    assert "different" in panel.fields["again"].error()
    panel.again.setText("newpass1")
    panel.old.setText("wrong")
    panel.button.click()
    assert panel.fields["old_password"].error()
    panel.old.setText("riverbend")
    panel.button.click()
    assert app.ctx.accounts.verify_coordinator_password("newpass1")
    assert panel.old.text() == ""


def test_sample_data_has_no_backups_panel(app: TurnoutApp) -> None:
    page = open_settings(app)
    assert not hasattr(page, "backups_panel")


def test_back_up_now_lists_the_copy_and_restore_asks_once(app: TurnoutApp) -> None:
    app.ctx.backups.sample = False  # (and mode below)
    app.ctx.mode = "real"  # backups are only offered for the organization's own data
    page = open_settings(app)
    page.backups_panel.now_button.click()
    assert len(page.backups_panel.restore_buttons) == 1
    page.org_input.setText("Kept after restore?")
    page.save_button.click()
    page.backups_panel.restore_buttons[0].click()
    warning = page.notice_box.itemAt(0).widget()
    assert warning.kind == "warning" and warning.button is not None
    assert app.ctx.settings.get().org_name == "Kept after restore?"  # nothing yet
    warning.button.click()
    assert app.ctx.settings.get().org_name == "Riverbend Community Services"
    assert page.org_input.text() == "Riverbend Community Services"


def test_sign_out_returns_to_sign_in(app: TurnoutApp) -> None:
    page = open_settings(app)
    page.holder.findChildren(type(page.save_button))
    sign_out = next(b for b in page.findChildren(type(page.save_button)) if b.text() == "Sign out")
    sign_out.click()
    assert app.session is None and app.shell.current_key == "sign_in"


def test_reset_sample_data_rebuilds_the_sample(app: TurnoutApp) -> None:
    page = open_settings(app)
    app.ctx.move_sample_day(app.ctx.clock.today().replace(day=20))
    button = next(
        b for b in page.findChildren(type(page.save_button)) if b.text() == "Reset sample data"
    )
    button.click()
    assert app.ctx.clock.today().day == 12
    assert app.shell.current_key == "sign_in"


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_no_clipped_labels_at_two_text_sizes(app: TurnoutApp, scale: float) -> None:
    from test_ui_gallery import clipped_labels

    theme.manager().configure("standard", scale, False)
    page = open_settings(app)
    for _ in range(4):  # let the page lay itself out
        QApplication.processEvents()
    assert clipped_labels(page) == []


def test_save_sends_only_what_changed(app: TurnoutApp) -> None:
    page = open_settings(app)
    page.save_button.click()
    assert "Nothing has changed" in page.notice_box.itemAt(0).widget().accessibleName()
    page.value_input.setText("41")
    page.save_button.click()
    saved = app.ctx.settings.get()
    assert saved.hourly_value == 41.0 and saved.weights == Weights()


def test_leaving_with_unsaved_changes_asks_and_saving_clears_it(app: TurnoutApp) -> None:
    page = open_settings(app)
    assert not page.dirty
    page.access.sizes.chip("125").click()  # applies at once, so it is not an unsaved change
    assert not page.dirty
    page.org_input.textEdited.emit("River Pantry")
    assert page.dirty
    page.value_input.setText("40")
    page.save_button.click()
    assert not page.dirty


def test_restore_works_on_real_data_and_the_safety_copy_can_be_restored_back(
    qtbot,
    tmp_path,  # type: ignore[no-untyped-def]
) -> None:
    from turnout.services.app import AppContext, DataPaths

    paths = DataPaths(tmp_path / "real")
    ctx = AppContext.open_real(paths)
    made = ctx.create_organization("River Pantry", "Rosa Delgado", "correct horse 9")
    assert made.ok and made.value is not None
    turnout = TurnoutApp(ctx, paths)
    qtbot.addWidget(turnout.shell)
    turnout.shell.resize(1024, 680)
    turnout.shell.show()
    turnout.sign_in(made.value)
    page = open_settings(turnout)
    assert page.backups_panel is not None
    page.backups_panel.now_button.click()
    page.org_input.setText("Changed Pantry")
    page.save_button.click()
    page.backups_panel.restore_buttons[-1].click()
    page.notice_box.itemAt(0).widget().button.click()
    assert turnout.ctx.settings.get().org_name == "River Pantry"
    labels = [b.label for b in turnout.ctx.backups.list()]
    assert labels[0] == "Before the last restore"
    turnout.close()
