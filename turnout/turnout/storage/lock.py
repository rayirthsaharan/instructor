"""One running copy per database file, using an operating-system lock.

The lock belongs to the open file, so the system drops it when the program ends, however it
ends. A leftover lock file therefore never blocks the next start (there is no pid to go stale).
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path
from typing import IO

from turnout.storage.private import AlreadyOpenError, FolderNotWritableError, private_file

if sys.platform == "win32":  # pragma: no cover - exercised on Windows only
    import msvcrt

    def _take(handle: IO[str]) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _drop(handle: IO[str]) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _take(handle: IO[str]) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _drop(handle: IO[str]) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class InstanceLock:
    """Holds the lock for one database file until release() or the end of the program."""

    def __init__(self, database: Path) -> None:
        """Take the lock beside the database file, or raise a plain error."""
        self.path = database.with_name(database.name + ".lock")
        try:
            self._handle: IO[str] | None = open(self.path, "a+", encoding="utf-8")  # noqa: SIM115
        except OSError as problem:
            raise FolderNotWritableError(
                f"Turnout cannot save its files in {database.parent}. Choose a folder you can "
                f"write to. ({problem.strerror or 'no access'})"
            ) from problem
        private_file(self.path)
        try:
            _take(self._handle)
        except OSError as busy:
            self._handle.close()
            self._handle = None
            raise AlreadyOpenError(
                "Turnout is already open. Close the other window first, then start it again."
            ) from busy

    def release(self) -> None:
        """Let go of the lock (closing the file does the same)."""
        if self._handle is not None:
            with contextlib.suppress(OSError):
                _drop(self._handle)
            self._handle.close()
            self._handle = None
