"""Sign in: two big choices in the sample, plus the normal name and password fields."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.brand_panel import BrandPanel
from turnout.ui.pages.look_controls import LookControls
from turnout.ui.widgets import Button, ChipSelect, Field, Label, ScrollPage, SectionCard, TextInput
from turnout.ui.widgets.layouts import FlowLayout

SAMPLE_COORDINATOR = ("Rosa Delgado", "riverbend")
SAMPLE_VOLUNTEER = ("Maya Chen", "2468")


class SignInScreen(Screen):
    """Coordinators use a password; volunteers use a four-digit PIN."""

    title = "Sign in"
    help_topic = "signing-in"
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
        self.heading = Label("Sign in", "h1", wrap=True)
        self.lead = Label("", "body", "quiet", wrap=True)
        column.addWidget(self.heading)
        column.addWidget(
            self.inline_help_button(
                "Coordinators sign in with a password. Volunteers sign in with the four-digit PIN "
                "the coordinator gave them. After five wrong tries, sign-in pauses for 30 seconds."
            ),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        column.addLayout(self.notice_box)
        column.addWidget(self.lead)
        self.sample_box = QWidget()
        sample = QVBoxLayout(self.sample_box)
        sample.setContentsMargins(0, 0, 0, 0)
        sample.setSpacing(t.space(3))
        sample.addWidget(Label("Choose who to try it as", "label"))
        picks_box = QWidget()
        picks = FlowLayout(picks_box, t.space(4))  # wraps instead of running off the screen
        self.rosa = self._sample_button("Rosa Delgado, coordinator", "Password: riverbend")
        self.maya = self._sample_button("Maya Chen, volunteer", "PIN: 2468")
        self.rosa[0].clicked.connect(lambda: self._sample_in(*SAMPLE_COORDINATOR, True))
        self.maya[0].clicked.connect(lambda: self._sample_in(*SAMPLE_VOLUNTEER, False))
        for button, hint in (self.rosa, self.maya):
            group = QWidget()
            choice = QVBoxLayout(group)
            choice.setContentsMargins(0, 0, 0, 0)
            choice.setSpacing(t.space(1))
            choice.addWidget(button)
            choice.addWidget(hint)
            picks.addWidget(group)
        sample.addWidget(picks_box)
        column.addWidget(self.sample_box)
        card = SectionCard("Sign in with a name")
        form = QWidget()
        inner = QVBoxLayout(form)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(t.space(3))
        self.kind = ChipSelect(
            [("coordinator", "Coordinator"), ("volunteer", "Volunteer")], exclusive=True
        )
        self.kind.setAccessibleName("I am a")
        self.kind.set_selected(["coordinator"])
        self.kind.changed.connect(self._kind_changed)
        inner.addWidget(self.kind)
        name_box, secret_box = TextInput("Full name"), TextInput()
        secret_box.setEchoMode(QLineEdit.EchoMode.Password)
        self.name = Field("Name", name_box)
        self.secret = Field("Password", secret_box)
        self.fields = {"name": self.name, "password": self.secret, "pin": self.secret}
        inner.addWidget(self.name)
        inner.addWidget(self.secret)
        self.submit = Button("Sign in", "primary")
        self.submit.clicked.connect(self._sign_in)
        secret_box.returnPressed.connect(self._sign_in)
        name_box.returnPressed.connect(self._sign_in)
        inner.addWidget(self.submit)
        card.body.addWidget(form)
        column.addWidget(card)
        self.switch = Button("", "link")
        self.switch.clicked.connect(self._switch)
        column.addWidget(self.switch)
        self.look = LookControls(app)
        column.addWidget(self.look)
        column.addStretch(1)
        card.setMaximumWidth(t.s(560))

    @staticmethod
    def _sample_button(text: str, hint: str) -> tuple[Button, Label]:
        button = Button(text, "primary", kiosk=True)
        label = Label(hint, "small", "quiet")
        return button, label

    def focus_target(self) -> QWidget:
        """The first sample choice in sample mode, otherwise the name field."""
        return self.rosa[0] if self.ctx.is_sample else self.name.input

    def on_show(self, params: dict[str, Any]) -> None:
        """Adapt the screen to sample or real data."""
        sample = self.ctx.is_sample
        org = self.ctx.settings.get().org_name
        self.sample_box.setVisible(sample)
        self.lead.setText(
            "This is sample data, so you can try everything."
            if sample
            else f"Sign in to {org}."
            if org
            else "Sign in to Turnout."
        )
        self.switch.setText("Use my own data instead" if sample else "Explore with sample data")
        self.name.clear_text()
        self.secret.clear_text()
        self.clear_notices()
        for field in self.fields.values():
            field.clear_messages()
        self.kind.set_selected(["coordinator"])
        self._kind_changed()

    def _kind_changed(self) -> None:
        chosen = self.kind.selected() or ["coordinator"]
        volunteer = chosen[0] == "volunteer"
        self.secret._label.setText("PIN" if volunteer else "Password")
        self.secret.input.setAccessibleName("PIN" if volunteer else "Password")

    def _switch(self) -> None:
        if self.ctx.is_sample:
            self.app.open_real_mode()
        else:
            self.app.open_sample_mode()

    def _sample_in(self, name: str, secret: str, coordinator: bool) -> None:
        accounts = self.ctx.accounts
        result = (
            accounts.sign_in_coordinator(name, secret)
            if coordinator
            else accounts.sign_in_volunteer(name, secret)
        )
        if self.show_result(result, self.fields, lambda: None) and result.value:
            self.app.sign_in(result.value)

    def _sign_in(self) -> None:
        name = self.name.text()
        secret = self.secret.text()
        volunteer = (self.kind.selected() or ["coordinator"])[0] == "volunteer"
        accounts = self.ctx.accounts
        result = (
            accounts.sign_in_volunteer(name, secret)
            if volunteer
            else accounts.sign_in_coordinator(name, secret)
        )
        if self.show_result(result, {}, lambda: None) and result.value:
            self.app.sign_in(result.value)
        elif not result.ok:
            self.secret.clear_text()
