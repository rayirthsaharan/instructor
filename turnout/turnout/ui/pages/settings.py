"""Settings: organization, match weights, value of a volunteer hour, Accessibility, backups."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.formatting import format_date
from turnout.services.backups import BackupInfo
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.settings_account import AccountPanel, PasswordPanel, SamplePanel
from turnout.ui.pages.settings_backups import BackupsPanel
from turnout.ui.pages.settings_parts import AccessibilityPanel, WeightsPanel
from turnout.ui.widgets import (
    Button,
    Field,
    Label,
    Notice,
    NumberInput,
    ScrollPage,
    SectionCard,
    TextInput,
)

CARD_WIDTH = 680


class SettingsScreen(Screen):
    """One page of panels. Accessibility changes apply at once; the rest save with one button."""

    title = "Settings"
    help_topic = "settings"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.body_scroll = ScrollPage()
        outer.addWidget(self.body_scroll)
        head = QHBoxLayout()
        head.addWidget(Label("Settings", "h1"), 1)
        head.addWidget(self.how_this_works_button(), 0, Qt.AlignmentFlag.AlignTop)
        self.body_scroll.content.addLayout(head)
        self.body_scroll.content.addLayout(self.notice_box)
        self.holder = QWidget()
        self.body_scroll.content.addWidget(self.holder)
        self.body_scroll.content.addStretch(1)
        self.save_button = Button("Save settings", "primary")
        self.save_button.clicked.connect(self.save)
        self._pending: BackupInfo | None = None

    # ----- page protocol
    def top_actions(self) -> list[QWidget]:
        """Save settings, for coordinators only."""
        return [self.save_button] if self._is_coordinator() else []

    def focus_target(self) -> QWidget:
        """The first box on the page."""
        return self.org_input if self._is_coordinator() else self.access.sizes

    def on_show(self, params: dict[str, Any]) -> None:
        """Load the current settings into fresh panels."""
        self.clear_notices()
        self._build()

    def _is_coordinator(self) -> bool:
        return self.session is not None and self.session.is_coordinator

    # ----- building
    def _build(self) -> None:
        t = theme.current()
        old = self.holder
        self.holder = QWidget()
        column = QVBoxLayout(self.holder)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(t.space(4))
        current = self.ctx.settings.get()
        self.access = AccessibilityPanel(current, self._appearance_changed)
        if self._is_coordinator():
            self._build_coordinator_panels(column, current)
        else:
            self._add(column, self.access)
        self._add(column, self._account_panel())
        self.body_scroll.content.replaceWidget(old, self.holder)
        old.deleteLater()
        self.holder.show()
        self._watch_form_edits()

    def _watch_form_edits(self) -> None:
        """Ask before leaving with unsaved organization, weight or value changes.

        Accessibility, password and backup controls act at once, so they are not watched.
        """
        if not self._is_coordinator():
            return
        for name in ("access", "password_panel", "backups_panel"):
            panel = getattr(self, name, None)
            if panel is None:
                continue
            for child in [panel, *panel.findChildren(QWidget)]:
                child.setProperty("edits_watched", True)
        self.watch_edits()
        self.dirty = False  # a rebuild shows the saved values again

    def _add(self, column: QVBoxLayout, card: QWidget) -> None:
        card.setMaximumWidth(theme.current().s(CARD_WIDTH))
        column.addWidget(card)

    def _build_coordinator_panels(self, column: QVBoxLayout, current: Any) -> None:
        card = SectionCard("Organization")
        self.org_input = TextInput()
        self.org_input.setText(current.org_name)
        self.org_input.setCursorPosition(0)
        self.age_input = NumberInput(0, 99, current.min_age)
        self.org_field = Field("Organization name", self.org_input)
        self.age_field = Field(
            "Minimum age for volunteers", self.age_input, hint="Used when a shift sets no age."
        )
        card.body.addWidget(self.org_field)
        card.body.addWidget(self.age_field)
        self._add(column, card)
        self.weights_panel = WeightsPanel()
        self.weights_panel.set_weights(current.weights)
        self._add(column, self.weights_panel)
        value = SectionCard("Value of a volunteer hour")
        self.value_input = TextInput()
        self.value_input.setText(f"{current.hourly_value:.2f}")
        self.value_input.setCursorPosition(0)
        self.source_input = TextInput()
        self.source_input.setText(current.value_source)
        self.source_input.setCursorPosition(0)
        self.value_field = Field("Dollars per hour", self.value_input)
        self.source_field = Field("Where the number comes from", self.source_input)
        value.body.addWidget(self.value_field)
        value.body.addWidget(self.source_field)
        self._add(column, value)
        self._add(column, self.access)
        self.password_panel = PasswordPanel(self._change_password)
        self._add(column, self.password_panel)
        if self.ctx.is_sample:
            note = SectionCard("Backups")
            note.body.addWidget(Label(self.ctx.backups.unavailable_reason, wrap=True))
            self._add(column, note)
        else:
            self.backups_panel = BackupsPanel(self._back_up_now, self._ask_restore)
            self.backups_panel.show_backups(self.ctx.backups.list())
            self._add(column, self.backups_panel)
        self._add(
            column,
            SamplePanel(
                self.ctx.is_sample,
                format_date(self.ctx.clock.today()),
                self._reset_sample,
                self._open_sample,
            ),
        )

    def _account_panel(self) -> AccountPanel:
        session = self.session
        name = session.name if session else ""
        role = "coordinator" if self._is_coordinator() else "volunteer"
        return AccountPanel(name, role, self.ctx.mode, self.app.paths.home, self._sign_out)

    # ----- saving
    def save(self, confirm: bool = False) -> None:
        """Save organization, weights and value. Problems show under the fields."""
        if not self._is_coordinator():
            return
        now = self.ctx.settings.get()
        typed: dict[str, Any] = {
            "org_name": self.org_input.text(),
            "min_age": self.age_input.value(),
            "weights": self.weights_panel.weights(),
            "hourly_value": self.value_input.text(),
            "value_source": self.source_input.text(),
        }
        shown = {
            "org_name": now.org_name,
            "min_age": now.min_age,
            "weights": now.weights,
            "hourly_value": f"{now.hourly_value:.2f}",
            "value_source": now.value_source,
        }
        changes = {key: value for key, value in typed.items() if value != shown[key]}
        if not changes:
            self.clear_notices()
            self.notice_box.addWidget(Notice("info", "Nothing has changed, so nothing was saved."))
            return
        result = self.ctx.settings.update(**changes)
        fields = {
            "org_name": self.org_field,
            "min_age": self.age_field,
            "hourly_value": self.value_field,
            "value_source": self.source_field,
        }
        if self.show_result(result, fields, lambda: self.save(True)):
            self.notice_box.addWidget(Notice("success", result.message or "Settings saved."))

    # ----- accessibility
    def _appearance_changed(self, changes: dict[str, object]) -> None:
        result = self.ctx.settings.update(**changes)  # type: ignore[arg-type]
        if not result.ok:
            self.show_result(result, {}, lambda: None)
            return
        self.app.apply_appearance()
        QTimer.singleShot(0, self._rebuild_after_appearance)

    def _rebuild_after_appearance(self) -> None:
        """Fresh panels pick up the new text size; keep the keyboard where it was."""
        had_focus = self.access.isAncestorOf(self.focusWidget()) if self.focusWidget() else False
        self._build()
        if had_focus:
            self.access.sizes.setFocus()

    # ----- password
    def _change_password(self, old: str, new: str, again: str) -> None:
        panel = self.password_panel
        fields = panel.fields
        if new != again:
            for field in fields.values():
                field.clear_messages()
            fields["again"].set_error("The two passwords are different. Type the same one twice.")
            fields["again"].input.setFocus()
            return
        result = self.ctx.accounts.change_password(old, new)
        if self.show_result(result, fields, lambda: None):
            panel.clear()
            self.notice_box.addWidget(Notice("success", result.message or "Password changed."))

    # ----- backups
    def _back_up_now(self) -> None:
        result = self.ctx.backups.make_backup()
        if self.show_result(result, {}, lambda: None):
            self.backups_panel.show_backups(self.ctx.backups.list())

    def _ask_restore(self, info: BackupInfo) -> None:
        """Ask once: restoring replaces what is on screen, so say so before doing it."""
        self.clear_notices()
        notice = Notice(
            "warning",
            f"Restoring the backup from {info.label} replaces your data with that copy. "
            "Your data now is saved first.",
            "Restore this backup",
        )
        notice.action_clicked.connect(lambda: self._restore(info))
        self.notice_box.addWidget(notice)

    def _restore(self, info: BackupInfo) -> None:
        self.clear_notices()
        result = self.ctx.backups.restore(info.path)
        if not result.ok:
            self.show_result(result, {}, lambda: None)
            return
        self.app.apply_appearance()
        self._build()
        self.notice_box.addWidget(Notice("success", result.message or "Data restored."))

    # ----- sample data and sign out
    def _reset_sample(self) -> None:
        self.app.reset_sample()  # this page is dropped; do not touch ``self`` afterward

    def _open_sample(self) -> None:
        self.app.open_sample_mode()

    def _sign_out(self) -> None:
        self.app.sign_out()
