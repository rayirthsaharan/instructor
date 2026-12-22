"""Saving files: the save dialog, the "Saved" line that offers to open the folder."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QWidget

from turnout.ui.widgets import Notice

_UNSAFE = re.compile(r'[\\/:*?"<>|]+')


def file_name(title: str, extension: str) -> str:
    """A file name made from a title, with characters Windows does not allow removed."""
    clean = _UNSAFE.sub("", title).strip().rstrip(".") or "Turnout"
    return f"{clean}.{extension}"


def start_folder(preferred: Path) -> Path:
    """Documents when it exists, otherwise the given folder (the dialog opens there)."""
    documents = Path.home() / "Documents"
    return documents if documents.is_dir() else preferred


def ask_save_path(
    parent: QWidget | None, heading: str, name: str, kind: str, folder: Path
) -> Path | None:
    """Show the save dialog. ``kind`` is for example "PDF files (*.pdf)". None if cancelled."""
    chosen, _ = QFileDialog.getSaveFileName(parent, heading, str(start_folder(folder) / name), kind)
    return Path(chosen) if chosen else None


def open_folder(path: Path) -> None:
    """Open the folder that holds ``path`` in the system file browser."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def saved_notice(path: Path, detail: str = "") -> Notice:
    """A success line naming the file, with a button that opens its folder."""
    text = f"Saved {path.name}." + (f" {detail}" if detail else "")
    notice = Notice("success", text, "Open folder")
    notice.action_clicked.connect(lambda: open_folder(path))
    return notice
