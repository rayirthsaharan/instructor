"""Keep Turnout's files private to the person who runs it, where the system supports that."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

FOLDER_MODE = 0o700
FILE_MODE = 0o600


class DataFolderError(Exception):
    """Something about the data folder stops Turnout from starting. The message is for people."""

    def __init__(self, message: str) -> None:
        """Keep the plain message."""
        super().__init__(message)
        self.message = message


class AlreadyOpenError(DataFolderError):
    """Another copy of Turnout is using these files."""


class FolderNotWritableError(DataFolderError):
    """Turnout cannot create or write files in its data folder."""


def private_folder(path: Path) -> None:
    """Create a folder only the owner can open (a no-op for the mode on Windows)."""
    try:
        path.mkdir(mode=FOLDER_MODE, parents=True, exist_ok=True)
        os.chmod(path, FOLDER_MODE)
    except OSError as problem:
        raise FolderNotWritableError(
            f"Turnout cannot save its files in {path}. Choose a folder you can write to, "
            f"or ask whoever set up this computer to allow it. ({problem.strerror or 'no access'})"
        ) from problem


def private_file(path: Path) -> None:
    """Make an existing file readable only by its owner."""
    with contextlib.suppress(OSError):  # Not every file system has modes; the folder is private.
        os.chmod(path, FILE_MODE)
