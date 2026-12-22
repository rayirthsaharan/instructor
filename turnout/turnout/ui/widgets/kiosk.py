"""CheckInCard: the large name tile used on the check-in screen (56 px targets)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets.buttons import Button
from turnout.ui.widgets.text import Label


class CheckInCard(QWidget):
    """A person's name and role with a big "Check in" button, or "Checked in" once done.

    ``check_in_requested`` fires when the button is pressed. Checked cards turn ground
    colored and show a green tick in words ("Checked in").
    """

    check_in_requested = Signal()

    def __init__(
        self, name: str, role: str, checked: bool = False, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._name = name
        self._role = role
        t = theme.current()
        row = QHBoxLayout(self)
        row.setContentsMargins(t.space(5), t.space(4), t.space(5), t.space(4))
        text = QVBoxLayout()
        text.setSpacing(t.space(1))
        text.addWidget(Label(name, "kiosk_name", elide=True))
        detail = Label(role, "kiosk_detail", "quiet", elide=True)
        text.addWidget(detail)
        row.addLayout(text, 1)
        self.button = Button("Check in", "primary", kiosk=True)
        self.button.setAccessibleName(f"Check in {name}, {role}")
        self.button.clicked.connect(self.check_in_requested)
        row.addWidget(self.button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.done_label = Label("\u2713 Checked in", "kiosk_button", "green")
        self.done_label.setAccessibleName(f"{name} is checked in")
        row.addWidget(self.done_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self._checked = False
        self.set_checked(checked)

    @property
    def checked(self) -> bool:
        """True once the person is checked in."""
        return self._checked

    def set_checked(self, checked: bool) -> None:
        """Switch between the button and the "Checked in" words."""
        self._checked = checked
        self.button.setVisible(not checked)
        self.done_label.setVisible(checked)
        state = "checked in" if checked else "not checked in"
        self.setAccessibleName(f"{self._name}, {self._role}, {state}")
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the outlined card; checked cards are ground colored with a light outline."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        done = self._checked
        p.setBrush(t.color("ground") if done else t.color("surface"))
        p.setPen(QPen(t.color("line" if done and not t.high_contrast else "ink"), t.border))
        half = t.border / 2
        p.drawRoundedRect(
            QRectF(self.rect()).adjusted(half, half, -half, -half), t.radius_card, t.radius_card
        )
        p.end()
