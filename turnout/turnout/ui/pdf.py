"""Paginated PDF documents on Letter paper, drawn with the same fonts and charts as the screen.

Build a ``PdfDocument``, add blocks in reading order, then ``write``. Tables break across
pages with the header repeated, long paragraphs break between lines, and every page ends
with a footer reading "Page x of y". Reports and the service record both use this.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter, QPdfWriter

from turnout.ui.theme import STANDARD, Theme
from turnout.ui.widgets.chart import ChartSpec, ChartStyle, chart_height, paint_bar_chart

DPI = 96  # layout units are CSS pixels, so screen and paper share one set of numbers
PAGE_W, PAGE_H = 8.5 * DPI, 11 * DPI
MARGIN = 0.75 * DPI
CONTENT_W = PAGE_W - 2 * MARGIN
FOOTER_H = 28.0
PRINT = Theme("standard", STANDARD)  # paper always uses the standard palette at 100% text
_RESOLUTION = 300  # device dots per inch of the PDF itself

Painter = Callable[[QPainter, float, float], None]  # (painter, left edge, top edge)


@dataclass
class _Piece:
    """One unbreakable block of a page, with its height and how to draw it."""

    height: float
    paint: Painter
    header: _Piece | None = None  # table header to repeat when this row starts a new page
    keep_with_next: bool = False  # headings never end a page on their own
    gap_after: float = 0.0


@dataclass(frozen=True)
class PdfColumn:
    """A table column. ``numeric`` columns are right aligned."""

    title: str
    numeric: bool = False


@dataclass
class PdfDocument:
    """Collects blocks, then lays them out on Letter pages."""

    title: str
    footer_text: str = ""
    _pieces: list[_Piece] = field(default_factory=list)

    # ----- blocks
    def add_title(self, text: str, subtitle: str = "") -> None:
        """Big heading, optionally with a quiet line under it."""
        font = _font("h1")
        lines = _wrap(text, font, CONTENT_W)
        line_h = PRINT.line_height("h1")

        def paint(p: QPainter, x: float, y: float) -> None:
            p.setFont(font)
            p.setPen(PRINT.color("ink"))
            for i, line in enumerate(lines):
                p.drawText(
                    QRectF(x, y + i * line_h, CONTENT_W, line_h),
                    int(Qt.AlignmentFlag.AlignVCenter),
                    line,
                )

        self._pieces.append(_Piece(line_h * len(lines), paint, keep_with_next=True, gap_after=4))
        if subtitle:
            self.add_paragraph(subtitle, quiet=True)
        self._pieces[-1].gap_after = 16

    def add_heading(self, text: str) -> None:
        """Section heading; stays with the block that follows."""
        font = _font("h2")
        height = PRINT.line_height("h2")

        def paint(p: QPainter, x: float, y: float) -> None:
            p.setFont(font)
            p.setPen(PRINT.color("ink"))
            p.drawText(QRectF(x, y, CONTENT_W, height), int(Qt.AlignmentFlag.AlignVCenter), text)

        self._pieces.append(_Piece(height, paint, keep_with_next=True, gap_after=8))

    def add_paragraph(self, text: str, quiet: bool = False) -> None:
        """Body text, wrapped to the page width and allowed to break between lines."""
        font = _font("body")
        line_h = PRINT.line_height("body")
        color = PRINT.color("quiet" if quiet else "ink")
        lines = _wrap(text, font, CONTENT_W)
        for i, line in enumerate(lines):

            def paint(p: QPainter, x: float, y: float, line: str = line) -> None:
                p.setFont(font)
                p.setPen(color)
                p.drawText(
                    QRectF(x, y, CONTENT_W, line_h), int(Qt.AlignmentFlag.AlignVCenter), line
                )

            last = i == len(lines) - 1
            self._pieces.append(_Piece(line_h, paint, gap_after=12 if last else 0))

    def add_key_numbers(self, items: Sequence[tuple[str, str]]) -> None:
        """A row of big numbers with labels, such as "760 hours served"."""
        number_font, label_font = _font("key_number"), _font("body")
        number_m, label_m = QFontMetricsF(number_font), QFontMetricsF(label_font)
        height = PRINT.line_height("key_number")

        def paint(p: QPainter, x: float, y: float) -> None:
            cursor = x
            for value, label in items:
                p.setFont(number_font)
                p.setPen(PRINT.color("ink"))
                p.drawText(QPointF(cursor, y + height * 0.78), value)
                cursor += number_m.horizontalAdvance(value) + 8
                p.setFont(label_font)
                p.setPen(PRINT.color("quiet"))
                p.drawText(QPointF(cursor, y + height * 0.78), label)
                cursor += label_m.horizontalAdvance(label) + 36

        self._pieces.append(_Piece(height, paint, gap_after=14))

    def add_chart(self, spec: ChartSpec) -> None:
        """A bar chart, drawn by the same function as the screen chart."""
        style = ChartStyle(PRINT, bar=22.0, gap=8.0, plot_height=220.0, paper=True)
        height = chart_height(spec, style)

        def paint(p: QPainter, x: float, y: float) -> None:
            paint_bar_chart(p, QRectF(x, y, CONTENT_W, height), spec, style)

        self._pieces.append(_Piece(height, paint, gap_after=16))

    def add_table(self, columns: Sequence[PdfColumn], rows: Sequence[Sequence[str]]) -> None:
        """A table that breaks across pages; the header repeats on each page."""
        widths = _column_widths(columns, rows)
        row_h = 28.0
        head_font, row_font = _font("table_head"), _font("table")

        def draw_row(
            p: QPainter, x: float, y: float, cells: Sequence[str], font: QFont, rule: str
        ) -> None:
            p.setFont(font)
            p.setPen(PRINT.color("ink"))
            metrics = QFontMetricsF(font)
            left = x
            for column, width, text in zip(columns, widths, cells, strict=True):
                shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, width - 8)
                align = (
                    Qt.AlignmentFlag.AlignRight if column.numeric else Qt.AlignmentFlag.AlignLeft
                )
                p.drawText(
                    QRectF(left, y, width - 4, row_h),
                    int(align | Qt.AlignmentFlag.AlignVCenter),
                    shown,
                )
                left += width
            p.fillRect(QRectF(x, y + row_h - 1, CONTENT_W, 1), PRINT.color(rule))

        header = _Piece(
            row_h, lambda p, x, y: draw_row(p, x, y, [c.title for c in columns], head_font, "ink")
        )
        header.keep_with_next = True
        self._pieces.append(header)
        for cells in rows:

            def paint_row(p: QPainter, x: float, y: float, c: Sequence[str] = cells) -> None:
                draw_row(p, x, y, c, row_font, "line")

            self._pieces.append(_Piece(row_h, paint_row, header=header))
        self._pieces[-1].gap_after = 14

    def add_note(self, text: str) -> None:
        """Small quiet text such as sources and footnotes."""
        font = _font("small")
        line_h = PRINT.line_height("small")
        for line in _wrap(text, font, CONTENT_W):

            def paint(p: QPainter, x: float, y: float, line: str = line) -> None:
                p.setFont(font)
                p.setPen(PRINT.color("quiet"))
                p.drawText(
                    QRectF(x, y, CONTENT_W, line_h), int(Qt.AlignmentFlag.AlignVCenter), line
                )

            self._pieces.append(_Piece(line_h, paint))

    # ----- output
    def paginate(self) -> list[list[tuple[_Piece, float]]]:
        """Place pieces on pages; returns, per page, each piece and its top edge."""
        top, bottom = MARGIN, PAGE_H - MARGIN - FOOTER_H
        pages: list[list[tuple[_Piece, float]]] = [[]]
        y = top
        for index, piece in enumerate(self._pieces):
            need = piece.height
            if piece.keep_with_next and index + 1 < len(self._pieces):
                need += piece.gap_after + self._pieces[index + 1].height
            if y + need > bottom and y > top:
                pages.append([])
                y = top
                if piece.header is not None:
                    pages[-1].append((piece.header, y))
                    y += piece.header.height
            pages[-1].append((piece, y))
            y += piece.height + piece.gap_after
        return pages

    def write(self, path: Path) -> int:
        """Write the PDF to ``path`` and return the number of pages."""
        pages = self.paginate()
        writer = QPdfWriter(str(path))
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Point)
        writer.setResolution(_RESOLUTION)
        writer.setTitle(self.title)
        writer.setCreator("Turnout")
        painter = QPainter(writer)
        painter.scale(_RESOLUTION / DPI, _RESOLUTION / DPI)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for number, page in enumerate(pages, start=1):
            if number > 1:
                writer.newPage()
            for piece, y in page:
                piece.paint(painter, MARGIN, y)
            self._footer(painter, number, len(pages))
        painter.end()
        return len(pages)

    def _footer(self, painter: QPainter, number: int, total: int) -> None:
        font = _font("caption")
        painter.setFont(font)
        painter.setPen(PRINT.color("quiet"))
        top = PAGE_H - MARGIN - FOOTER_H + 6
        rect = QRectF(MARGIN, top, CONTENT_W, FOOTER_H - 6)
        painter.fillRect(QRectF(MARGIN, top - 6, CONTENT_W, 1), PRINT.color("line"))
        painter.drawText(
            rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.footer_text
        )
        painter.drawText(
            rect,
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
            f"Page {number} of {total}",
        )


def _font(role: str) -> QFont:
    """Font for paper: whole pixel sizes, so the PDF's own dpi never rescales text."""
    return PRINT.font(role, whole_pixels=True)


def _wrap(text: str, font: QFont, width: float) -> list[str]:
    """Break ``text`` into lines no wider than ``width`` (paragraph breaks are kept)."""
    metrics = QFontMetricsF(font)
    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        for word in paragraph.split():
            trial = f"{current} {word}".strip()
            if current and metrics.horizontalAdvance(trial) > width:
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
    return lines


def _column_widths(columns: Sequence[PdfColumn], rows: Sequence[Sequence[str]]) -> list[float]:
    """Number columns fit their contents; the first (name) column takes what is left."""
    metrics = QFontMetricsF(_font("table_head"))
    body = QFontMetricsF(_font("table"))
    widths = []
    for i, column in enumerate(columns):
        wanted = max(
            [metrics.horizontalAdvance(column.title)] + [body.horizontalAdvance(r[i]) for r in rows]
        )
        widths.append(wanted + 24)
    fixed = sum(widths[1:])
    widths[0] = max(CONTENT_W - fixed, 80.0)
    scale = CONTENT_W / sum(widths)
    return [w * scale for w in widths] if scale < 1 else widths
