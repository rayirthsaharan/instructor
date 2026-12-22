"""The Saved reports list at the bottom of the report builder: Open and Delete for each."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.services.report_views import SavedReport
from turnout.ui import theme
from turnout.ui.pages.volunteer_common import clear_layout
from turnout.ui.widgets import Button, Label

EMPTY_TEXT = "No saved reports yet. Choose Save report to keep these choices and run them again."


class SavedReports(QWidget):
    """Lists saved reports. Calls ``on_open`` or ``on_delete`` with the chosen report."""

    def __init__(
        self,
        on_open: Callable[[SavedReport], None],
        on_delete: Callable[[SavedReport], None],
    ) -> None:
        super().__init__()
        self._on_open = on_open
        self._on_delete = on_delete
        t = theme.current()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(t.space(2))
        self.column.addWidget(Label("Saved reports", "h2"))
        self.items = QVBoxLayout()
        self.items.setSpacing(t.space(2))
        self.column.addLayout(self.items)
        self.setAccessibleName("Saved reports")

    def show_reports(self, reports: tuple[SavedReport, ...]) -> None:
        """Replace the list."""
        clear_layout(self.items)
        if not reports:
            self.items.addWidget(Label(EMPTY_TEXT, "body", "quiet", wrap=True))
        for report in reports:
            self.items.addWidget(self._row(report))

    def _row(self, report: SavedReport) -> QWidget:
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, theme.current().space(1), 0, theme.current().space(1))
        line.setSpacing(theme.current().space(3))
        line.addWidget(Label(report.name, "body_strong", wrap=True), 1)
        open_button = Button("Open", "outline")
        open_button.setAccessibleName(f"Open saved report {report.name}")
        delete_button = Button("Delete", "danger")
        delete_button.setAccessibleName(f"Delete saved report {report.name}")
        open_button.clicked.connect(lambda: self._on_open(report))
        delete_button.clicked.connect(lambda: self._on_delete(report))
        line.addWidget(open_button, 0, Qt.AlignmentFlag.AlignVCenter)
        line.addWidget(delete_button, 0, Qt.AlignmentFlag.AlignVCenter)
        return row
