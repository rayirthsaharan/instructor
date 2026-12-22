"""The application context: opens the sample or real database and holds every service.

Screens create one AppContext at start-up and call its services. Sample data and real data are
two separate files, so resetting the sample can never touch real records.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

from turnout.domain.constants import SAMPLE_NOW
from turnout.domain.issues import error
from turnout.domain.validation import check_name
from turnout.services.accounts import AccountService
from turnout.services.ask import AskService
from turnout.services.attendance import AttendanceService
from turnout.services.backups import BackupService
from turnout.services.booking import BookingService
from turnout.services.clock import Clock, PinnedClock
from turnout.services.csv_import import CsvImportService
from turnout.services.env import Env, make_env
from turnout.services.matching import MatchingService
from turnout.services.people import PeopleService
from turnout.services.programs import ProgramService
from turnout.services.recruiting import RecruitingService
from turnout.services.reports import ReportService
from turnout.services.results import Result, blocked, saved
from turnout.services.settings import SettingsService
from turnout.services.shifts import ShiftService
from turnout.services.volunteer import VolunteerService
from turnout.services.volunteer_views import Session
from turnout.storage.database import Database
from turnout.storage.lock import InstanceLock
from turnout.storage.private import (
    AlreadyOpenError,
    DataFolderError,
    FolderNotWritableError,
    private_file,
    private_folder,
)

__all__ = [
    "AlreadyOpenError",
    "AppContext",
    "DataFolderError",
    "DataPaths",
    "FolderNotWritableError",
]

REAL_FILE = "turnout.db"
SAMPLE_FILE = "sample.db"


@dataclass(frozen=True)
class DataPaths:
    """Where Turnout keeps its files. The folder is ~/Turnout unless TURNOUT_HOME says otherwise."""

    home: Path

    @property
    def real_db(self) -> Path:
        """The organization's own data."""
        return self.home / REAL_FILE

    @property
    def sample_db(self) -> Path:
        """The invented sample data (kept apart so it can be reset safely)."""
        return self.home / SAMPLE_FILE

    @property
    def backups(self) -> Path:
        """Daily backups of the real data."""
        return self.home / "backups"

    @property
    def sample_backups(self) -> Path:
        """The sample's own backup folder, never the real one."""
        return self.home / "sample-backups"

    @property
    def logs(self) -> Path:
        """Error logs."""
        return self.home / "logs"

    @staticmethod
    def default() -> DataPaths:
        """The folder named by TURNOUT_HOME, or ~/Turnout."""
        env = os.environ.get("TURNOUT_HOME")
        return DataPaths(Path(env) if env else Path.home() / "Turnout")


class AppContext:
    """One open database, its clock and every service."""

    def __init__(self, db: Database, clock: Clock, mode: str, paths: DataPaths) -> None:
        """Build every service around the open database. Use open_sample or open_real instead."""
        self.mode = mode
        self.paths = paths
        self.db = db
        self.clock = clock
        self.env: Env = make_env(db, clock)
        self.settings = SettingsService(self.env)
        self.accounts = AccountService(self.env)
        self.people = PeopleService(self.env, self.settings)
        self.programs = ProgramService(self.env)
        self.shifts = ShiftService(self.env, self.settings)
        self.booking = BookingService(self.env, self.settings)
        self.matching = MatchingService(self.env, self.settings, self.booking)
        self.attendance = AttendanceService(self.env)
        self.recruiting = RecruitingService(self.env, self.settings)
        self.people.attention = self.recruiting
        self.reports = ReportService(self.env, self.settings, self.recruiting)
        self.csv_import = CsvImportService(self.env, self.settings)
        self.ask = AskService(
            self.env, self.settings, self.shifts, self.matching, self.recruiting, self.reports
        )
        self.volunteer = VolunteerService(self.env, self.booking, self.reports)
        self.backups = BackupService(
            self.env, paths.sample_backups if self.is_sample else paths.backups, self.is_sample
        )
        self._lock: InstanceLock | None = None

    # ----- opening
    @staticmethod
    def first_run(paths: DataPaths | None = None) -> bool:
        """True when there is no real data yet: show the Start screen."""
        paths = paths or DataPaths.default()
        if not paths.real_db.exists():
            return True
        ctx = AppContext.open_real(paths)
        try:
            return ctx.accounts.needs_setup()
        finally:
            ctx.close()

    @staticmethod
    def sample_exists(paths: DataPaths | None = None) -> bool:
        """True when a sample database file already exists."""
        return (paths or DataPaths.default()).sample_db.exists()

    @staticmethod
    def open_real(paths: DataPaths | None = None, clock: Clock | None = None) -> AppContext:
        """Open (or create) the organization's own database with the system clock."""
        paths = paths or DataPaths.default()
        private_folder(paths.home)
        lock = InstanceLock(paths.real_db)
        try:
            clock = clock or Clock()
            ctx = AppContext(Database(paths.real_db, clock.now), clock, "real", paths)
        except BaseException:
            lock.release()
            raise
        private_file(paths.real_db)
        ctx._lock = lock
        return ctx

    @staticmethod
    def open_sample(paths: DataPaths | None = None, reset: bool = False) -> AppContext:
        """Open the sample database, creating it first if it does not exist (or when reset)."""
        from turnout.demo.sample import build_sample

        paths = paths or DataPaths.default()
        private_folder(paths.home)
        lock = InstanceLock(paths.sample_db)
        try:
            if reset or not paths.sample_db.exists():
                _remove_db(paths.sample_db)
                clock = PinnedClock(SAMPLE_NOW)
                db = Database(paths.sample_db, clock.now)
                ctx = AppContext(db, clock, "sample", paths)
                build_sample(ctx)
            else:
                ctx = AppContext._reopen_sample(paths)
        except BaseException:
            lock.release()
            raise
        private_file(paths.sample_db)
        ctx._lock = lock
        return ctx

    @staticmethod
    def _reopen_sample(paths: DataPaths) -> AppContext:
        """Open an existing sample file and restore its pinned day."""
        clock = PinnedClock(SAMPLE_NOW)
        db = Database(paths.sample_db, clock.now)
        ctx = AppContext(db, clock, "sample", paths)
        pinned = ctx.settings.get().sample_now
        if pinned:
            clock.set(pinned)
        return ctx

    @staticmethod
    def open_file(db_path: Path, clock: Clock, mode: str = "real") -> AppContext:
        """Open any database file with a given clock (tests use this)."""
        paths = DataPaths(db_path.parent)
        return AppContext(Database(db_path, clock.now), clock, mode, paths)

    # ----- first run and sample controls
    @property
    def is_sample(self) -> bool:
        """True while showing invented sample data."""
        return self.mode == "sample"

    def create_organization(
        self, org_name: str, coordinator: str, password: str
    ) -> Result[Session]:
        """First run: name the organization and create the coordinator account."""
        problems = [
            *check_name(org_name, "organization name", "org_name"),
            *check_name(coordinator, "name", "name"),
            *self.accounts.check_password(password),
        ]
        if not self.accounts.needs_setup():
            problems.append(
                error("name", "account_exists", "A coordinator account already exists.")
            )
        if problems:
            return blocked(problems)  # every problem at once, not one at a time
        done = self.settings.update(org_name=org_name)
        if not done.ok:
            return blocked(done.issues)
        outcome = self.accounts.create_coordinator(coordinator, password)
        if outcome.ok:
            self.db.actor = coordinator
        return outcome

    def sample_day(self) -> datetime | None:
        """The pinned sample moment, or None in real mode."""
        return self.clock.now() if self.is_sample else None

    def move_sample_day(self, day: date, at: time = time(9, 0)) -> Result[None]:
        """Pin the sample clock to another day (for example Saturday, to demonstrate check-in)."""
        if not isinstance(self.clock, PinnedClock):
            return blocked([error("day", "not_sample", "Only the sample data has a movable day.")])
        self.clock.move_to_day(day, at)
        self.settings.set_sample_now(self.clock.now())
        return saved(None, "Sample day moved.")

    def reset_sample(self) -> AppContext:
        """Rebuild the sample data from scratch. Returns a new context; the old one is closed."""
        if not self.is_sample:
            raise ValueError("Only the sample data can be reset.")
        self.close()
        return AppContext.open_sample(self.paths, reset=True)

    def close(self) -> None:
        """Close the database file (Windows will not release a file that is still open)."""
        self.db.close()
        if self._lock is not None:
            self._lock.release()
            self._lock = None


def _remove_db(path: Path) -> None:
    """Delete a database file and any journal beside it."""
    for suffix in ("", "-journal", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
