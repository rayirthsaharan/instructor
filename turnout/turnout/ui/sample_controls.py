"""The quiet "Sample data" block in the menu: the sample day, a day picker and Reset."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from turnout.domain.formatting import MONTHS, WEEKDAYS, format_date
from turnout.ui import theme
from turnout.ui.widgets import Button, ComboBox, Label


class SampleControls(QWidget):
    """Shows the pinned sample day, lets the coordinator move it, and resets the sample data."""

    def __init__(
        self,
        today: date,
        on_move: Callable[[date], None],
        on_reset: Callable[[], None],
    ) -> None:
        super().__init__()
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, t.space(2))
        column.setSpacing(t.space(1))
        self.line = Label("Sample data", "caption", "nav")
        self.line.setContentsMargins(t.space(2.5), 0, 0, 0)
        column.addWidget(self.line)
        self.today_label = Label("Today is", "caption", "nav")
        self.today_label.setContentsMargins(t.space(2.5), 0, 0, 0)
        column.addWidget(self.today_label)
        self.days = [today + timedelta(days=offset) for offset in range(-3, 43)]
        self.picker = ComboBox([_short(day) for day in self.days])
        for index, day in enumerate(self.days):  # screen readers say the whole date
            self.picker.setItemData(index, format_date(day), Qt.ItemDataRole.AccessibleTextRole)
        self.picker.setCurrentIndex(self.days.index(today))
        self.picker.setAccessibleName(f"Sample day, today is {format_date(today)}")
        self.picker.setToolTip("Move the sample day, for example to Saturday to try check-in.")
        self.picker.activated.connect(lambda index: on_move(self.days[index]))
        column.addWidget(self.picker)
        self.reset = Button("Reset sample data", "linkdark")
        if t.text_scale >= 1.25:  # the menu is narrow; two lines instead of a clipped one
            self.reset.setText("Reset sample\ndata")
        self.reset.setAccessibleName("Reset sample data")
        lines = self.reset.text().count("\n") + 1
        self.reset.clicked.connect(on_reset)
        holder = QWidget()  # the button restyles itself, so the floor is set on its holder
        inner = QVBoxLayout(holder)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.addWidget(self.reset)
        holder.setMinimumHeight(lines * t.s(20) + t.space(4))  # two real lines, never squeezed
        column.addWidget(holder)


def _short(day: date) -> str:
    """Sat 17 (with the month on the first of a month), short enough for the menu."""
    month = f" {MONTHS[day.month - 1]}" if day.day == 1 else ""
    return f"{WEEKDAYS[day.weekday()][:3]}{month} {day.day}"
