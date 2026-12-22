"""LookControls: text size and high contrast, for the screens shown before anyone signs in."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QHBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets import Checkbox, ComboBox, Label

if TYPE_CHECKING:
    from turnout.ui.app import TurnoutApp

SIZES = (100, 125, 150)


class LookControls(QWidget):
    """A small "Text size" list and a "High contrast" box that apply at once.

    They are saved in the same settings as Settings > Look, so they stay after sign-in.
    """

    def __init__(self, app: TurnoutApp) -> None:
        super().__init__()
        self.app = app
        t = theme.current()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(t.space(3))
        row.addWidget(Label("Text size", "small_strong"))
        self.size_box = ComboBox([f"{n} percent" for n in SIZES])
        self.size_box.setAccessibleName("Text size")
        row.addWidget(self.size_box)
        self.contrast = Checkbox("High contrast")
        row.addWidget(self.contrast)
        row.addStretch(1)
        self.sync()
        self.size_box.activated.connect(lambda _i=0: self._apply())
        self.contrast.toggled.connect(lambda _c=False: self._apply())

    def sync(self) -> None:
        """Show the saved values without applying them again."""
        settings = self.app.ctx.settings.get()
        self.size_box.blockSignals(True)
        self.contrast.blockSignals(True)
        if settings.text_size in SIZES:
            self.size_box.setCurrentIndex(SIZES.index(settings.text_size))
        self.contrast.setChecked(settings.theme == "high_contrast")
        self.size_box.blockSignals(False)
        self.contrast.blockSignals(False)

    def _apply(self) -> None:
        self.app.ctx.settings.update(
            text_size=SIZES[self.size_box.currentIndex()],
            theme="high_contrast" if self.contrast.isChecked() else "standard",
        )
        self.app.apply_appearance()
