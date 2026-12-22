"""PDF pagination (repeated header, footer x of y, fonts) and the global exception hook."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QSize
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication

from turnout.ui.errors import PLAIN_MESSAGE, install_excepthook
from turnout.ui.pdf import CONTENT_W, MARGIN, PAGE_H, PdfColumn, PdfDocument
from turnout.ui.widgets import ChartSeries, ChartSpec


def build(rows: int) -> PdfDocument:
    doc = PdfDocument("Report", "Riverbend Community Services. Made with Turnout.")
    doc.add_title(
        "The food pantry earned over half of all volunteer hours", "January to March 2027"
    )
    doc.add_key_numbers(
        [("760", "hours served"), ("58", "volunteers"), ("$27,466", "estimated value")]
    )
    doc.add_chart(ChartSpec(["Food pantry", "Tutoring"], [ChartSeries("Hours", [412, 188])]))
    doc.add_heading("By program")
    doc.add_table(
        [PdfColumn("Program"), PdfColumn("Hours", True)],
        [(f"Program number {i}", str(i * 10)) for i in range(rows)],
    )
    doc.add_paragraph("People who served in two programs are counted once. " * 5)
    doc.add_note("Hourly value: Independent Sector, 2025.")
    return doc


def test_short_document_is_one_page(tmp_path: Path, qapp: QApplication) -> None:
    path = tmp_path / "short.pdf"
    assert build(4).write(path) == 1
    assert path.read_bytes().startswith(b"%PDF")


def test_long_table_breaks_across_pages_with_repeated_header_and_footer(
    tmp_path: Path, qapp: QApplication
) -> None:
    doc = build(90)
    pages = doc.paginate()
    assert len(pages) >= 3
    path = tmp_path / "long.pdf"
    assert doc.write(path) == len(pages)
    pdf = QPdfDocument()
    pdf.load(str(path))
    assert pdf.pageCount() == len(pages)
    for number in range(len(pages)):
        text = pdf.getAllText(number).text()
        assert f"Page {number + 1} of {len(pages)}" in text
        assert "Riverbend Community Services" in text  # footer on every page
        if number > 0:
            assert "Program" in text and "Hours" in text  # repeated table header
    assert pdf.getAllText(0).text().startswith("The food pantry")
    image = pdf.render(0, QSize(816, 1056))
    assert not image.isNull()


def test_no_piece_crosses_the_footer_or_the_margins(qapp: QApplication) -> None:
    for page in build(90).paginate():
        for piece, top in page:
            assert top >= MARGIN - 0.01
            assert top + piece.height <= PAGE_H - MARGIN + 0.01
    assert pytest.approx(7.0 * 96) == CONTENT_W


def test_a_heading_never_ends_a_page(qapp: QApplication) -> None:
    doc = PdfDocument("x")
    for _ in range(36):
        doc.add_paragraph("A line of text.")
    doc.add_heading("Heading near the bottom")
    doc.add_paragraph("Following line.")
    pages = doc.paginate()
    last_of_first = pages[0][-1][0]
    assert last_of_first.keep_with_next is False


def test_hook_logs_shows_plain_message_and_keeps_running(
    tmp_path: Path, qapp: QApplication
) -> None:
    log = tmp_path / "logs" / "turnout.log"
    shown: list[str] = []
    old = sys.excepthook
    try:
        install_excepthook(log, shown.append)
        try:
            raise ValueError("boom with a secret path")
        except ValueError:
            sys.excepthook(*sys.exc_info())
        assert shown == [PLAIN_MESSAGE.format(path=log)]
        assert "boom" not in shown[0]  # the person sees plain words, the log has the detail
        for handler in logging.getLogger("turnout").handlers:
            handler.flush()
        text = log.read_text(encoding="utf-8")
        assert "ValueError: boom with a secret path" in text and "Traceback" in text
        # a second error still works: the app stayed open
        try:
            raise RuntimeError("again")
        except RuntimeError:
            sys.excepthook(*sys.exc_info())
        assert len(shown) == 2
    finally:
        sys.excepthook = old
        logger = logging.getLogger("turnout")
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)


def test_hook_does_not_loop_when_the_dialog_itself_fails(
    tmp_path: Path, qapp: QApplication
) -> None:
    log = tmp_path / "turnout.log"
    old = sys.excepthook
    calls: list[int] = []

    def notify(message: str) -> None:
        calls.append(1)
        try:
            raise RuntimeError("error inside the dialog")
        except RuntimeError:
            sys.excepthook(*sys.exc_info())

    try:
        install_excepthook(log, notify)
        try:
            raise ValueError("first")
        except ValueError:
            sys.excepthook(*sys.exc_info())
        assert calls == [1]
    finally:
        sys.excepthook = old
        logger = logging.getLogger("turnout")
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)
