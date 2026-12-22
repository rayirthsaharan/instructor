"""My hours: progress toward the goal, every shift that counted, and a printable service record."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QWidget

from turnout.ui.pages.base import Screen
from turnout.ui.pages.reports_export import ask_save_path, file_name, saved_notice
from turnout.ui.pages.volunteer_common import (
    ProgressCard,
    add_heading,
    build_body,
    clear_layout,
    column_layout,
)
from turnout.ui.service_record_pdf import write_service_record
from turnout.ui.widgets import Button, Column, DataTable, EmptyState, Notice

COLUMNS = [
    Column("Date"),
    Column("Shift", stretch=True),
    Column("Role"),
    Column("Hours", numeric=True),
    Column("Status"),
]


class MyHoursScreen(Screen):
    """Shows hours and history; Print service record writes a PDF with a signature line."""

    title = "My hours"
    help_topic = "my_hours"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.body_scroll = build_body(self)
        self.heading, self.subheading = add_heading(self, self.body_scroll, "My hours")
        self.card = ProgressCard("Hours toward your goal")
        self.body_scroll.content.addWidget(self.card)
        self.print_button = Button("Print service record", "primary")
        self.print_button.clicked.connect(self.print_record)
        self.body_scroll.content.addWidget(self.print_button)
        self.list_box = QWidget()
        self.list_layout = column_layout(self.list_box)
        self.body_scroll.content.addWidget(self.list_box)
        self.body_scroll.content.addStretch(1)
        self.table: DataTable | None = None

    def focus_target(self) -> QWidget:
        """The print button."""
        return self.print_button

    def on_show(self, params: dict[str, Any]) -> None:
        """Load hours and history."""
        self.clear_notices()
        self.refresh()

    def refresh(self) -> None:
        """Rebuild the progress card and the history table."""
        clear_layout(self.list_layout)
        self.table = None
        hours = self.ctx.volunteer.hours(self.session) if self.session else None
        if hours is None:
            self.card.hide()
            self.print_button.hide()
            self.list_layout.addWidget(
                EmptyState("Sign in as a volunteer", "My hours is for volunteers.")
            )
            return
        self.card.show()
        self.print_button.show()
        spoken = f"{hours.total_label} {hours.goal_label}".strip()
        self.card.show_progress(
            hours.progress_share, 1.0 if hours.goal_label else None, hours.total_label,
            hours.goal_label, spoken,
        )  # fmt: skip
        count = len(hours.rows)
        self.card.show_side("Shifts that counted", f"{count} {'shift' if count == 1 else 'shifts'}")
        if not hours.rows:
            self.list_layout.addWidget(EmptyState("No hours yet", hours.empty_text))
            return
        self.table = DataTable(COLUMNS, "Shifts that counted")
        self.table.set_rows(
            [
                (
                    r.date_label,
                    r.title,
                    r.role_name,
                    r.hours_label.removesuffix(" hours"),
                    r.status_label,
                )
                for r in hours.rows
            ]
        )
        self.list_layout.addWidget(self.table)

    def print_record(self) -> None:
        """Ask where to save, then write the service record PDF and offer to open the folder."""
        record = self.ctx.volunteer.service_record(self.session) if self.session else None
        if record is None:
            return
        self.clear_notices()
        name = file_name(f"Service record {record.name}", "pdf")
        path = ask_save_path(
            self, "Save service record", name, "PDF files (*.pdf)", self.app.paths.home
        )
        if path is None:
            return
        try:
            pages = write_service_record(record, path)
        except OSError:
            self.notice_box.addWidget(
                Notice("error", "Turnout could not save there. Choose another folder.")
            )
            return
        self.notice_box.addWidget(
            saved_notice(path, f"{pages} {'page' if pages == 1 else 'pages'}.")
        )
