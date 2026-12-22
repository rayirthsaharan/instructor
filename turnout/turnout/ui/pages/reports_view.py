"""The result side of the report builder: headline, key numbers, chart, table and footnotes."""

from __future__ import annotations

import re
from collections.abc import Sequence

from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QHeaderView, QVBoxLayout, QWidget

from turnout.domain.report_math import Measure
from turnout.services.report_views import ReportResult
from turnout.ui import theme
from turnout.ui.pages.volunteer_common import clear_layout
from turnout.ui.report_pdf import chart_note, chart_spec_for, earlier_value, key_numbers
from turnout.ui.widgets import BarChart, Column, DataTable, EmptyState, FlowLayout, Label

_FIRST_NUMBER = re.compile(r"-?\d[\d,]*\.?\d*")


class Shown(float):
    """A number that sorts as a number but is shown as its original text ("94%", "$1,200")."""

    text: str

    def __new__(cls, text: str) -> Shown:
        """Read the first number in ``text`` for sorting and keep the text for display."""
        match = _FIRST_NUMBER.search(text)
        value = float(match.group().replace(",", "")) if match else -1.0
        item = super().__new__(cls, value)
        item.text = text
        return item

    def __str__(self) -> str:
        return self.text


# Columns after the name column that each measure makes worth showing on screen. The PDF and
# CSV always carry every column.
_SHOWN = {
    Measure.HOURS: (0, 1, 2, 3),
    Measure.PEOPLE: (0, 1, 2, 3),
    Measure.ATTENDANCE: (0, 1, 2, 3),
    Measure.PLACES: (0, 1, 4, 3),
    Measure.VALUE: (0, 1, 2, 5),
}


_MAIN_TITLE = {
    Measure.HOURS: "Hours",
    Measure.PEOPLE: "Volunteers",
    Measure.ATTENDANCE: "Attended",
    Measure.PLACES: "Places filled",
    Measure.VALUE: "Value",
}


def table_columns(result: ReportResult) -> list[int]:
    """Indexes into ``result.columns`` that the on-screen table shows (name column first).

    A comparison adds three columns, so only the measure being compared is kept beside the name.
    """
    if result.compare_values:
        title = _MAIN_TITLE[result.spec.measure]
        if title in result.columns:
            return [0, list(result.columns).index(title)]
    return [0] + [i + 1 for i in _SHOWN[result.spec.measure]]


class KeyNumber(QWidget):
    """A big number with a quiet label under it, such as "760" over "hours served"."""

    def __init__(self, value: str, label: str) -> None:
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(Label(value, "key_number"))
        column.addWidget(Label(label, "body", "quiet"))
        self.setAccessibleName(f"{value} {label}")


class ReportView(QWidget):
    """Draws a ReportResult. Call ``show_result`` whenever the choices change."""

    def __init__(self) -> None:
        super().__init__()
        t = theme.current()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(t.space(3))
        self.headline = Label("", "h1", wrap=True)
        self.subtitle = Label("", "body", "quiet", wrap=True)
        self.column.addWidget(self.headline)
        self.column.addWidget(self.subtitle)
        self.numbers = QWidget()
        self.numbers_layout = FlowLayout(self.numbers, t.space(6))
        self.column.addWidget(self.numbers)
        self.compare = Label("", "body", wrap=True)
        self.column.addWidget(self.compare)
        self.chart_note = Label("", "small", "quiet", wrap=True)
        self.chart: BarChart | None = None
        self.table: DataTable | None = None
        self.empty = EmptyState("Nothing to show yet", "")
        self.column.addWidget(self.empty)
        self.body = QVBoxLayout()
        self.body.setSpacing(t.space(4))
        self.column.addLayout(self.body)
        self.notes = Label("", "small", "quiet", wrap=True)
        self.column.addWidget(self.notes)
        self.column.addStretch(1)

    def show_result(self, result: ReportResult) -> None:
        """Replace everything on screen with this result."""
        self.headline.setText(result.headline.rstrip("."))
        self.subtitle.setText(f"{result.org_name}, {result.date_label}")
        clear_layout(self.numbers_layout)
        clear_layout(self.body)
        self.chart = None
        self.table = None
        has_rows = bool(result.rows)
        self.empty.setVisible(not has_rows)
        self.numbers.setVisible(has_rows)
        self.compare.setVisible(bool(result.compare_totals_text))
        self.compare.setText(result.compare_totals_text)
        self.notes.setText("\n".join(result.footnotes))
        self.notes.setVisible(has_rows)
        if not has_rows:
            self._set_empty(result.empty_text)
            return
        for value, label in key_numbers(result):
            self.numbers_layout.addWidget(KeyNumber(value, label))
        self.chart = BarChart(chart_spec_for(result))
        self.body.addWidget(self.chart)
        note = chart_note(result)
        if note:
            self.chart_note.setText(note)
            self.body.addWidget(self.chart_note)
            self.chart_note.show()
        self.table = self._table(result)
        self.body.addWidget(self.table)

    def _set_empty(self, text: str) -> None:
        self.empty.setAccessibleDescription(text)
        for label in self.empty.findChildren(Label):
            if label.property("role") == "body":
                label.setText(text)

    def _table(self, result: ReportResult) -> DataTable:
        shown = table_columns(result)
        columns = [Column(result.columns[i], numeric=i > 0, stretch=i == 0) for i in shown]
        comparing = bool(result.compare_values)
        if comparing:
            columns += [Column("Earlier", numeric=True), Column("Change", numeric=True)]
            if any(r.compare_period for r in result.rows):
                columns.append(Column("Compared month"))
        table = DataTable(columns, f"{result.chart_title}, table")
        rows = []
        for row in result.rows:
            cells = [row.label, *row.cells]
            line: list[object] = [cells[i] if i == 0 else Shown(cells[i]) for i in shown]
            if comparing:
                line += [earlier_value(row), row.change_label or "no change"]
                if any(r.compare_period for r in result.rows):
                    line.append(row.compare_period)
            rows.append(line)
        table.set_rows(rows)
        _fit_number_columns(table, [c.title for c in columns], rows)
        return table


def _fit_number_columns(
    table: DataTable, titles: list[str], rows: Sequence[Sequence[object]]
) -> None:
    """Give each number column room for its bold title and its widest value.

    The header measures titles in the plain font but paints them bold, so it cuts them short.
    """
    t = theme.current()
    head, body = QFontMetrics(t.font("table_head")), QFontMetrics(t.font("table"))
    header = table.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    for i in range(1, len(titles)):
        widest = max([body.horizontalAdvance(str(row[i])) for row in rows] + [0])
        wanted = max(head.horizontalAdvance(titles[i]), widest) + t.space(5)
        header.setSectionResizeMode(i, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(i, wanted)
