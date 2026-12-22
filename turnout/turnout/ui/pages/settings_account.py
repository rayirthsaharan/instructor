"""Settings panels about the person and the app: password, sample data, sign out and About."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit

from turnout.ui.widgets import Button, Field, Label, SectionCard, TextInput

APP_VERSION = "1.0.0"


class PasswordPanel(SectionCard):
    """Change the coordinator password. Errors show under the field they belong to."""

    def __init__(self, on_change: Callable[[str, str, str], None]) -> None:
        super().__init__("Password")
        self.old = self._secret()
        self.new = self._secret()
        self.again = self._secret()
        self.fields = {
            "old_password": Field("Current password", self.old),
            "new_password": Field("New password", self.new, hint="Use at least 6 characters."),
            "again": Field("Type the new password again", self.again),
        }
        for field in self.fields.values():
            self.body.addWidget(field)
        self.button = Button("Change password", "outline")
        self.button.clicked.connect(
            lambda: on_change(self.old.text(), self.new.text(), self.again.text())
        )
        self.body.addWidget(self.button, 0, Qt.AlignmentFlag.AlignLeft)

    @staticmethod
    def _secret() -> TextInput:
        box = TextInput()
        box.setEchoMode(QLineEdit.EchoMode.Password)
        return box

    def clear(self) -> None:
        """Empty the three boxes after a change."""
        for box in (self.old, self.new, self.again):
            box.clear()


class SamplePanel(SectionCard):
    """Sample data controls. In sample mode: Reset. In real mode: open the sample."""

    def __init__(self, is_sample: bool, day_text: str, on_reset: Callable[[], None],
                 on_open_sample: Callable[[], None]) -> None:  # fmt: skip
        super().__init__("Sample data")
        if is_sample:
            self.body.addWidget(
                Label(
                    f"You are looking at invented sample data. The sample day is {day_text}. "
                    "Move the day with the day picker in the menu. Resetting never touches "
                    "your own data.",
                    "body",
                    "quiet",
                    wrap=True,
                )
            )
            self.button = Button("Reset sample data", "outline")
            self.button.clicked.connect(on_reset)
        else:
            self.body.addWidget(
                Label(
                    "Look around with an invented organization. Your own data is left alone.",
                    "body",
                    "quiet",
                    wrap=True,
                )
            )
            self.button = Button("Open the sample data", "outline")
            self.button.clicked.connect(on_open_sample)
        self.body.addWidget(self.button, 0, Qt.AlignmentFlag.AlignLeft)


class AccountPanel(SectionCard):
    """Who is signed in, Sign out, and About."""

    def __init__(
        self, name: str, role: str, mode: str, folder: Path, on_sign_out: Callable[[], None]
    ) -> None:
        super().__init__("Account and about")
        self.body.addWidget(Label(f"Signed in as {name} ({role}).", "body_strong", wrap=True))
        self.sign_out = Button("Sign out", "outline")
        self.sign_out.clicked.connect(on_sign_out)
        self.body.addWidget(self.sign_out, 0, Qt.AlignmentFlag.AlignLeft)
        kind = "sample data" if mode == "sample" else "your own data"
        self.body.addWidget(
            Label(
                f"Turnout {APP_VERSION}. Showing {kind}. Data folder: {folder}. "
                "Turnout keeps everything on this computer and uses no internet connection.",
                "small",
                "quiet",
                wrap=True,
            )
        )
