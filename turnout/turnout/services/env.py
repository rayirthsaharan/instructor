"""The shared toolbox every service receives: the database, its repositories and the clock."""

from __future__ import annotations

from dataclasses import dataclass

from turnout.services.clock import Clock
from turnout.storage.bookings import BookingRepo
from turnout.storage.changelog import ChangeLog
from turnout.storage.database import Database
from turnout.storage.people import PeopleRepo
from turnout.storage.programs import ProgramRepo
from turnout.storage.reports import ReportRepo
from turnout.storage.settings import AccountRepo, SettingsRepo
from turnout.storage.shifts import ShiftRepo


@dataclass(frozen=True)
class Env:
    """Everything a service needs, built once per open database."""

    db: Database
    clock: Clock
    log: ChangeLog
    people: PeopleRepo
    programs: ProgramRepo
    shifts: ShiftRepo
    bookings: BookingRepo
    reports: ReportRepo
    settings: SettingsRepo
    accounts: AccountRepo


def make_env(db: Database, clock: Clock) -> Env:
    """Build the repositories around one database."""
    log = ChangeLog(db)
    return Env(
        db=db,
        clock=clock,
        log=log,
        people=PeopleRepo(db, log),
        programs=ProgramRepo(db, log),
        shifts=ShiftRepo(db, log),
        bookings=BookingRepo(db, log),
        reports=ReportRepo(db),
        settings=SettingsRepo(db),
        accounts=AccountRepo(db),
    )
