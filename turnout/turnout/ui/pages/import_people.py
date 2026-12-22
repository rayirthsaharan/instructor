"""Import volunteers from a CSV file: choose a file, read the preview, import the ready rows."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QVBoxLayout, QWidget

from turnout.services.csv_import import ImportPreview
from turnout.ui.pages.base import Screen
from turnout.ui.pages.people_parts import (
    PageFrame,
    actions_row,
    ask_open_path,
    ask_save_path,
    section,
    undo_then,
)
from turnout.ui.widgets import Button, Checkbox, Column, DataTable, EmptyState, Label, Notice

EXAMPLE_CSV = (
    "Name,Email,Phone,Birth date,Area,Emergency contact,Emergency phone,Skills,Interests\n"
    "Alex Rivera,alex.rivera@example.org,(555) 555-0101,3/14/1996,Eastside,"
    "Sam Rivera,(555) 555-0102,Tutoring;Spanish,Education\n"
    "Jamie Park,jamie.park@example.org,555-555-0103,11/2/2001,Mill Creek,,,Driving,Environment\n"
)
CSV_PATTERN = "CSV files (*.csv *.txt)"
MAX_LISTED = 30  # problem rows spelled out below the table


class ImportPeopleScreen(Screen):
    """A safe import: nothing is saved until the preview has been read."""

    title = "Import people"
    help_topic = "people"
    menu_key = "people"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.preview: ImportPreview | None = None
        self.frame = PageFrame(
            self,
            "Import people",
            "Choose a CSV file from a spreadsheet. Turnout shows what it will do first.",
        )
        self.setAcceptDrops(True)
        self.as_applicants = Checkbox("Add everyone as applicants")
        self.as_applicants.toggled.connect(lambda _on: self._draw() if self.preview else None)
        self.choose = Button("Choose a file", "primary", on_click=self.choose_file)
        self.example = Button("Download an example file", "link", on_click=self.save_example)
        self.frame.add(actions_row(self.choose, self.example))
        self.frame.add(self.as_applicants)
        self.frame.add(
            Label(
                "You can also drop a file anywhere on this page. Columns Turnout knows: name, "
                "email, phone, birth date, area, emergency contact, emergency phone, skills, "
                "interests. Other columns are ignored.",
                "small",
                "quiet",
                wrap=True,
            )
        )
        self.import_button: Button | None = None

    # ----- showing
    def on_show(self, params: dict[str, Any]) -> None:
        """Start clean, ready for a file."""
        self.clear_notices()
        self.preview = None
        self.as_applicants.setChecked(bool(params.get("as_applicants", False)))
        self._draw()

    def snapshot(self) -> dict[str, Any]:
        """Back reopens the import screen empty."""
        return {"as_applicants": self.as_applicants.isChecked()}

    def focus_target(self) -> QWidget:
        """The Choose a file button."""
        return self.choose

    # ----- choosing a file
    def choose_file(self) -> None:
        """Ask for a file and show its preview."""
        path = ask_open_path(self, "Choose a CSV file", CSV_PATTERN)
        if path:
            self.load(Path(path))

    def load(self, path: Path) -> None:
        """Read a file into a preview. Nothing is saved yet."""
        self.clear_notices()
        self.preview = self.ctx.csv_import.preview_file(path)
        self.import_button = None
        self._draw()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        """Accept a dragged file."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        """Read the first dropped file if it is a CSV."""
        urls = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if not urls:
            return
        path = Path(urls[0])
        if path.suffix.lower() not in (".csv", ".txt"):
            self.clear_notices()
            self.notice_box.addWidget(
                Notice(
                    "error", "That is not a CSV file. Save the spreadsheet as CSV and try again."
                )
            )
            return
        event.acceptProposedAction()
        self.load(path)

    def save_example(self) -> None:
        """Save a small example the person can open in a spreadsheet and copy."""
        path = ask_save_path(self, "Save example file", "turnout-example.csv", CSV_PATTERN)
        if not path:
            return
        try:
            Path(path).write_text(EXAMPLE_CSV, encoding="utf-8-sig")
        except OSError:
            self.frame.notice("error", "The example could not be saved. Choose another folder.")
            return
        self.frame.notice("success", "Example saved. Open it in a spreadsheet to see the columns.")

    # ----- the preview
    def _draw(self) -> None:
        layout = self.frame.fresh()
        p = self.preview
        self.choose.set_variant("outline" if p and p.ready_count else "primary")
        self.choose.setText("Choose a different file" if p else "Choose a file")
        if p is None:
            state = EmptyState(
                "No file chosen",
                "Choose a file to see which rows are ready and which need fixing.",
            )
            layout.addWidget(state)
            return
        if p.problem:
            layout.addWidget(Notice("error", p.problem))
            return
        layout.addWidget(Label(p.summary, "h2", wrap=True))
        if p.extra_columns:
            layout.addWidget(Notice("info", "Ignored columns: " + ", ".join(p.extra_columns) + "."))
        layout.addWidget(self._table(p))
        self._problems(layout, p)
        label = self._import_label(p)
        self.import_button = Button(label, "primary", on_click=self.commit)
        self.import_button.setEnabled(p.ready_count > 0)
        layout.addWidget(self.import_button, 0, Qt.AlignmentFlag.AlignLeft)
        if not p.ready_count:
            layout.addWidget(
                Label("No rows are ready yet. Fix the file and choose it again.", "small", "quiet")
            )

    def _import_label(self, p: ImportPreview) -> str:
        noun = "applicant" if self.as_applicants.isChecked() else "person"
        plural = "applicants" if self.as_applicants.isChecked() else "people"
        return f"Import {p.ready_count} {noun if p.ready_count == 1 else plural}"

    def _table(self, p: ImportPreview) -> DataTable:
        table = DataTable(
            [
                Column("Name"),
                Column("Row", numeric=True),
                Column("Result"),
                Column("Messages", stretch=True),
            ],
            "Import preview",
        )
        rows = [
            (
                r.draft.name,
                r.line,
                "Ready" if r.ready else "Needs fixing",
                " ".join(i.message for i in r.issues),
            )
            for r in p.rows
        ]
        table.set_rows(rows, [r.line for r in p.rows])
        return table

    def _problems(self, layout: QVBoxLayout, p: ImportPreview) -> None:
        bad = [r for r in p.rows if not r.ready]
        if not bad:
            return
        inner = section(layout, "What to fix")
        for r in bad[:MAX_LISTED]:
            text = f"Row {r.line}, {r.draft.name or 'no name'}: " + " ".join(
                i.message for i in r.issues
            )
            inner.addWidget(Label(text, "body", wrap=True))
        if len(bad) > MAX_LISTED:
            inner.addWidget(
                Label(f"And {len(bad) - MAX_LISTED} more rows. Fix these first.", "small", "quiet")
            )

    def commit(self) -> None:
        """Import the ready rows, then offer Undo."""
        if self.preview is None:
            return
        result = self.ctx.csv_import.commit(self.preview, self.as_applicants.isChecked())
        if not result.ok:
            self.frame.notice("error", " ".join(e.message for e in result.errors))
            return
        self.preview = None
        self.import_button = None
        self._draw()
        self.frame.notice("success", result.message)
        undo_then(self, result, lambda: self.frame.notice("info", "Import undone."))
