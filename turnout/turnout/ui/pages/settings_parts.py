"""Settings panels that edit values: match weights and the Accessibility panel."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from turnout.domain.constants import WEIGHT_TOTAL
from turnout.domain.matching import Weights
from turnout.services.settings import AppSettings
from turnout.ui import theme
from turnout.ui.widgets import Button, ChipSelect, Field, Label, NumberInput, SectionCard, Toggle

WEIGHT_LABELS = (
    ("skills", "Skills"),
    ("reliability", "Reliability"),
    ("interests", "Interests"),
    ("rest", "Rest"),
    ("area", "Area"),
)
TEXT_SIZES = (("100", "100%"), ("125", "125%"), ("150", "150%"))


class WeightsPanel(SectionCard):
    """Five point values with a live total. The total must be exactly 100."""

    def __init__(self) -> None:
        super().__init__("Match weights")
        t = theme.current()
        self.body.addWidget(
            Label(
                f"Who to ask scores people out of {WEIGHT_TOTAL}. Change how many points "
                "each reason can earn. The weights must total 100.",
                "body",
                "quiet",
                wrap=True,
            )
        )
        self.inputs: dict[str, NumberInput] = {}
        row = QHBoxLayout()
        row.setSpacing(t.space(4))
        for key, label in WEIGHT_LABELS:
            box = NumberInput(0, WEIGHT_TOTAL, 0)
            box.valueChanged.connect(self._update_total)
            self.inputs[key] = box
            row.addWidget(Field(label, box))
        row.addStretch(1)
        self.body.addLayout(row)
        bottom = QHBoxLayout()
        self.total = Label("", "body_strong", wrap=True)
        bottom.addWidget(self.total, 1)
        self.reset = Button("Reset to default weights", "outline")
        self.reset.clicked.connect(self.reset_weights)
        bottom.addWidget(self.reset, 0, Qt.AlignmentFlag.AlignRight)
        self.body.addLayout(bottom)

    def set_weights(self, weights: Weights) -> None:
        """Show these weights."""
        for key, box in self.inputs.items():
            box.setValue(getattr(weights, key))
        self._update_total()

    def weights(self) -> Weights:
        """The weights as typed."""
        return Weights(**{key: box.value() for key, box in self.inputs.items()})

    def reset_weights(self) -> None:
        """Put the five weights back to their defaults (shown now, saved with Save settings)."""
        self.set_weights(Weights())

    def total_value(self) -> int:
        """Sum of the five boxes."""
        return self.weights().total

    def _update_total(self) -> None:
        total = self.total_value()
        if total == WEIGHT_TOTAL:
            self.total.setText(f"Total: {total} of {WEIGHT_TOTAL}. Ready to save.")
            self.total.set_tone("green")
        else:
            gap = WEIGHT_TOTAL - total
            word = f"{gap} more needed" if gap > 0 else f"{-gap} too many"
            self.total.setText(f"Total: {total} of {WEIGHT_TOTAL}. {word}.")
            self.total.set_tone("red")


class AccessibilityPanel(SectionCard):
    """Text size, high contrast and reduced motion. Each change applies at once."""

    changed = Signal(object)  # a dict of the settings that changed

    def __init__(
        self, current: AppSettings, on_change: Callable[[dict[str, object]], None]
    ) -> None:
        super().__init__("Accessibility")
        self.body.addWidget(
            Label(
                "These choices apply as soon as you change them and are saved for next time.",
                "body",
                "quiet",
                wrap=True,
            )
        )
        self.sizes = ChipSelect(list(TEXT_SIZES), exclusive=True)
        self.sizes.setAccessibleName("Text size")
        self.sizes.set_selected([str(current.text_size)])
        self.contrast = Toggle("High contrast", current.theme == "high_contrast")
        self.motion = Toggle("Reduced motion", current.reduced_motion)
        column = QVBoxLayout()
        column.setSpacing(theme.current().space(3))
        column.addWidget(Field("Text size", self.sizes))
        column.addWidget(self.contrast)
        column.addWidget(self.motion)
        self.body.addLayout(column)
        self._on_change = on_change
        self.sizes.changed.connect(self._size_changed)
        self.contrast.toggled.connect(
            lambda on: on_change({"theme": "high_contrast" if on else "standard"})
        )
        self.motion.toggled.connect(lambda on: on_change({"reduced_motion": on}))
        self._size = str(current.text_size)

    def _size_changed(self) -> None:
        chosen = self.sizes.selected()
        if not chosen:  # a size cannot be switched off; picking another one replaces it
            self.sizes.set_selected([self._size])
            return
        if chosen[0] != self._size:
            self._size = chosen[0]
            self._on_change({"text_size": int(chosen[0])})
