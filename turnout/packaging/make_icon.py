"""Draws the Turnout app icon (a strip of places, the last two still open) and saves it.

Run it from the turnout folder:  python packaging/make_icon.py
It writes icon.png, icon.ico (Windows) and icon.icns (Mac) next to this file. The colors are the
ink and high-vis colors from turnout/ui/theme.py, so the icon always matches the app.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

from turnout.ui.theme import STANDARD  # noqa: E402

HERE = Path(__file__).resolve().parent
INK = QColor(STANDARD.ink)
GROUND = QColor(STANDARD.surface)
HIGH_VIS = QColor(STANDARD.high_vis)
PLACES = 5  # the strip is five places
FILLED = 3  # three are taken (solid ink), two are still open (high-vis with an ink outline)


def draw(size: int) -> QImage:
    """Draw the icon at one size: a light tile with the strip of places across the middle."""
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(GROUND)
    painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
    painter.setPen(QPen(INK, size * 0.04))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(
        QRectF(0, 0, size, size).adjusted(size * 0.02, size * 0.02, -size * 0.02, -size * 0.02),
        size * 0.2,
        size * 0.2,
    )
    painter.setPen(Qt.PenStyle.NoPen)
    margin = size * 0.14
    gap = size * 0.035
    block_w = (size - 2 * margin - gap * (PLACES - 1)) / PLACES
    block_h = size * 0.34
    top = (size - block_h) / 2
    for i in range(PLACES):
        rect = QRectF(margin + i * (block_w + gap), top, block_w, block_h)
        radius = block_w * 0.18
        if i < FILLED:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(INK)
            painter.drawRoundedRect(rect, radius, radius)
        else:
            painter.setPen(QPen(INK, size * 0.03))
            painter.setBrush(HIGH_VIS)
            inset = size * 0.015
            painter.drawRoundedRect(rect.adjusted(inset, inset, -inset, -inset), radius, radius)
    painter.end()
    return image


def png_bytes(image: QImage) -> bytes:
    """The image as PNG bytes."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data.data())


def write_ico(path: Path, sizes: tuple[int, ...]) -> None:
    """A Windows icon holding one PNG per size (Windows Vista and later read this)."""
    pngs = [png_bytes(draw(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for size, data in zip(sizes, pngs, strict=True):
        wide = 0 if size >= 256 else size  # 0 means 256 in the format
        entries += struct.pack("<BBBBHHII", wide, wide, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path.write_bytes(header + entries + b"".join(pngs))


def write_icns(path: Path) -> None:
    """A Mac icon: PNG chunks for 128, 256, 512 and 1024 pixels."""
    chunks = b""
    for kind, size in ((b"ic07", 128), (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024)):
        data = png_bytes(draw(size))
        chunks += kind + struct.pack(">I", len(data) + 8) + data
    path.write_bytes(b"icns" + struct.pack(">I", len(chunks) + 8) + chunks)


def main() -> int:
    """Write all three icon files."""
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    (HERE / "icon.png").write_bytes(png_bytes(draw(512)))
    write_ico(HERE / "icon.ico", (16, 32, 48, 64, 128, 256))
    write_icns(HERE / "icon.icns")
    print("Wrote icon.png, icon.ico and icon.icns in", HERE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
