"""The Backups panel: list copies, back up now, restore one."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.services.backups import BackupInfo
from turnout.ui import theme
from turnout.ui.pages.volunteer_common import clear_layout
from turnout.ui.widgets import Button, Label, SectionCard


class BackupsPanel(SectionCard):
    """Shows the saved copies, newest first, each with a Restore button."""

    def __init__(
        self,
        on_backup: Callable[[], None],
        on_restore: Callable[[BackupInfo], None],
    ) -> None:
        super().__init__("Backups")
        self._on_restore = on_restore
        self.body.addWidget(
            Label(
                "Turnout copies your data once a day and keeps the last seven. Restoring "
                "saves your current data first, so you can go back.",
                "body",
                "quiet",
                wrap=True,
            )
        )
        self.now_button = Button("Back up now", "outline")
        self.now_button.clicked.connect(on_backup)
        self.body.addWidget(self.now_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.items = QVBoxLayout()
        self.items.setSpacing(theme.current().space(1))
        self.body.addLayout(self.items)
        self.restore_buttons: list[Button] = []

    def show_backups(self, backups: tuple[BackupInfo, ...]) -> None:
        """Replace the list."""
        clear_layout(self.items)
        self.restore_buttons = []
        if not backups:
            self.items.addWidget(
                Label(
                    "No backups yet. Choose Back up now to make the first one.", "body", wrap=True
                )
            )
        for info in backups:
            self.items.addWidget(self._row(info))

    def _row(self, info: BackupInfo) -> QWidget:
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, theme.current().space(1), 0, theme.current().space(1))
        line.setSpacing(theme.current().space(3))
        line.addWidget(Label(info.label, "body_strong", wrap=True), 1)
        line.addWidget(Label(f"{info.size_kb} KB", "small", "quiet"))
        button = Button("Restore", "outline")
        button.setAccessibleName(f"Restore the backup from {info.label}")
        button.clicked.connect(lambda: self._on_restore(info))
        self.restore_buttons.append(button)
        line.addWidget(button)
        return row
