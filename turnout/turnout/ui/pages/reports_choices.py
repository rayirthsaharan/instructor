"""The left column of the report builder: every choice that shapes a report."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QVBoxLayout, QWidget

from turnout.domain.report_math import CompareWith, GroupBy, Measure
from turnout.services.report_views import ReportSpec
from turnout.ui import theme
from turnout.ui.pages.reports_ranges import QUICK_RANGES, range_for
from turnout.ui.widgets import ChipSelect, ComboBox, DateInput, Field, Label, ScrollPage
from turnout.ui.widgets.buttons import Button

MEASURES = (
    (Measure.HOURS, "Hours"),
    (Measure.PEOPLE, "People"),
    (Measure.ATTENDANCE, "Attendance rate"),
    (Measure.PLACES, "Places filled"),
    (Measure.VALUE, "Estimated value"),
)
GROUPS = (
    (GroupBy.PROGRAM, "Program"),
    (GroupBy.MONTH, "Month"),
    (GroupBy.VOLUNTEER, "Volunteer"),
    (GroupBy.SKILL, "Skill"),
    (GroupBy.AGE_BAND, "Age band"),
)
COMPARES = (
    (CompareWith.NOTHING, "Nothing"),
    (CompareWith.PREVIOUS, "Previous period"),
    (CompareWith.LAST_YEAR, "Same period last year"),
)
SHORT_DATE = "MMM d, yyyy"  # "Jan 1, 2027" fits the narrow column


def _combo(options: Sequence[tuple[object, str]], name: str) -> ComboBox:
    """A combo box whose items carry text keys (Qt hands enums back as plain text)."""
    box = ComboBox()
    for value, label in options:
        box.addItem(label, str(value))
    box.setAccessibleName(name)
    box.setMinimumWidth(1)  # let the column set the width; long names stay readable in the list
    return box


class ChoicePane(QWidget):
    """Builds a ReportSpec from the controls. ``edited`` fires when a person changes one."""

    edited = Signal()
    settings_requested = Signal()

    def __init__(self, how_this_works: Button) -> None:
        super().__init__()
        self._quiet = False
        self._today = dt.date(2000, 1, 1)
        self._last_quarter = (dt.date(2000, 1, 1), dt.date(2000, 3, 31))
        t = theme.current()
        self._fit_width()
        theme.manager().changed.connect(self._fit_width)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = ScrollPage()
        scroll.content.setContentsMargins(t.space(4), t.space(5), t.space(4), t.space(5))
        scroll.content.setSpacing(t.space(3.5))
        outer.addWidget(scroll)
        self.column = scroll.content
        self.column.addWidget(Label("Build a report", "h2", wrap=True))
        self.column.addWidget(how_this_works, 0, Qt.AlignmentFlag.AlignLeft)
        self.measure = _combo(MEASURES, "Measure")
        self.group = _combo(GROUPS, "Group by")
        self.quick = _combo(QUICK_RANGES, "Dates")
        self.start = self._date("From")
        self.end = self._date("To")
        self.programs = ChipSelect([])
        self.compare = _combo(COMPARES, "Compare with")
        self.end_field = Field("To", self.end)
        self.programs_field = Field(
            "Programs", self.programs, hint="All programs are included unless you pick some."
        )
        self.column.addWidget(Field("Measure", self.measure))
        self.column.addWidget(Field("Group by", self.group))
        self.column.addWidget(Field("Dates", self.quick))
        self.column.addWidget(Field("From", self.start))
        self.column.addWidget(self.end_field)
        self.column.addWidget(self.programs_field)
        self.column.addWidget(Field("Compare with", self.compare))
        self.column.addWidget(self._value_block())
        self.column.addStretch(1)
        for box in (self.measure, self.group, self.compare):
            box.currentIndexChanged.connect(self._changed)
        self.quick.currentIndexChanged.connect(self._quick_changed)
        self.start.dateChanged.connect(self._dates_changed)
        self.end.dateChanged.connect(self._dates_changed)

    def _date(self, name: str) -> DateInput:
        box = DateInput(self._today)
        box.setDisplayFormat(SHORT_DATE)
        box.setMinimumWidth(1)
        box.setAccessibleName(name)
        return box

    def _value_block(self) -> QWidget:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.current().space(1))
        column.addWidget(Label("Show value at", "label"))
        self.value_label = Label("", "body", wrap=True)
        column.addWidget(self.value_label)
        change = Button("Change in Settings", "link")
        change.clicked.connect(self.settings_requested)
        column.addWidget(change, 0, Qt.AlignmentFlag.AlignLeft)
        return box

    # ----- reading and writing the choices
    def _fit_width(self) -> None:
        """The pane grows at half the rate of the text."""
        self.setFixedWidth(232 + (theme.current().s(232) - 232) // 2)

    def spec(self, preset: str = "", title: str = "") -> ReportSpec:
        """The choices as a ReportSpec (with the ready-made key and title when given)."""
        return ReportSpec(
            measure=Measure(self.measure.currentData()),
            group_by=GroupBy(self.group.currentData()),
            start=self.start.value(),
            end=self.end.value(),
            program_ids=tuple(int(key) for key in self.programs.selected()),
            compare=CompareWith(self.compare.currentData()),
            title=title,
            preset=preset,
        )

    def set_clock(self, today: dt.date, last_quarter: tuple[dt.date, dt.date]) -> None:
        """Tell the pane what "today" is, so quick ranges and their names are right."""
        self._today, self._last_quarter = today, last_quarter

    def set_spec(self, spec: ReportSpec) -> None:
        """Show these choices without announcing a change."""
        self._quiet = True
        self.measure.setCurrentIndex(self.measure.findData(str(spec.measure)))
        self.group.setCurrentIndex(self.group.findData(str(spec.group_by)))
        self.compare.setCurrentIndex(self.compare.findData(str(spec.compare)))
        self.start.set_value(spec.start)
        self.end.set_value(spec.end)
        self.programs.set_selected([str(i) for i in spec.program_ids])
        self.quick.setCurrentIndex(self.quick.findData(self._quick_key(spec.start, spec.end)))
        self._quiet = False

    def set_programs(self, options: Sequence[tuple[str, str]]) -> None:
        """Replace the program chips (keys are program ids as text)."""
        chips = ChipSelect(list(options))
        chips.setAccessibleName("Programs")
        layout = self.programs_field.layout()
        assert isinstance(layout, QVBoxLayout)
        layout.replaceWidget(self.programs, chips)
        self.programs.deleteLater()
        self.programs = chips
        self.programs_field.input = chips
        chips.changed.connect(self._changed)
        self.programs_field.setVisible(bool(options))

    def set_value_text(self, text: str) -> None:
        """The hourly value line, for example "$36.14 an hour (Independent Sector, 2025)"."""
        self.value_label.setText(text)

    def set_date_error(self, message: str) -> None:
        """Show a problem with the dates under the end date (empty clears it)."""
        self.end_field.clear_messages()
        if message:
            self.end_field.set_error(message)

    # ----- reacting
    def _quick_key(self, start: dt.date, end: dt.date) -> str:
        for key, _ in QUICK_RANGES[:-1]:
            if range_for(key, self._today, self._last_quarter) == (start, end):
                return key
        return "custom"

    def _changed(self) -> None:
        if not self._quiet:
            self.edited.emit()

    def _quick_changed(self) -> None:
        if self._quiet:
            return
        key = self.quick.currentData()
        if key != "custom":
            first, last = range_for(key, self._today, self._last_quarter)
            self._quiet = True
            self.start.set_value(first)
            self.end.set_value(last)
            self._quiet = False
        self.edited.emit()

    def _dates_changed(self) -> None:
        if self._quiet:
            return
        self._quiet = True
        self.quick.setCurrentIndex(
            self.quick.findData(self._quick_key(self.start.value(), self.end.value()))
        )
        self._quiet = False
        self.edited.emit()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the thin rule down the right edge."""
        t = theme.current()
        painter = QPainter(self)
        painter.fillRect(
            self.width() - 1, 0, 1, self.height(), t.color("ink" if t.high_contrast else "line")
        )
        painter.end()
