"""Daily backups with SQLite's backup API, and a safe restore."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from turnout.domain.constants import BACKUPS_KEPT
from turnout.domain.formatting import format_date, format_time
from turnout.domain.issues import Issue, error
from turnout.services.env import Env
from turnout.services.results import Result, blocked, saved
from turnout.storage import backup as files


@dataclass(frozen=True)
class BackupInfo:
    """One backup file."""

    path: Path
    label: str  # "Mon, April 12, 9:00 am"
    size_kb: int


class BackupService:
    """Makes, lists and restores backups of the open database."""

    def __init__(self, env: Env, folder: Path, sample: bool = False) -> None:
        """Keep backups in the given folder. The sample has none: it holds invented data."""
        self.env = env
        self.folder = folder
        self.sample = sample

    @property
    def unavailable_reason(self) -> str:
        """Plain words for why backups are off (sample mode), or "" when they work."""
        return (
            "Backups are for your own data. The sample is invented and can be reset instead."
            if self.sample
            else ""
        )

    def _off(self) -> Issue:
        """The issue shown when someone tries to back up or restore the sample."""
        return error("backups", "sample_no_backups", self.unavailable_reason)

    def make_backup(self) -> Result[Path]:
        """Back up now, or say why not (sample mode). The Back up now button calls this."""
        if self.sample:
            return blocked([self._off()])
        return saved(self.backup_now(), "Backup made.")

    def _name(self, moment: datetime) -> Path:
        """File name that sorts by time."""
        return self.folder / f"turnout-{moment:%Y-%m-%d-%H%M%S}.db"

    def daily_backup(self) -> Path | None:
        """Make a backup unless one was already made today. Returns the new file or None."""
        if self.sample:
            return None
        today = self.env.clock.today()
        if any(
            p.name.startswith(f"turnout-{today:%Y-%m-%d}") for p in files.list_backups(self.folder)
        ):
            return None
        return self.backup_now()

    def backup_now(self) -> Path:
        """Make a backup right now and keep only the newest seven (not in sample mode)."""
        if self.sample:
            raise ValueError(self.unavailable_reason)
        path = self._name(self.env.clock.now())
        files.copy_database(self.env.db.conn, path)
        files.prune(self.folder, BACKUPS_KEPT)
        return path

    def list(self) -> tuple[BackupInfo, ...]:
        """Backups, newest first. Empty in sample mode."""
        if self.sample:
            return ()
        out = []
        for p in files.list_backups(self.folder):
            try:
                moment = datetime.strptime(p.stem, "turnout-%Y-%m-%d-%H%M%S")
                label = f"{format_date(moment)}, {format_time(moment)}"
            except ValueError:
                label = p.stem
            out.append(BackupInfo(p, label, max(1, p.stat().st_size // 1024)))
        safety = sorted(self.folder.glob("before-restore-*.db"), reverse=True)[:1]
        for p in safety:  # the copy made by the last restore, so a restore can be reversed
            out.insert(
                0, BackupInfo(p, "Before the last restore", max(1, p.stat().st_size // 1024))
            )
        return tuple(out)

    def restore(self, path: Path) -> Result[None]:
        """Replace the open data with a backup, saving the current data first."""
        if self.sample:
            return blocked([self._off()])
        problem = files.check_backup(path)
        if problem:
            return blocked([error("file", "bad_backup", problem)])
        safety = self.folder / f"before-restore-{self.env.clock.now():%Y-%m-%d-%H%M%S}.db"
        files.copy_database(self.env.db.conn, safety)
        source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        try:
            source.backup(self.env.db.conn)
        finally:
            source.close()
        self.env.db.migrate()  # a backup from an older version gets what is new
        return saved(None, "Data restored. Your earlier data was saved first.")
