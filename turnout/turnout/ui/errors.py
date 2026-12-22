"""One exception handler for the whole app: log it, tell the person plainly, stay open."""

from __future__ import annotations

import logging
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from types import TracebackType

from PySide6.QtWidgets import QApplication, QMessageBox

PLAIN_MESSAGE = (
    "Something went wrong, and that action did not finish. "
    "Your saved data is safe, and you can keep working. "
    "A note about the problem was saved to:\n{path}"
)


def show_message_box(message: str) -> None:
    """Default notifier: a plain dialog with one OK button."""
    if QApplication.instance() is None:
        return
    box = QMessageBox()
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Turnout")
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


def install_excepthook(log_path: Path, notify: Callable[[str], None] = show_message_box) -> None:
    """Route uncaught exceptions to ``log_path`` and to ``notify``, instead of closing the app.

    ``notify`` receives the plain-English message. It is a parameter so tests (and the
    check-in kiosk) can replace the dialog.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("turnout")
    logger.setLevel(logging.ERROR)
    if not any(getattr(h, "baseFilename", None) == str(log_path) for h in logger.handlers):
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)
    busy = False

    def hook(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
        nonlocal busy
        if issubclass(kind, KeyboardInterrupt):
            sys.__excepthook__(kind, error, trace)
            return
        logger.error("".join(traceback.format_exception(kind, error, trace)))
        if busy:  # an error inside the dialog itself must not open another dialog
            return
        busy = True
        try:
            notify(PLAIN_MESSAGE.format(path=log_path))
        finally:
            busy = False

    sys.excepthook = hook
