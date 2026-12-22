"""Writes one volunteer's service record: verified hours, a total and a signature line."""

from __future__ import annotations

from pathlib import Path

from turnout.services.report_views import ServiceRecord
from turnout.ui.pdf import PdfColumn, PdfDocument


def write_service_record(record: ServiceRecord, path: Path) -> int:
    """Write the record as a PDF and return the page count.

    The signature line comes from the service so the printed words match the screen.
    """
    doc = PdfDocument(
        f"Service record for {record.name}",
        f"{record.org_name}. Made with Turnout.",
    )
    doc.add_title(f"Service record for {record.name}", f"{record.org_name}, {record.period_label}")
    numbers = [(record.total_label, "verified")]
    if record.goal_label:
        numbers.append((record.goal_label.removeprefix("Goal: "), "goal"))
    doc.add_key_numbers(numbers)
    if record.rows:
        doc.add_heading("Shifts")
        doc.add_table(
            [
                PdfColumn("Date"),
                PdfColumn("Shift"),
                PdfColumn("Place"),
                PdfColumn("Role"),
                PdfColumn("Hours", numeric=True),
            ],
            [[r.day_label, r.title, r.place, r.role, r.hours_label] for r in record.rows],
        )
    else:
        doc.add_paragraph("No attended shifts are recorded yet.")
    for note in [*record.footnotes, record.generated_label + "."]:
        doc.add_note(note)
    doc.add_paragraph("\n")  # room above the line to sign
    doc.add_heading("Signature")
    doc.add_paragraph("\n" + record.signature_line)
    return doc.write(path)
