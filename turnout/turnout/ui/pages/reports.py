"""Reports: choices on the left, the report on the right, updated at once."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.services.report_views import ReadyMade, ReportResult, ReportSpec, SavedReport
from turnout.services.results import Undo
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.pages.reports_choices import ChoicePane
from turnout.ui.pages.reports_export import ask_save_path, file_name, saved_notice
from turnout.ui.pages.reports_saved import SavedReports
from turnout.ui.pages.reports_view import ReportView
from turnout.ui.report_pdf import write_report_pdf
from turnout.ui.widgets import (
    Button,
    ChipSelect,
    Field,
    Label,
    Notice,
    ScrollPage,
    SectionCard,
    TextInput,
)


class ReportsScreen(Screen):
    """The report builder. Every change to a choice runs the report again."""

    title = "Reports"
    help_topic = "reports"

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._quiet = True
        self._preset = ""
        self._title = ""
        self._ready: dict[str, ReadyMade] = {}
        self.result: ReportResult | None = None
        t = theme.current()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.choices = ChoicePane(self.how_this_works_button())
        self.choices.edited.connect(self._on_edited)
        self.choices.settings_requested.connect(lambda: self.go("settings"))
        outer.addWidget(self.choices)
        right = ScrollPage()
        right.content.setSpacing(t.space(5))
        outer.addWidget(right, 1)
        right.content.addLayout(self.notice_box)
        self.save_card = self._build_save_card()
        right.content.addWidget(self.save_card)
        self.view = ReportView()
        right.content.addWidget(self.view)
        self.csv_button = Button("Export CSV", "outline")
        self.csv_button.clicked.connect(self.export_csv)
        right.content.addWidget(self.csv_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.ready_box = QVBoxLayout()
        self.ready_box.setSpacing(t.space(1.5))
        self.ready_box.addWidget(Label("Ready-made reports", "label"))
        self.ready_chips = ChipSelect([], exclusive=True)
        self.ready_box.addWidget(self.ready_chips)
        self.decision = Label("", "small", "quiet", wrap=True)
        self.ready_box.addWidget(self.decision)
        right.content.addLayout(self.ready_box)
        self.saved = SavedReports(self._open_saved, self._delete_saved)
        right.content.addWidget(self.saved)
        self.save_button = Button("Save report", "outline")
        self.pdf_button = Button("Export PDF", "primary")
        self.save_button.clicked.connect(self.open_save_card)
        self.pdf_button.clicked.connect(self.export_pdf)
        self._quiet = False

    def _build_save_card(self) -> SectionCard:
        card = SectionCard("Save this report")
        self.name_input = TextInput("For example, Board report")
        self.name_field = Field("Report name", self.name_input)
        card.body.addWidget(self.name_field)
        row = QHBoxLayout()
        confirm = Button("Save", "primary")
        cancel = Button("Cancel", "link")
        row.addWidget(confirm)
        row.addWidget(cancel)
        row.addStretch(1)
        card.body.addLayout(row)
        confirm.clicked.connect(self.save_report)
        cancel.clicked.connect(self.close_save_card)
        self.name_input.returnPressed.connect(self.save_report)
        card.hide()
        return card

    # ----- page protocol
    def top_actions(self) -> list[QWidget]:
        """Save report and Export PDF (the one primary button)."""
        return [self.save_button, self.pdf_button]

    def focus_target(self) -> QWidget:
        """The measure box."""
        return self.choices.measure

    def snapshot(self) -> dict[str, Any]:
        """The choices, so Back returns to the same report."""
        return {"spec": self._spec()}

    def on_show(self, params: dict[str, Any]) -> None:
        """Fill the choices (from ``spec`` when Back or a link gives one), then run."""
        self._quiet = True
        self.clear_notices()
        self.close_save_card()
        first, last = self.ctx.reports.default_range()
        self.choices.set_clock(self.ctx.clock.today(), (first, last))
        self._fill_lists()
        spec = params.get("spec")
        if not isinstance(spec, ReportSpec):
            spec = ReportSpec(start=first, end=last)
        self._set_choices(spec)
        self._quiet = False
        self.refresh()

    # ----- loading the choices
    def _fill_lists(self) -> None:
        self.choices.set_value_text(self._value_text())
        self._ready = {r.key: r for r in self.ctx.reports.ready_made()}
        chips = ChipSelect([(r.key, r.name) for r in self._ready.values()], exclusive=True)
        chips.setAccessibleName("Ready-made reports")
        chips.changed.connect(self._on_ready_made)
        self.ready_box.replaceWidget(self.ready_chips, chips)
        self.ready_chips.deleteLater()
        self.ready_chips = chips
        rows = self.ctx.programs.overview().rows
        self.choices.set_programs([(str(r.program_id), r.name) for r in rows])
        self.saved.show_reports(self.ctx.reports.saved_reports())

    def _value_text(self) -> str:
        cfg = self.ctx.settings.get()
        return f"${cfg.hourly_value:,.2f} an hour ({cfg.value_source})"

    def _set_choices(self, spec: ReportSpec) -> None:
        self.choices.set_spec(spec)
        self._preset, self._title = spec.preset, spec.title
        self._show_ready_made()

    def _show_ready_made(self) -> None:
        self._quiet = True
        self.ready_chips.set_selected([self._preset] if self._preset in self._ready else [])
        self._quiet = False
        ready = self._ready.get(self._preset)
        self.decision.setText(ready.decision if ready else "")
        self.decision.setVisible(ready is not None)

    # ----- reacting to choices
    def _spec(self) -> ReportSpec:
        return self.choices.spec(self._preset, self._title)

    def _on_edited(self) -> None:
        """A choice was changed by hand, so a ready-made name and its notes no longer fit."""
        if self._quiet:
            return
        self._preset = self._title = ""
        self._show_ready_made()
        self.refresh()

    def _on_ready_made(self) -> None:
        chosen = self.ready_chips.selected()
        if self._quiet:
            return
        if not chosen:
            self._show_ready_made()  # a chip cannot be switched off; picking another replaces it
            return
        self._quiet = True
        self._set_choices(self._ready[chosen[0]].spec)
        self._quiet = False
        self.refresh()

    # ----- running
    def refresh(self) -> None:
        """Run the report with the current choices and show it. Bad dates show an error."""
        spec = self._spec()
        if spec.start > spec.end:
            self.choices.set_date_error(
                "The end date is before the start date. Choose a later end date."
            )
            return
        self.choices.set_date_error("")
        self.result = self.ctx.reports.run(spec)
        self.view.show_result(self.result)
        self.choices.set_value_text(self._value_text())

    # ----- saving
    def open_save_card(self) -> None:
        """Show the name box under the buttons and move the keyboard to it."""
        self.clear_notices()
        self.name_input.setText(self._title if self._title else "")
        self.name_field.clear_messages()
        self.save_card.show()
        self.name_input.setFocus(Qt.FocusReason.OtherFocusReason)

    def close_save_card(self) -> None:
        """Hide the name box."""
        self.save_card.hide()

    def save_report(self) -> None:
        """Save the current choices under the typed name."""
        result = self.ctx.reports.save(self.name_input.text(), self._spec())
        if not result.ok:
            self.name_field.set_error(
                result.errors[0].message if result.errors else "Check the name."
            )
            self.name_input.setFocus()
            return
        self.close_save_card()
        self.saved.show_reports(self.ctx.reports.saved_reports())
        self.clear_notices()
        self.notice_box.addWidget(Notice("success", result.message or "Report saved."))

    def _open_saved(self, report: SavedReport) -> None:
        self._quiet = True
        self._set_choices(report.spec)
        self._title = report.name
        self._quiet = False
        self.refresh()
        self.clear_notices()
        self.notice_box.addWidget(
            Notice("info", f"Opened {report.name}. Change the dates to run it again.")
        )

    def _delete_saved(self, report: SavedReport) -> None:
        result = self.ctx.reports.delete_saved(report.report_id)
        self.saved.show_reports(self.ctx.reports.saved_reports())
        if not result.ok:
            self.show_result(result, {}, lambda: None)
            return
        self.clear_notices()
        undo = Undo(f"Undo delete {report.name}", lambda: self._restore_saved(report))
        if self.app.shell is not None:
            self.app.shell.offer_undo(f"Deleted {report.name}.", undo)

    def _restore_saved(self, report: SavedReport) -> None:
        self.ctx.reports.save(report.name, report.spec)
        self.saved.show_reports(self.ctx.reports.saved_reports())

    # ----- exporting
    def _export(self, kind: str, extension: str, writer: Any) -> None:
        if self.result is None:
            return
        self.clear_notices()
        stem = f"{self.result.title}, {self.result.date_label}"
        path = ask_save_path(
            self, f"Export {kind}", file_name(stem, extension), f"{kind} files (*.{extension})",
            self.app.paths.home,
        )  # fmt: skip
        if path is None:
            return
        try:
            detail = writer(self.result, path)
        except OSError:
            self.notice_box.addWidget(
                Notice("error", "Turnout could not save there. Choose another folder.")
            )
            return
        self.notice_box.addWidget(saved_notice(path, detail))

    def export_pdf(self) -> None:
        """Save the report as a PDF with the organization name and date."""

        def write(result: ReportResult, path: Any) -> str:
            pages = write_report_pdf(result, path)
            return f"{pages} page." if pages == 1 else f"{pages} pages."

        self._export("PDF", "pdf", write)

    def export_csv(self) -> None:
        """Save the report as a CSV file that opens in a spreadsheet."""

        def write(result: ReportResult, path: Any) -> str:
            self.ctx.reports.write_csv(result, path)
            return ""

        self._export("CSV", "csv", write)
