"""Start: the first screen on a new computer. Explore the sample, or set up your own data."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.brand_panel import BrandPanel
from turnout.ui.pages.look_controls import LookControls
from turnout.ui.widgets import Button, Field, Label, ScrollPage, SectionCard, TextInput


class StartScreen(Screen):
    """Two plain choices. Making your own data asks for the organization and a password."""

    title = "Welcome"
    help_topic = "getting-started"
    show_chrome = False

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(BrandPanel(tips=app.ctx.is_sample), 2)
        page = ScrollPage()
        outer.addWidget(page, 3)
        column = page.content
        t = theme.current()
        column.addWidget(Label("Welcome to Turnout", "h1", wrap=True))
        column.addWidget(
            self.inline_help_button(
                "Sample data is invented, so you can try everything and reset it at any time. "
                "Your own data stays in a folder on this computer and is never sent anywhere."
            ),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        column.addLayout(self.notice_box)
        column.addWidget(
            Label(
                "Turnout shows which volunteer shifts are short and who to ask. "
                "Everything stays on this computer.",
                "body",
                "quiet",
                wrap=True,
            )
        )
        self.sample_button = Button("Explore with sample data", "primary")
        self.sample_button.clicked.connect(self._explore)
        column.addWidget(self.sample_button)
        column.addWidget(
            Label(
                "Invented people and shifts, so you can try everything. "
                "You can reset them at any time.",
                "small",
                "quiet",
                wrap=True,
            )
        )
        card = SectionCard("Start with my own data")
        form = QWidget()
        inner = QVBoxLayout(form)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(t.space(3))
        self.org = Field(
            "Organization name", TextInput("For example, Riverbend Community Services")
        )
        self.name = Field("Your name", TextInput("Full name"))
        first, second = TextInput(), TextInput()
        for box in (first, second):
            box.setEchoMode(QLineEdit.EchoMode.Password)
        self.password = Field(
            "Password", first, hint="At least 6 characters. You will need it to sign in."
        )
        self.again = Field("Type the password again", second)
        self.fields = {"org_name": self.org, "name": self.name, "password": self.password}
        for field in (self.org, self.name, self.password, self.again):
            inner.addWidget(field)
        self.create_button = Button("Create my organization", "primary")
        self.create_button.clicked.connect(self._create)
        inner.addWidget(self.create_button)
        card.body.addWidget(form)
        column.addWidget(card)
        self.look = LookControls(app)
        column.addWidget(self.look)
        column.addStretch(1)
        for widget in (card,):
            widget.setMaximumWidth(t.s(560))
        self.bind_enter(self.create_button)
        self.setFocusProxy(self.sample_button)

    def focus_target(self) -> QWidget:
        """Start on the first choice."""
        return self.sample_button

    def on_show(self, params: dict[str, Any]) -> None:
        """Clear the form each time."""
        for field in self.fields.values():
            field.clear_messages()
        self.clear_notices()

    def _explore(self) -> None:
        self.app.open_sample_mode()

    def _create(self, confirm: bool = False) -> None:
        if self.app.ctx.is_sample:
            self.app.replace_context(self._open_real())
        if self.password.text() != self.again.text():
            self.clear_notices()
            self.again.set_error("The two passwords are different. Type the same one twice.")
            self.again.input.setFocus()
            return
        self.again.clear_messages()
        result = self.ctx.create_organization(
            self.org.text(),
            self.name.text(),
            self.password.text(),
        )
        if self.show_result(result, self.fields, lambda: self._create(True)) and result.value:
            self.app.sign_in(result.value)

    def _open_real(self) -> Any:
        from turnout.services.app import AppContext

        return AppContext.open_real(self.app.paths)
